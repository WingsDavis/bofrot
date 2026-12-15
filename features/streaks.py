"""v2: streaks and levels.

Finishing a focus session (10 XP) or ticking off a task (5 XP) earns XP. A
day where you did at least one of those is a "streak day"; streak days in a
row make a streak, and each streak day adds a bonus (5 XP per day of the
streak, up to 35). XP levels Bofrot up, and every level unlocks a trick he
can do when you say "do a trick" (and a confetti party on level up).

A day runs from 6am to 6am, like the diary. Pure logic; the state lives in
settings ("streaks").
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Callable

from features.daytime import night_of

XP = {"pomodoro": 10, "task": 5}
STREAK_BONUS = 5
STREAK_BONUS_MAX = 35
# XP needed for each level (level 1 at 0).
LEVELS = [0, 30, 80, 160, 280, 450, 700, 1000, 1400, 1900]
TITLES = ["Rookie", "Helper", "Sidekick", "Focus Buddy", "Hype Bot", "Task Crusher", "Legend",
          "Superstar", "Mythic", "Bofrot Supreme"]
# The trick unlocked at each level (index = level - 1).
TRICKS = ["wave", "juggle", "moonwalk", "dance", "zoomies", "chase_fly", "party", "hide", "stretch", "party"]
TRICK_NAMES = {"wave": "a wave", "juggle": "juggling", "moonwalk": "the moonwalk", "dance": "a dance",
               "zoomies": "the zoomies", "chase_fly": "fly catching", "party": "a confetti party",
               "hide": "hide and seek", "stretch": "a big stretch"}


def level_for(xp: int) -> int:
    lvl = 1
    for i, need in enumerate(LEVELS):
        if xp >= need:
            lvl = i + 1
    return lvl


class Streaks:
    def __init__(self, state: dict | None = None, save: Callable[[dict], None] | None = None,
                 clock: Callable[[], datetime] = datetime.now) -> None:
        st = state if isinstance(state, dict) else {}
        self.xp = int(st.get("xp", 0) or 0)
        self.streak = int(st.get("streak", 0) or 0)
        self.best = int(st.get("best", 0) or 0)
        self.last_day: str | None = st.get("last_day")
        self._save = save
        self._clock = clock

    # ----- reading --------------------------------------------------------------------------
    @property
    def level(self) -> int:
        return level_for(self.xp)

    @property
    def title(self) -> str:
        return TITLES[min(self.level, len(TITLES)) - 1]

    def to_next(self) -> int | None:
        """XP still needed for the next level (None at the top)."""
        lvl = self.level
        return LEVELS[lvl] - self.xp if lvl < len(LEVELS) else None

    def tricks(self) -> list[str]:
        """Unlocked tricks, without repeats, in unlock order."""
        out: list[str] = []
        for t in TRICKS[: self.level]:
            if t not in out:
                out.append(t)
        return out

    def current_streak(self) -> int:
        """The streak as it stands today (0 if yesterday was missed)."""
        if not self.last_day:
            return 0
        last = date.fromisoformat(self.last_day)
        today = night_of(self._clock())
        return self.streak if (today - last).days <= 1 else 0

    def broken(self) -> int:
        """How long the streak was if it has just been broken (yesterday missed), else 0."""
        if not self.last_day or self.streak < 2:
            return 0
        return self.streak if (night_of(self._clock()) - date.fromisoformat(self.last_day)).days > 1 else 0

    # ----- earning -------------------------------------------------------------------------
    def earn(self, kind: str) -> dict:
        """A focus session or a task. Returns what happened: xp gained, the streak if this
        was the first one today ("streak_day"), and the new level if he levelled up."""
        before = self.level
        gained = XP.get(kind, 0)
        today = night_of(self._clock())
        out: dict = {"xp": 0}
        if self.last_day != today.isoformat():
            continuing = self.last_day and (today - date.fromisoformat(self.last_day)).days == 1
            self.streak = self.streak + 1 if continuing else 1
            self.best = max(self.best, self.streak)
            self.last_day = today.isoformat()
            gained += min(STREAK_BONUS_MAX, STREAK_BONUS * self.streak)
            out["streak_day"] = self.streak
        self.xp += gained
        out["xp"] = gained
        if self.level > before:
            out["level_up"] = self.level
            out["trick"] = TRICKS[self.level - 1]
        self._store()
        return out

    def _store(self) -> None:
        if self._save:
            self._save({"xp": self.xp, "streak": self.streak, "best": self.best, "last_day": self.last_day})
