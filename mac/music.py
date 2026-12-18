"""Music for Spotify and Apple Music: control when you ask, and dancing while something plays.

macOS asks you once before he may talk to your music app. So he only starts watching what's
playing after you've used a music command ("pause the music") and said yes.
"""
from __future__ import annotations

import queue
import time

from AppKit import NSWorkspace

from mac import system

VERB = {"play": "play", "pause": "pause", "toggle": "playpause", "next": "next track", "prev": "previous track"}
PLAYERS = {"com.spotify.client": "Spotify", "com.apple.Music": "Music"}
POLL_S = 4.0
allowed = lambda: False          # set by the app: you've said yes to music control before
on_allowed = lambda: None        # ...and this remembers that you did


def running() -> str | None:
    """The music app that's open (without asking it anything)."""
    ids = {str(a.bundleIdentifier() or "") for a in NSWorkspace.sharedWorkspace().runningApplications()}
    return next((name for bundle, name in PLAYERS.items() if bundle in ids), None)


def playing(player: str) -> bool:
    return system.script(f'tell application "{player}" to return (player state as text)', timeout=10) == "playing"


def media_run(self) -> None:
    next_look = 0.0
    while not self._stop.is_set():
        try:
            command = self._q.get(timeout=1)
        except queue.Empty:
            command = None
        player = running()
        if command is not None:
            if player is None:
                self.answered.emit(command, "")
                continue
            if command == "what":
                out = system.script(f'tell application "{player}"\nif player state is playing then return '
                                    f'(name of current track) & "|" & (artist of current track)\nreturn ""\nend tell', timeout=60)
            else:
                out = system.script(f'tell application "{player}" to {VERB.get(command, "pause")}', timeout=60)
            if out is not None and not allowed():
                on_allowed()
            self.answered.emit(command, (f"{out}|{player}" if out else "") if command == "what" else ("" if out is None else "ok"))
            next_look = 0.0
        if allowed() and time.monotonic() >= next_look:
            next_look = time.monotonic() + POLL_S
            now = player is not None and playing(player)
            self.app_id = player or ""
            if now != self.playing:
                self.playing = now
                self.playing_changed.emit(now)
