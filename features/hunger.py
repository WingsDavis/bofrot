"""v2: feed him a bofrot. His hunger meter.

Hunger is worked out from when he was last fed, so it keeps building while
Bofrot is closed too (but not past 100%):

    0-39%   full        nothing to say
    40-69%  peckish     drops a hint now and then
    70%+    hungry      asks for food, and his mood slowly sours until fed

A bofrot takes hunger down by FEED_AMOUNT (a full tummy can't go below 0).
Pure logic; the app keeps `fed_at` and `base` in settings ("hunger").
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

PER_HOUR = 12.0              # hunger gained per hour (empty to starving in about 8 h)
FEED_AMOUNT = 60.0           # one bofrot
PECKISH, HUNGRY = 40.0, 70.0
HINT_GAP = timedelta(minutes=45)     # between hungry/peckish hints


class Hunger:
    def __init__(self, state: dict | None = None, save: Callable[[dict], None] | None = None,
                 clock: Callable[[], datetime] = datetime.now) -> None:
        self._clock = clock
        self._save = save
        state = state if isinstance(state, dict) else {}
        try:
            self.fed_at = datetime.fromisoformat(state["fed_at"])
            self.base = float(state.get("base", 0.0))
        except (KeyError, TypeError, ValueError):
            self.fed_at, self.base = clock(), 20.0          # a brand-new Bofrot is a little peckish later
        try:
            self.hinted_at = datetime.fromisoformat(state["hinted_at"])
        except (KeyError, TypeError, ValueError):
            self.hinted_at = None

    @property
    def percent(self) -> int:
        hours = max(0.0, (self._clock() - self.fed_at).total_seconds() / 3600)
        return int(min(100.0, self.base + hours * PER_HOUR))

    @property
    def level(self) -> str:
        p = self.percent
        return "hungry" if p >= HUNGRY else "peckish" if p >= PECKISH else "full"

    def feed(self) -> str:
        """Eat one bofrot. Returns how he feels about it: "starving", "yum" or "stuffed"."""
        before = self.percent
        self.base = max(0.0, before - FEED_AMOUNT)
        self.fed_at = self._clock()
        self._store()
        if before >= HUNGRY:
            return "starving"
        return "stuffed" if before < 15 else "yum"

    def hint_due(self) -> bool:
        if self.level == "full":
            return False
        now = self._clock()
        return self.hinted_at is None or now - self.hinted_at >= HINT_GAP

    def hinted(self) -> None:
        self.hinted_at = self._clock()
        self._store()

    def _store(self) -> None:
        if self._save:
            state = {"fed_at": self.fed_at.isoformat(timespec="seconds"), "base": round(self.base, 1)}
            if self.hinted_at:
                state["hinted_at"] = self.hinted_at.isoformat(timespec="seconds")
            self._save(state)
