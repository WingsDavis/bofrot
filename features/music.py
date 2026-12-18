"""v2: music. Control whatever's playing (Spotify, a browser, any app that shows up in
Windows' media controls) and dance while it plays.

Talks to the Windows media session (GlobalSystemMediaTransportControlsSessionManager)
from a background thread with its own asyncio loop. It checks every couple of seconds
whether something is playing; the song's title is only read when you ask for it.
"""
from __future__ import annotations

import sys
import asyncio
import math
import queue
import random
import threading
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal

from character.tween import Timeline

if TYPE_CHECKING:
    from character.animator import Animator

PLAYING = 4                         # GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING
POLL_S = 2.0
DANCE_AFTER_S = 6.0                 # music playing this long before he starts grooving
DANCE_GAP_S = (18.0, 35.0)          # between grooves while it keeps playing
MEETING_APPS = ("zoom", "teams", "webex", "skype", "slack")   # a call isn't music


class Media(QObject):
    """The media session, from a worker thread. Signals arrive on the Qt thread."""
    playing_changed = Signal(bool)
    answered = Signal(str, str)        # (what was asked, "title|artist|app" or "" if nothing)

    def __init__(self) -> None:
        super().__init__()
        self.playing = False
        self.app_id = ""
        self._q: queue.Queue[str] = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="bofrot-media", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def send(self, command: str) -> None:
        """"play", "pause", "toggle", "next", "prev" or "what"."""
        self.start()
        self._q.put(command)

    # ----- worker thread ----------------------------------------------------------------
    def _run(self) -> None:
        try:
            asyncio.run(self._main())
        except Exception:
            pass

    async def _main(self) -> None:
        try:
            from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M
        except ImportError:
            return
        mgr = None
        next_poll = 0.0
        while not self._stop.is_set():
            try:
                if mgr is None:
                    mgr = await M.request_async()
                while not self._q.empty():
                    await self._do(mgr, self._q.get_nowait())
                    next_poll = 0.0
                if time.monotonic() >= next_poll:
                    next_poll = time.monotonic() + POLL_S
                    s = mgr.get_current_session()
                    app = (s.source_app_user_model_id or "") if s is not None else ""
                    playing = s is not None and s.get_playback_info().playback_status == PLAYING
                    self.app_id = app
                    if playing != self.playing:
                        self.playing = playing
                        self.playing_changed.emit(playing)
            except Exception:
                mgr = None
            await asyncio.sleep(0.25)

    async def _do(self, mgr, cmd: str) -> None:
        s = mgr.get_current_session()
        if s is None:
            self.answered.emit(cmd, "")
            return
        if cmd == "what":
            props = await s.try_get_media_properties_async()
            title = (props.title or "").strip() if props else ""
            artist = (props.artist or "").strip() if props else ""
            self.answered.emit(cmd, f"{title}|{artist}|{s.source_app_user_model_id or ''}" if title else "")
            return
        if cmd == "toggle":
            ok = await s.try_toggle_play_pause_async()
        elif cmd == "play":
            ok = await s.try_play_async()
        elif cmd == "pause":
            ok = await s.try_pause_async()
        elif cmd == "next":
            ok = await s.try_skip_next_async()
        elif cmd == "prev":
            ok = await s.try_skip_previous_async()
        else:
            return
        self.answered.emit(cmd, "ok" if ok else "")


def is_meeting(app_id: str) -> bool:
    a = app_id.lower()
    return any(m in a for m in MEETING_APPS)


def app_name(app_id: str) -> str:
    """'Spotify.exe' / 'SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify' / 'Chrome' -> a friendly name."""
    a = app_id.split("!")[-1].split("\\")[-1]
    a = a.removesuffix(".exe").removesuffix(".EXE")
    for known in ("Spotify", "Chrome", "Edge", "Firefox", "VLC", "Brave", "Opera", "iTunes", "YouTube Music"):
        if known.lower() in app_id.lower():
            return known
    return a or "your player"


def groove(a: "Animator", rng: random.Random | None = None, dur: float = 6.0) -> float:
    """A little dance to the music: one of a few styles, with notes floating up."""
    rng = rng or random.Random()
    style = rng.choice(("bop", "sway", "bounce"))
    bpm = rng.uniform(1.6, 2.2)                     # beats per second
    w = 2 * math.pi * bpm
    tl = Timeline()
    fade = lambda u: min(1.0, 6 * u, 6 * (1 - u))   # ease in and out of the groove
    if style == "bop":                                # head-bopping
        tl.curve("head_tilt", 0.0, dur, lambda u: 8 * math.sin(u * dur * w) * fade(u))
        tl.curve("squash", 0.0, dur, lambda u: 0.04 * abs(math.sin(u * dur * w)) * fade(u))
    elif style == "sway":                             # side to side
        tl.curve("lean", 0.0, dur, lambda u: 10 * math.sin(u * dur * w / 2) * fade(u))
        tl.curve("head_tilt", 0.0, dur, lambda u: -6 * math.sin(u * dur * w / 2 + 0.6) * fade(u))
    else:                                             # little hops on the beat
        tl.curve("lift", 0.0, dur, lambda u: 7 * abs(math.sin(u * dur * w / 2)) * fade(u))
        tl.curve("lean", 0.0, dur, lambda u: 5 * math.sin(u * dur * w / 4) * fade(u))
    a.play(tl)
    a.express("excited", hold=dur)
    a.effects.add("notes", a.now())
    return dur


class DanceTimer:
    """When to groove: after music's been playing a few seconds, then every so often."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.since: float | None = None
        self.next_at = 0.0

    def update(self, playing: bool, now: float) -> bool:
        if not playing:
            self.since = None
            return False
        if self.since is None:
            self.since = now
            self.next_at = now + DANCE_AFTER_S
        if now >= self.next_at:
            self.next_at = now + self.rng.uniform(*DANCE_GAP_S)
            return True
        return False


if sys.platform == "darwin":
    from mac.music import media_run
    Media._run = media_run
