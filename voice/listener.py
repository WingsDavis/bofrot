"""Bofrot's ears: Windows speech recognition (WinRT), on a background thread.

Three ways in:
  * push-to-talk: `begin_hold()` when the key goes down, `end_hold()` when it
    comes up; everything said in between is one message.
  * one shot (the mic button): `listen_once()` stops by itself after a pause.
  * wake word: `set_wake(True)` listens all the time, offline, for "Hey Bofrot"
    and a few close mishearings, then the app calls `listen_once()`.

Free-form dictation uses Windows' online speech recognition, which needs
"Online speech recognition" switched on in Windows privacy settings; the
wake word uses a small offline word list and works without it.

All WinRT calls run on one asyncio loop in a worker thread. Results come back
as Qt signals, so slots run on the UI thread.
"""
from __future__ import annotations

import sys
import asyncio
import re
import threading
from datetime import timedelta

from PySide6.QtCore import QObject, Signal

from voice.vlog import vlog

PRIVACY_HRESULT = -2147199735        # 0x80045509: online speech privacy not accepted
NO_MIC_HRESULTS = (-1072845856, -2147024891)   # no audio device / access denied

# Recognisers struggle with the name, so accept close mishearings.
WAKE_PHRASES = [
    "hey bofrot", "hey bow frot", "hey bofrat", "hey bofro", "hey bo frot", "hey bofrott",
    "hey boffrot", "hey buffrot", "hey bow fruit", "hey bo fruit", "hey boff rot", "hey bowf rot",
    "hey bofrog", "hey bow frog", "hi bofrot", "hello bofrot", "okay bofrot", "ok bofrot",
]
STOP_TIMEOUT = 2.5                   # seconds to wait for Windows to stop listening


async def _within(start, seconds: float) -> bool:
    """Start a WinRT operation (`start()`) and await it, but no longer than
    `seconds`. True if it finished (or failed at once, e.g. nothing to stop)."""
    async def run():
        await start()
    try:
        await asyncio.wait_for(run(), seconds)
        return True
    except asyncio.TimeoutError:
        return False
    except Exception:
        return True                      # it finished, with an error we don't care about


TAP_TIMEOUT = 8.0                    # a tap gives up after this long without a sentence
_WAKE_RX = re.compile(r"^\s*(?:hey|hi|hello|okay|ok)\s+b\w*\s*f?r\w*\W*", re.I)


def strip_wake(text: str) -> str:
    """'Hey Bofrot what time is it' -> 'what time is it'."""
    return _WAKE_RX.sub("", text, count=1).strip()


_NAME_RX = re.compile(r"(?:\b(?:hey|hi|hello|okay|ok)[\s,]+b\w*[\s-]*f?r\w*|\bb[aeiou]\w{0,3}[\s-]?fr\w+)\W*", re.I)


def after_name(text: str) -> str:
    """What you said after calling him: 'blah. Hey Bofrot, what time is it' -> 'what time is it'."""
    m = _NAME_RX.search(text)
    return text[m.end():].strip() if m else text.strip()


class Listener(QObject):
    partial = Signal(str)            # what he's hearing so far
    heard = Signal(str)              # final text of one message ("" if nothing)
    listening = Signal(bool)         # mic on/off for push-to-talk and one-shots
    woke = Signal()                  # "Hey Bofrot"
    error = Signal(str)              # "privacy", "no_mic" or a message

    def __init__(self) -> None:
        super().__init__()
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, name="bofrot-listen", daemon=True)
        self._thread.start()
        self.available = True
        self._dictation = None       # SpeechRecognizer (free-form)
        self._wake_rec = None        # SpeechRecognizer (word list)
        self._wake_on = False
        self._wake_running = False
        self._busy = False           # a push-to-talk or one-shot is running
        self._parts: list[str] = []
        self._stop_on_result = False    # tap-to-talk: stop after the first sentence
        self._tap_id = 0
        self._wait_s = 6.0
        self._cancelled = False
        self._mode = ""                 # "hold" (push-to-talk/tap) or "once" (mic button)
        self._session_lock = asyncio.Lock()   # starts and stops of the dictation session take turns

    # ----- public, called from the UI thread ----------------------------------------
    def begin_hold(self) -> None:
        self._call(self._begin_hold())

    def end_hold(self, keep_listening: bool = False) -> None:
        """Key released. With keep_listening (a quick tap) he carries on until you pause."""
        self._call(self._end_hold(keep_listening))

    def listen_once(self, wait_s: float = 6.0) -> None:
        self._wait_s = wait_s
        self._call(self._listen_once())

    def cancel(self) -> None:
        self._call(self._cancel())

    def set_wake(self, on: bool) -> None:
        self._call(self._set_wake(on))

    def shutdown(self) -> None:
        self._call(self._shutdown())

    def warm_up(self) -> None:
        """Set the recogniser up ahead of time: the first setup takes a couple of
        seconds, which would otherwise eat the start of your first sentence."""
        self._call(self._warm_up())

    async def _warm_up(self) -> None:
        try:
            await self._get_dictation()
        except Exception as e:
            print(f"Bofrot: speech recognition isn't ready: {e}")

    @property
    def busy(self) -> bool:
        return self._busy

    # ----- loop plumbing ------------------------------------------------------------------
    def _run_loop(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def _call(self, coro) -> None:
        if self._loop.is_closed():
            coro.close()
            return
        asyncio.run_coroutine_threadsafe(self._guard(coro), self._loop)

    async def _guard(self, coro) -> None:
        try:
            await coro
        except Exception as e:
            self._report(e)

    def _report(self, e: BaseException) -> None:
        vlog(f"error: {type(e).__name__}: {e}")
        code = getattr(e, "winerror", None) or getattr(e, "hresult", None)
        if code == PRIVACY_HRESULT or "privacy policy" in str(e).lower():
            self.error.emit("privacy")
        elif code in NO_MIC_HRESULTS or "audio" in str(e).lower() or "microphone" in str(e).lower():
            self.error.emit("no_mic")
        else:
            self.error.emit(f"{type(e).__name__}: {e}")
        if self._busy:
            self._busy = False
            self.listening.emit(False)

    # ----- recognisers ----------------------------------------------------------------------
    async def _get_dictation(self):
        if self._dictation is None:
            from winrt.windows.media.speechrecognition import SpeechRecognizer
            rec = SpeechRecognizer()
            rec.timeouts.initial_silence_timeout = timedelta(seconds=6)
            rec.timeouts.end_silence_timeout = timedelta(seconds=1.2)
            rec.timeouts.babble_timeout = timedelta(seconds=0)
            result = await rec.compile_constraints_async()
            if int(result.status) != 0:
                raise RuntimeError(f"speech setup failed ({result.status})")
            rec.add_hypothesis_generated(lambda _s, args: self._on_hypothesis(args.hypothesis.text))
            rec.add_recognition_quality_degrading(
                lambda _s, args: vlog(f"dictation audio problem: {args.problem!r}"))
            rec.add_state_changed(lambda _s, args: vlog(f"dictation state: {args.state!r}"))
            sess = rec.continuous_recognition_session
            sess.auto_stop_silence_timeout = timedelta(seconds=30)
            sess.add_result_generated(lambda _s, args: self._on_result(args.result))
            sess.add_completed(lambda _s, args: self._dictation_completed(args.status))
            self._dictation = rec
            vlog(f"dictation ready (language {rec.current_language.language_tag})")
        return self._dictation

    def _on_hypothesis(self, text: str) -> None:
        vlog(f"dictation hypothesis: {text!r}")
        so_far = " ".join(self._parts + [text]).strip()
        if so_far:
            self.partial.emit(so_far)

    def _on_result(self, result) -> None:
        vlog(f"dictation result: status={result.status!r} confidence={result.confidence!r} text={result.text!r}")
        if int(result.status) == 0 and result.text:
            self._parts.append(result.text)
            self.partial.emit(" ".join(self._parts))
            if self._stop_on_result:
                self._stop_on_result = False
                self._call(self._end_hold())

    # ----- push-to-talk ---------------------------------------------------------------------
    async def _begin_hold(self) -> None:
        if self._busy:
            return
        self._busy = True
        self._mode = "hold"
        self._cancelled = False
        vlog("push-to-talk: start")
        self._parts = []
        self.listening.emit(True)
        async with self._session_lock:            # a stop waits until this start is done
            await self._pause_wake()
            try:
                rec = await self._get_dictation()
                await self._wait_idle()
                await rec.continuous_recognition_session.start_async()
            except Exception:
                self._discard_dictation()
                self._busy = False
                self.listening.emit(False)
                await self._resume_wake()
                raise

    async def _end_hold(self, keep_listening: bool = False) -> None:
        if not self._busy or self._mode != "hold":
            return
        if keep_listening and not self._parts:
            # A tap: keep the session open and finish after the first full sentence
            # (or after a long silence).
            self._stop_on_result = True
            self._tap_id += 1
            tap = self._tap_id

            async def give_up() -> None:
                await asyncio.sleep(TAP_TIMEOUT)
                if self._busy and self._stop_on_result and tap == self._tap_id:
                    await self._end_hold()
            asyncio.ensure_future(give_up())
            return
        self._stop_on_result = False
        self._tap_id += 1
        async with self._session_lock:
            if not self._busy or self._dictation is None:
                return
            sess = self._dictation.continuous_recognition_session
            # Stopping finishes the last phrase and fires its result first. It can
            # hang, so give up after a bit and start fresh next time.
            if not await _within(sess.stop_async, STOP_TIMEOUT):
                vlog("push-to-talk: stop hung, cancelling")
                if not await _within(sess.cancel_async, STOP_TIMEOUT):
                    self._discard_dictation()
            await asyncio.sleep(0.05)
            text = " ".join(self._parts).strip()
            vlog(f"push-to-talk: end, heard {text!r}")
            self._parts = []
            self._busy = False
            self.listening.emit(False)
            self.heard.emit(text)
        await self._resume_wake()

    def _dictation_completed(self, status) -> None:
        """Windows ended the session itself (e.g. a long silence): wrap up the hold."""
        vlog(f"dictation session completed: {status!r}")
        if self._busy and self._mode == "hold":
            self._stop_on_result = False
            self._call(self._end_hold())

    def _discard_dictation(self) -> None:
        """A recogniser that errored can stay stuck: use a fresh one next time."""
        if self._dictation is not None:
            vlog("dictation recogniser discarded")
            try:
                self._dictation.close()
            except Exception:
                pass
            self._dictation = None

    async def _wait_idle(self, limit: float = 2.0) -> None:
        """Windows refuses a new recognition until the last one has fully wound down."""
        waited = 0.0
        while self._dictation is not None and int(self._dictation.state) != 0 and waited < limit:
            await asyncio.sleep(0.03)
            waited += 0.03

    # ----- one shot -----------------------------------------------------------------------------
    async def _listen_once(self, keep_parts: bool = False) -> None:
        if self._busy:
            return
        self._busy = True
        self._mode = "once"
        vlog("listen once: start")
        await self._pause_wake()
        try:
            rec = await self._get_dictation()
            await self._wait_idle()
            rec.timeouts.initial_silence_timeout = timedelta(seconds=self._wait_s)
            self._cancelled = False
            if not keep_parts:
                self._parts = []
            self.listening.emit(True)
            try:
                result = await rec.recognize_async()
            finally:
                self._busy = False
                self.listening.emit(False)
            vlog(f"one-shot result: status={result.status!r} confidence={result.confidence!r} text={result.text!r}")
            text = result.text if int(result.status) == 0 else ""
            text = " ".join(self._parts + [text]).strip()
            self._parts = []
            if not self._cancelled:
                self.heard.emit(text)
        finally:
            self._busy = False
            await self._resume_wake()

    async def _cancel(self) -> None:
        if not self._busy or self._dictation is None:
            return
        self._cancelled = True
        self._stop_on_result = False
        self._tap_id += 1
        self._parts = []
        for stop in (lambda: self._dictation.continuous_recognition_session.cancel_async(),
                     lambda: self._dictation.stop_recognition_async()):
            try:
                await _within(stop, STOP_TIMEOUT)
            except Exception:
                pass                                     # whichever isn't running complains
        await asyncio.sleep(0.05)
        if self._busy:                                   # a cancelled push-to-talk session
            self._busy = False
            self.listening.emit(False)
            await self._resume_wake()

    # ----- wake word ------------------------------------------------------------------------------
    async def _set_wake(self, on: bool) -> None:
        self._wake_on = on
        if on and not self._busy:
            await self._resume_wake()
        elif not on:
            await self._pause_wake()

    async def _get_wake(self):
        if self._wake_rec is None:
            from winrt.windows.media.speechrecognition import (SpeechRecognitionListConstraint,
                                                               SpeechRecognizer)
            rec = SpeechRecognizer()
            rec.constraints.append(SpeechRecognitionListConstraint(WAKE_PHRASES, "wake"))
            result = await rec.compile_constraints_async()
            if int(result.status) != 0:
                raise RuntimeError(f"wake word setup failed ({result.status})")
            rec.add_recognition_quality_degrading(
                lambda _s, args: vlog(f"wake audio problem: {args.problem!r}"))
            sess = rec.continuous_recognition_session
            sess.add_result_generated(lambda _s, args: self._on_wake(args.result))
            sess.add_completed(lambda _s, args: (vlog(f"wake session completed: {args.status!r}"),
                                                 self._call(self._wake_completed())))
            self._wake_rec = rec
            vlog("wake word ready")
        return self._wake_rec

    def _on_wake(self, result) -> None:
        vlog(f"wake heard: status={result.status!r} confidence={result.confidence!r} text={result.text!r}")
        # Confidence: 0 high, 1 medium, 2 low, 3 rejected.
        if int(result.status) == 0 and int(result.confidence) <= 1:
            self.woke.emit()

    async def _wake_completed(self) -> None:
        # The session stops by itself after long silences: start it again.
        self._wake_running = False
        if self._wake_on and not self._busy:
            await asyncio.sleep(0.3)
            await self._resume_wake()

    async def _resume_wake(self) -> None:
        if not self._wake_on or self._wake_running or self._busy:
            return
        rec = await self._get_wake()
        rec.continuous_recognition_session.auto_stop_silence_timeout = timedelta(hours=24)
        await rec.continuous_recognition_session.start_async()
        self._wake_running = True
        vlog("wake listening started")

    async def _pause_wake(self) -> None:
        if self._wake_running and self._wake_rec is not None:
            self._wake_running = False
            try:
                await _within(self._wake_rec.continuous_recognition_session.cancel_async, STOP_TIMEOUT)
            except Exception:
                pass

    async def _shutdown(self) -> None:
        self._wake_on = False
        await self._pause_wake()
        await self._cancel()
        self._loop.call_soon(self._loop.stop)


if sys.platform == "darwin":
    from mac.voice import MacListener as Listener  # noqa: F811
