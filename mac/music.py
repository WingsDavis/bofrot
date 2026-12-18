"""Music control for Spotify and Apple Music, only when you ask (macOS checks with you first).

macOS doesn't tell other apps what's playing, so on a Mac he can't start dancing by himself.
"""
from __future__ import annotations

import queue

from mac import system

VERB = {"play": "play", "pause": "pause", "toggle": "playpause", "next": "next track", "prev": "previous track"}


def media_run(self) -> None:
    while not self._stop.is_set():
        try:
            command = self._q.get(timeout=1)
        except queue.Empty:
            continue
        player = next((p for p in ("Spotify", "Music") if system.script(f'application "{p}" is running') == "true"), None)
        if player is None:
            self.answered.emit(command, "")
        elif command == "what":
            out = system.script(f'tell application "{player}"\nif player state is playing then return (name of current track) '
                                f'& "|" & (artist of current track)\nreturn ""\nend tell', timeout=60)
            self.answered.emit(command, f"{out}|{player}" if out else "")
        elif command in VERB:
            out = system.script(f'tell application "{player}" to {VERB[command]}', timeout=60)
            self.answered.emit(command, "" if out is None else "ok")
