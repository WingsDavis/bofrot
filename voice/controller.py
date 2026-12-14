"""Glue between Bofrot's voice/ears and the rest of the app.

* Speaking: the app calls `speak(text, sid)`; when speech ends, `app.speech_done(sid)`.
* Push-to-talk: hold Ctrl+Space anywhere. RegisterHotKey only reports the key
  going down, so while it's held a short timer watches for the release.
* The chat box's mic button listens once (stops by itself after a pause).
* "Hey Bofrot" (optional): he perks up, says "Yes?" and listens once.
* Voice commands ("mute", "talk faster", "use Zira") arrive as reply actions.
"""
from __future__ import annotations

import ctypes
import os
import sys
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer

from brain.reply import Card, Reply
from features import sound
from voice.listener import Listener, strip_wake
from voice.tts import DEFAULT_RATE, Speaker

if TYPE_CHECKING:
    from app import BofrotApp

PTT_HOTKEY = "ctrl+space"
TAP_SECONDS = 0.45          # released sooner than this: a tap, listen until a pause
VK_SPACE = 0x20
RATE_STEP, RATE_MIN, RATE_MAX = 25, 110, 285
RATES = {"Slow": 150, "Normal": DEFAULT_RATE, "Fast": 225}
PRIVACY_SETTINGS = "ms-settings:privacy-speech"


class VoiceController(QObject):
    def __init__(self, app: "BofrotApp") -> None:
        super().__init__()
        self.app = app
        s = app.settings
        self.speaker = Speaker(s.get("voice_id"), s.get("voice_rate"))
        self.speaker.finished.connect(self._speech_finished)
        self.speaker.failed.connect(lambda e: print(f"Bofrot: no text-to-speech ({e})"))
        self.speaking_sid: int | None = None

        self.listener = Listener()
        self.listener.listening.connect(self._listening)
        self.listener.partial.connect(self._partial)
        self.listener.heard.connect(self._heard)
        self.listener.woke.connect(self._woke)
        self.listener.error.connect(self._error)
        self._privacy_opened = False
        self._from_chat = False
        self._just_woke = False

        self._ptt_pressed = 0.0
        self._ptt_poll = QTimer(self)
        self._ptt_poll.timeout.connect(self._poll_ptt)
        self.ptt_ok = app.hotkeys.register(PTT_HOTKEY, self._ptt_down)
        app.chat.mic_clicked.connect(self._mic_clicked)
        app.commands.voice_names = lambda: [v.name for v in self.speaker.voices]
        if s.get("wake_word"):
            self.listener.set_wake(True)
        QTimer.singleShot(3000, self.listener.warm_up)

    # ----- speaking -----------------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return bool(self.app.settings.get("voice_out")) and self.speaker.available

    def speak(self, text: str, sid: int) -> bool:
        """Say `text` aloud if the voice is on. True if he's speaking it."""
        if not self.enabled or self.listener.busy:
            return False
        self.speaking_sid = sid
        self.speaker.say(text, sid)
        # Safety net: if speech never reports back, don't leave him talking forever.
        QTimer.singleShot(max(8000, 160 * len(text)), lambda: self._speech_finished(sid))
        return True

    def stop(self) -> None:
        self.speaker.stop()

    def _speech_finished(self, sid: int) -> None:
        if sid == self.speaking_sid:
            self.speaking_sid = None
            self.app.speech_done(sid)

    # ----- listening ------------------------------------------------------------------------
    def _ptt_down(self) -> None:
        if self.listener.busy:
            if not self._ptt_poll.isActive():
                self.listener.end_hold()             # second tap: that's all, go
            return
        self._from_chat = False
        self.stop()                                  # don't let him hear himself
        self._listening(True)                        # show it at once; the mic follows
        self.listener.begin_hold()
        self._ptt_pressed = time.monotonic()
        self._ptt_poll.start(40)

    def _poll_ptt(self) -> None:
        if sys.platform != "win32" or not ctypes.windll.user32.GetAsyncKeyState(VK_SPACE) & 0x8000:
            self._ptt_poll.stop()
            tapped = time.monotonic() - self._ptt_pressed < TAP_SECONDS
            self.listener.end_hold(keep_listening=tapped)

    def _mic_clicked(self) -> None:
        if self.listener.busy:
            self.listener.cancel()
            return
        self._from_chat = True
        self.stop()
        self.listener.listen_once()

    def _woke(self) -> None:
        if self.listener.busy or not self.app.pet.isVisible():
            return
        self._from_chat = False
        self.stop()
        if self.app.settings.get("sounds"):
            sound.ding()
        self.app.animator.hop(22)
        self.app.show_heard(self.app.commands._reply("wake_yes", None).text)
        self._just_woke = True
        self.listener.listen_once()

    def _listening(self, on: bool) -> None:
        self.app.chat.set_listening(on)
        if on:
            self.app.animator.express("listening")
            if not (self._from_chat and self.app.chat.isVisible()) and not self._just_woke:
                self.app.show_heard("Listening...")
            self._just_woke = False
        elif self.app.animator.expression.name == "listening":
            self.app.animator.express("thinking", hold=4.0)

    def _partial(self, text: str) -> None:
        text = strip_wake(text) or text
        if self._from_chat and self.app.chat.isVisible():
            self.app.chat.show_heard(text)
        else:
            self.app.show_heard(f"“{text}”")

    def _heard(self, text: str) -> None:
        text = strip_wake(text.strip()).strip()
        if self.app.chat.isVisible():
            self.app.chat.show_heard("")
        if not text:
            self.app.say(self.app.commands._reply("heard_nothing", None).text, "confused", hold=2.5)
            return
        self.app.chat.line.remember(text)
        self.app.handle_text(text)

    def _error(self, kind: str) -> None:
        self.app.chat.set_listening(False)
        if kind == "privacy":
            self.app.say(self.app.commands._reply("voice_privacy", None).text, "sad", hold=4.0)
            if not self._privacy_opened and sys.platform == "win32":
                self._privacy_opened = True
                QTimer.singleShot(1200, lambda: os.startfile(PRIVACY_SETTINGS))
        elif kind == "no_mic":
            self.app.say(self.app.commands._reply("voice_no_mic", None).text, "confused", hold=4.0)
        else:
            print(f"Bofrot: speech recognition error: {kind}")
            self.app.say(self.app.commands._reply("voice_broken", None).text, "dizzy", hold=3.0)

    # ----- commands -------------------------------------------------------------------------------
    def do(self, reply: Reply) -> None:
        """Carry out a voice:/wake: action and fill in the reply's text (and card)."""
        s, action = self.app.settings, reply.action
        key, fields = reply.line or "voice_stop", {}
        current = s.get("voice_id")
        voices = self.speaker.voices
        if action == "voice:on":
            s.set("voice_out", True)
            if not self.speaker.available:
                key = "voice_unavailable"
        elif action == "voice:off":
            s.set("voice_out", False)
            self.stop()
        elif action == "voice:stop":
            self.stop()
        elif action in ("voice:faster", "voice:slower"):
            rate = s.get("voice_rate") or DEFAULT_RATE
            new = max(RATE_MIN, min(RATE_MAX, rate + (RATE_STEP if action.endswith("faster") else -RATE_STEP)))
            if new == rate:
                key = "voice_limit"
            self.set_rate(new)
        elif action in ("voice:next",) or action.startswith("voice:use:"):
            if len(voices) < 2 and action == "voice:next":
                key = "voice_only_one"
            else:
                if action == "voice:next":
                    ids = [v.id for v in voices]
                    i = ids.index(current) if current in ids else 0
                    choice = voices[(i + 1) % len(voices)]
                else:
                    want = action.split(":", 2)[2]
                    choice = next((v for v in voices if v.name.lower().split()[0] == want), voices[0])
                self.set_voice(choice.id)
                fields["name"] = choice.name.split(" (")[0]
        elif action == "voice:list":
            if not voices:
                key = "voice_unavailable"
            else:
                active = current or voices[0].id
                reply.card = Card("Voices", [(f"{v.name}{'  (current)' if v.id == active else ''}", False)
                                             for v in voices], 'Say "use <name>" to switch')
                other = next((v for v in voices if v.id != active), voices[0])
                fields["name"] = other.name.split(" (")[0]
        elif action in ("wake:on", "wake:off"):
            self.set_wake(action == "wake:on")
        reply.text = self.app.commands._reply(key, None, **fields).text

    def set_voice(self, voice_id: str) -> None:
        self.app.settings.set("voice_id", voice_id)
        self.speaker.set_voice(voice_id)

    def set_rate(self, rate: int) -> None:
        self.app.settings.set("voice_rate", int(rate))
        self.speaker.set_rate(int(rate))

    def set_wake(self, on: bool) -> None:
        self.app.settings.set("wake_word", bool(on))
        self.listener.set_wake(bool(on))

    def shutdown(self) -> None:
        self._ptt_poll.stop()
        self.speaker.shutdown()
        self.listener.shutdown()
