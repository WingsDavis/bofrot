"""v2: time-of-day behaviour.

  morning    the first time you're at the PC between 5:00 and 11:59: a good
             morning and a big stretch (once a day)
  lunch      between 12:30 and 14:30: a lunch reminder (once a day)
  late       between 23:00 and 0:59: "it's getting late" (once a night)
  very_late  between 1:00 and 4:59: "it's 2am, go to sleep", at most every
             45 minutes and three times a night

Pure logic. The app asks `due(now)` when you're at the PC and he's free, says
the line, then calls `done(kind, now)`. What has fired is kept in settings
("daytime") so a restart doesn't repeat it.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Callable

VERY_LATE_GAP = timedelta(minutes=45)
VERY_LATE_MAX = 3
KINDS = ("morning", "lunch", "late", "very_late")


def night_of(now: datetime) -> date:
    """The night a moment belongs to: 1am on the 6th is still the night of the 5th."""
    return (now - timedelta(hours=6)).date()


def window(kind: str, now: datetime) -> bool:
    t = now.time()
    if kind == "morning":
        return time(5, 0) <= t < time(12, 0)
    if kind == "lunch":
        return time(12, 30) <= t < time(14, 30)
    if kind == "late":
        return t >= time(23, 0) or t < time(1, 0)
    if kind == "very_late":
        return time(1, 0) <= t < time(5, 0)
    return False


class DayTime:
    def __init__(self, state: dict | None = None, save: Callable[[dict], None] | None = None) -> None:
        self.state: dict = dict(state) if isinstance(state, dict) else {}
        self._save = save

    def _key(self, kind: str, now: datetime) -> str:
        day = night_of(now) if kind in ("late", "very_late") else now.date()
        return day.isoformat()

    def due(self, now: datetime) -> str | None:
        for kind in KINDS:
            if not window(kind, now):
                continue
            entry = self.state.get(kind)
            key = self._key(kind, now)
            if kind == "very_late":
                if isinstance(entry, dict) and entry.get("night") == key:
                    if entry.get("count", 0) >= VERY_LATE_MAX:
                        continue
                    last = datetime.fromisoformat(entry["last"])
                    if now - last < VERY_LATE_GAP:
                        continue
                return kind
            if entry != key:
                return kind
        return None

    def done(self, kind: str, now: datetime) -> None:
        key = self._key(kind, now)
        if kind == "very_late":
            entry = self.state.get(kind)
            count = entry.get("count", 0) + 1 if isinstance(entry, dict) and entry.get("night") == key else 1
            self.state[kind] = {"night": key, "count": count, "last": now.isoformat(timespec="seconds")}
        else:
            self.state[kind] = key
        if kind == "very_late":
            self.state["late"] = key                  # past 1am: the "getting late" one is moot
        if self._save:
            self._save(dict(self.state))
