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
