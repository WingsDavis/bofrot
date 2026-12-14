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

import asyncio
import re
import threading
from datetime import timedelta

from PySide6.QtCore import QObject, Signal

PRIVACY_HRESULT = -2147199735        # 0x80045509: online speech privacy not accepted
NO_MIC_HRESULTS = (-1072845856, -2147024891)   # no audio device / access denied

# Recognisers struggle with the name, so accept close mishearings.
WAKE_PHRASES = [
    "hey bofrot", "hey bow frot", "hey bofrat", "hey bofro", "hey bo frot", "hey bofrott",
    "hey boffrot", "hey buffrot", "hey bow fruit", "hey bo fruit", "hey boff rot", "hey bowf rot",
    "hey bofrog", "hey bow frog", "hi bofrot", "hello bofrot", "okay bofrot", "ok bofrot",
]
TAP_TIMEOUT = 8.0                    # a tap gives up after this long without a sentence
_WAKE_RX = re.compile(r"^\s*(?:hey|hi|hello|okay|ok)\s+b\w*\s*f?r\w*\W*", re.I)


def strip_wake(text: str) -> str:
    """'Hey Bofrot what time is it' -> 'what time is it'."""
    return _WAKE_RX.sub("", text, count=1).strip()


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
        self._cancelled = False
        self._mode = ""                 # "hold" (push-to-talk/tap) or "once" (mic button)

    # ----- public, called from the UI thread ----------------------------------------
    def begin_hold(self) -> None:
        self._call(self._begin_hold())

    def end_hold(self, keep_listening: bool = False) -> None:
        """Key released. With keep_listening (a quick tap) he carries on until you pause."""
        self._call(self._end_hold(keep_listening))

    def listen_once(self) -> None:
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
            sess = rec.continuous_recognition_session
            sess.auto_stop_silence_timeout = timedelta(seconds=30)
            sess.add_result_generated(lambda _s, args: self._on_result(args.result))
            self._dictation = rec
        return self._dictation

    def _on_hypothesis(self, text: str) -> None:
        so_far = " ".join(self._parts + [text]).strip()
        if so_far:
            self.partial.emit(so_far)

    def _on_result(self, result) -> None:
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
        await self._pause_wake()
        rec = await self._get_dictation()
        self._parts = []
        self.listening.emit(True)
        try:
            await rec.continuous_recognition_session.start_async()
        except Exception:
            await self._resume_wake()
            raise

    async def _end_hold(self, keep_listening: bool = False) -> None:
        if not self._busy or self._dictation is None or self._mode != "hold":
            return
        if keep_listening:
            # A tap: keep the session open and finish after the first full sentence
            # (or after a long silence).
            if self._parts:
                keep_listening = False
            else:
                self._stop_on_result = True
                self._tap_id += 1
                tap = self._tap_id
                await asyncio.sleep(TAP_TIMEOUT)
                if self._busy and self._stop_on_result and tap == self._tap_id:
                    await self._end_hold()
                return
        self._stop_on_result = False
        self._tap_id += 1
        try:
            # Stopping finishes the last phrase and fires its result first.
            await self._dictation.continuous_recognition_session.stop_async()
        except Exception:
            pass
        await asyncio.sleep(0.05)
        text = " ".join(self._parts).strip()
        self._parts = []
        self._busy = False
        self.listening.emit(False)
        self.heard.emit(text)
        await self._resume_wake()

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
        await self._pause_wake()
        try:
            rec = await self._get_dictation()
            await self._wait_idle()
            self._cancelled = False
            if not keep_parts:
                self._parts = []
            self.listening.emit(True)
            try:
                result = await rec.recognize_async()
            finally:
                self._busy = False
                self.listening.emit(False)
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
                await stop()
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
            sess = rec.continuous_recognition_session
            sess.add_result_generated(lambda _s, args: self._on_wake(args.result))
            sess.add_completed(lambda _s, _args: self._call(self._wake_completed()))
            self._wake_rec = rec
        return self._wake_rec

    def _on_wake(self, result) -> None:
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

    async def _pause_wake(self) -> None:
        if self._wake_running and self._wake_rec is not None:
            self._wake_running = False
            try:
                await self._wake_rec.continuous_recognition_session.cancel_async()
            except Exception:
                pass

    async def _shutdown(self) -> None:
        self._wake_on = False
        await self._pause_wake()
        await self._cancel()
        self._loop.call_soon(self._loop.stop)
