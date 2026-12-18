"""Bofrot's voice: text to speech with pyttsx3 (Windows SAPI5), on its own thread.

pyttsx3's own run loop can't be interrupted cleanly, so the worker thread owns
the pyttsx3 engine (which sets up the voice and rate) and speaks through its
SAPI voice asynchronously. A new line cuts off the old one, and `stop()` goes
quiet at once. The UI thread only ever puts commands on a queue.

Signals (`started`, `finished`) carry the id passed to `say`. `started` comes when
the sound really begins, with how long it lasts, so the app can show the words as he
says them and keep his mouth moving exactly as long as he's speaking.

Cute robot voice (on by default): SAPI renders the line a little slower into
memory, voice/robot.py speeds it back up (higher, smaller voice) and adds a
soft toy-like ring, and sounddevice plays it. If any of that fails he falls
back to the plain voice.
"""
from __future__ import annotations

import sys
import html
import queue
import re
import threading
import time
from dataclasses import dataclass

import numpy as np

from PySide6.QtCore import QObject, Signal

# SAPI SpeechVoiceSpeakFlags
_ASYNC, _PURGE, _XML = 1, 2, 8
_DONE = 1                          # SpeechRunState.SRSEDone

DEFAULT_RATE = 185                 # words per minute
PITCH = 3                          # SAPI pitch, -10..10: a touch higher, he's small
FRIEND_PITCH = 9                   # his friend Pip: higher still, and the other voice if there is one
SAFT_22K_16BIT_MONO = 22           # SpeechAudioFormatType for the in-memory render
RENDER_RATE = 22050


@dataclass
class VoiceInfo:
    id: str
    name: str


def speakable(text: str) -> str:
    """Tidy a bubble line for reading aloud."""
    t = text.replace("…", "...")
    t = re.sub(r"(?<=\d)\s*\*\s*(?=\d)", " times ", t)
    t = re.sub(r"(?<=\d)\s*[x×]\s*(?=\d)", " times ", t)
    t = re.sub(r"(?<=\d)\s*/\s*(?=\d)", " divided by ", t)
    t = re.sub(r"(?<=\d)\s*\^\s*(?=\d)", " to the power of ", t)
    t = re.sub(r"\s=\s", " equals ", t)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)            # 1,024 -> 1024
    t = t.replace("✓", "").replace('"', "")
    return re.sub(r"\s+", " ", t).strip()


def friendly_name(name: str) -> str:
    """'Microsoft Hazel Desktop - English (Great Britain)' -> 'Hazel (Great Britain)'."""
    m = re.match(r"(?:Microsoft\s+)?(\w+)(?:\s+Desktop)?(?:\s*-\s*\w+\s*\(([^)]+)\))?", name)
    if not m:
        return name
    return f"{m.group(1)} ({m.group(2)})" if m.group(2) else m.group(1)


class Speaker(QObject):
    started = Signal(int, float)      # id, seconds it will last (0 = unknown)
    finished = Signal(int)            # also sent when a line is cut off
    ready = Signal(list)              # list[VoiceInfo], once the engine is up
    failed = Signal(str)

    def __init__(self, voice_id: str | None = None, rate: int = DEFAULT_RATE, robot: bool = True) -> None:
        super().__init__()
        self.robot = robot
        self._q: queue.Queue = queue.Queue()
        self.voices: list[VoiceInfo] = []
        self.available = True
        self._q.put(("config", voice_id, rate))
        self._thread = threading.Thread(target=self._run, name="bofrot-tts", daemon=True)
        self._thread.start()

    # ----- called from the UI thread ----------------------------------------------------
    def say(self, text: str, sid: int, friend: bool = False) -> None:
        self._q.put(("say", speakable(text), sid, friend))

    def _superseded(self) -> bool:
        """Has something newer been asked for already? Then don't start this line at all."""
        with self._q.mutex:
            return any(c[0] in ("say", "stop", "quit") for c in self._q.queue)

    def stop(self) -> None:
        self._q.put(("stop",))

    def set_voice(self, voice_id: str | None) -> None:
        self._q.put(("config", voice_id, None))

    def set_rate(self, rate: int) -> None:
        self._q.put(("config", None, rate))

    def set_robot(self, on: bool) -> None:
        self.robot = bool(on)

    def shutdown(self) -> None:
        self._q.put(("quit",))

    # ----- robot voice ------------------------------------------------------------------
    @staticmethod
    def _other_voice(sapi):
        """A voice that isn't his, for his friend (his own if it's the only one)."""
        tokens = sapi.GetVoices()
        return next((t for t in (tokens.Item(i) for i in range(tokens.Count)) if t.Id != sapi.Voice.Id), sapi.Voice)

    @staticmethod
    def _render(sapi, xml: str, token=None) -> np.ndarray:
        """Say `xml` into memory with the same voice and speed; int16 mono at RENDER_RATE."""
        import comtypes.client
        from voice.robot import RATE_DROP, cute
        voice = comtypes.client.CreateObject("SAPI.SpVoice")
        voice.Voice = token or sapi.Voice
        drop = min(RATE_DROP, sapi.Rate + 10)            # SAPI speed can't go below -10
        voice.Rate = sapi.Rate - drop
        stream = comtypes.client.CreateObject("SAPI.SpMemoryStream")
        fmt = stream.Format
        fmt.Type = SAFT_22K_16BIT_MONO
        stream.Format = fmt
        voice.AudioOutputStream = stream
        voice.Speak(xml, _XML)
        audio = np.frombuffer(bytes(stream.GetData()), np.int16)
        return cute(audio, RENDER_RATE, drop=drop)

    # ----- the worker thread --------------------------------------------------------------
    def _run(self) -> None:
        try:
            import comtypes
            import pythoncom
            import pyttsx3
            comtypes.CoInitialize()
            engine = pyttsx3.init("sapi5")
            sapi = engine.proxy._driver._tts            # the SAPI SpVoice pyttsx3 set up
            self.voices = [VoiceInfo(v.id, friendly_name(v.name)) for v in engine.getProperty("voices")]
        except Exception as e:                           # no SAPI, no voices, no comtypes...
            self.available = False
            self.failed.emit(f"{type(e).__name__}: {e}")
            return
        self.ready.emit(list(self.voices))

        speaking: int | None = None                      # id of the line being spoken
        play_end: float | None = None                    # robot voice: when playback ends
        import sounddevice as sd
        while True:
            try:
                cmd = self._q.get(timeout=0.03) if speaking is not None else self._q.get()
            except queue.Empty:
                cmd = None
            try:
                if cmd is not None:
                    kind = cmd[0]
                    if kind == "quit":
                        sapi.Speak("", _ASYNC | _PURGE)
                        if play_end is not None:
                            sd.stop()
                        break
                    if kind == "config":
                        _, voice_id, rate = cmd
                        if voice_id and any(v.id == voice_id for v in self.voices):
                            engine.setProperty("voice", voice_id)
                        if rate:
                            engine.setProperty("rate", int(rate))
                    elif kind in ("say", "stop"):
                        if speaking is not None:
                            if play_end is not None:
                                sd.stop()
                                play_end = None
                            else:
                                sapi.Speak("", _ASYNC | _PURGE)
                            self.finished.emit(speaking)
                            speaking = None
                        if kind == "say":
                            _, text, sid, friend = cmd
                            if not text or self._superseded():
                                self.finished.emit(sid)
                                continue
                            pitch = FRIEND_PITCH if friend else PITCH
                            xml = f'<pitch absmiddle="{pitch}">{html.escape(text, quote=False)}</pitch>'
                            audio, seconds = None, 0.0
                            if self.robot or friend:
                                try:
                                    audio = self._render(sapi, xml, self._other_voice(sapi) if friend else None)
                                except Exception as e:
                                    print(f"Bofrot: robot voice failed, using the plain one ({e})")
                            if self._superseded():               # while it was being made
                                self.finished.emit(sid)
                                continue
                            if audio is not None and audio.size:
                                sd.play(audio, RENDER_RATE)
                                seconds = audio.size / RENDER_RATE
                                play_end = time.monotonic() + seconds + 0.1
                            else:
                                sapi.Speak(xml, _ASYNC | _PURGE | _XML)
                            speaking = sid
                            self.started.emit(sid, seconds)
                if speaking is not None:
                    if play_end is not None:
                        done = time.monotonic() >= play_end
                        if done:
                            play_end = None
                    else:
                        pythoncom.PumpWaitingMessages()
                        done = sapi.Status.RunningState == _DONE
                    if done:
                        self.finished.emit(speaking)
                        speaking = None
            except Exception as e:                       # keep the voice thread alive
                print(f"Bofrot: speech error: {e}")
                if speaking is not None:
                    self.finished.emit(speaking)
                    speaking = None
        try:
            comtypes.CoUninitialize()
        except Exception:
            pass


if sys.platform == "darwin":
    from mac.voice import speaker_run
    Speaker._run = speaker_run
