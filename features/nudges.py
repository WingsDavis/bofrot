"""Gentle repeating nudges: drink water, stretch.

Each kind has an interval in minutes (0 = off), stored in settings.json under
"nudges" so the settings window (stage 12) can edit it. Pure logic: the app
asks `due(now)` now and then, and decides whether the moment is right
(you're at the PC, not in a focus session, he isn't mid-sentence).
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

KINDS = ("water", "stretch")
DEFAULTS = {"water": 60, "stretch": 60}
LABELS = {"water": "drink water", "stretch": "stretch"}
MIN_MINUTES, MAX_MINUTES = 5, 600


class Nudges:
    def __init__(self, config: dict | None = None,
                 save: Callable[[dict], None] | None = None,
                 now: datetime | None = None) -> None:
        cfg = dict(DEFAULTS)
        if isinstance(config, dict):
            cfg.update({k: int(v) for k, v in config.items() if k in KINDS and isinstance(v, (int, float))})
        self.config = cfg
        self._save = save
        now = now or datetime.now()
        # Stagger the kinds so they don't arrive together: water first,
        # stretch half an interval later.
        self.next_at: dict[str, datetime | None] = {}
        for i, kind in enumerate(KINDS):
            self._schedule(kind, now, offset=0.5 * i)

    def interval(self, kind: str) -> int:
        return self.config.get(kind, 0)

    def enabled(self, kind: str) -> bool:
        return self.interval(kind) > 0

    def _schedule(self, kind: str, now: datetime, offset: float = 0.0) -> None:
        minutes = self.interval(kind)
        self.next_at[kind] = now + timedelta(minutes=minutes * (1 + offset)) if minutes > 0 else None

    def set_interval(self, kind: str, minutes: int, now: datetime) -> int:
        """Turn a kind on with a new interval; returns the interval actually used."""
        minutes = max(MIN_MINUTES, min(MAX_MINUTES, int(minutes)))
        self.config[kind] = minutes
        self._schedule(kind, now)
        self._persist()
        return minutes

    def enable(self, kind: str, now: datetime) -> int:
        if not self.enabled(kind):
            # A disabled kind keeps its old interval as a negative number.
            self.config[kind] = abs(self.config.get(kind, 0)) or DEFAULTS[kind]
            self._schedule(kind, now)
            self._persist()
        return self.interval(kind)

    def disable(self, kind: str) -> None:
        # Remember the interval as a negative number, so turning it back on
        # restores what you had.
        if self.enabled(kind):
            self.config[kind] = -self.config[kind]
        self.next_at[kind] = None
        self._persist()

    def due(self, now: datetime) -> str | None:
        """The kind that's waiting the longest, if any is due."""
        ready = [(t, k) for k, t in self.next_at.items() if t is not None and t <= now]
        return min(ready)[1] if ready else None

    def done(self, kind: str, now: datetime) -> None:
        """A nudge was shown: the next one is a full interval away."""
        self._schedule(kind, now)

    def postpone(self, kind: str, now: datetime, minutes: float) -> None:
        if self.next_at.get(kind) is not None:
            self.next_at[kind] = now + timedelta(minutes=minutes)

    def next_due(self) -> datetime | None:
        times = [t for t in self.next_at.values() if t is not None]
        return min(times) if times else None

    def _persist(self) -> None:
        if self._save:
            self._save(dict(self.config))
