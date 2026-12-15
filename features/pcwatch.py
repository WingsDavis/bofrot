"""v2: reacting to your PC.

Small watchers, each fed a reading every few seconds by the app, each
returning an event (or None) when something worth reacting to happens. The
readers that talk to Windows are kept apart from the logic so the logic can
be tested.
"""
from __future__ import annotations

import time

WOKE_GAP = 120.0              # s of wall-clock time missing between two checks = the PC was asleep


class SleepWatch:
    """The laptop was asleep (or hibernating): the wall clock jumps between two checks."""

    def __init__(self, clock=time.time) -> None:
        self._clock = clock
        self._last: float | None = None

    def update(self) -> str | None:
        now = self._clock()
        last, self._last = self._last, now
        if last is not None and now - last > WOKE_GAP:
            return "woke"
        return None


# ----- Wi-Fi / internet ------------------------------------------------------------------------

def online() -> bool | None:
    """Does Windows think there's a network connection? None if it can't say."""
    import ctypes
    from ctypes import wintypes
    try:
        flags = wintypes.DWORD()
        return bool(ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(flags), 0))
    except (AttributeError, OSError):
        return None


class NetWatch:
    """"lost" after two offline readings in a row (a blip isn't worth panicking over),
    "back" when it returns. The first reading is quiet."""

    def __init__(self) -> None:
        self.state: str | None = None          # "up" / "down"
        self._offline_count = 0

    def update(self, is_online: bool | None) -> str | None:
        if is_online is None:
            return None
        if is_online:
            self._offline_count = 0
            was, self.state = self.state, "up"
            return "back" if was == "down" else None
        self._offline_count += 1
        if self.state is None:
            self.state = "down" if self._offline_count >= 2 else None
            return None
        if self.state == "up" and self._offline_count >= 2:
            self.state = "down"
            return "lost"
        return None
