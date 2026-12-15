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


# ----- disk space --------------------------------------------------------------------------------

LOW_DISK_GB = 5.0             # free space under this (or under 5%) is "low"
LOW_DISK_GAP = 6 * 3600.0     # s between two "I'm stuffed" moments


def system_disk() -> tuple[float, float] | None:
    """(free GB, free fraction) of the Windows drive."""
    import os
    import shutil
    try:
        u = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
    except OSError:
        return None
    return u.free / 1024 ** 3, u.free / u.total if u.total else 1.0


class DiskWatch:
    """"low" when the system drive is nearly full: once at most every few hours."""

    def __init__(self, clock=time.monotonic, gap: float = LOW_DISK_GAP) -> None:
        self._clock = clock
        self._gap = gap
        self._said_at: float | None = None

    def update(self, reading: tuple[float, float] | None) -> str | None:
        if reading is None:
            return None
        free_gb, frac = reading
        if free_gb >= LOW_DISK_GB and frac >= 0.05:
            return None
        now = self._clock()
        if self._said_at is not None and now - self._said_at < self._gap:
            return None
        self._said_at = now
        return "low"
