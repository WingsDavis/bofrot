"""v2: habit tracker. "track gym", "I went to the gym", "show my habits".

Each habit keeps the days you did it. He shows streaks, and in the evening reminds
you about habits you've been keeping up but haven't done today.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from features.stores import ListStore

KEEP_DAYS = 400
EVENING_HOUR = 19


def key_of(name: str) -> str:
    name = name.lower().strip(" .!?")
    name = re.sub(r"^(?:my|the|a|an|to|going to|go to|went to|doing|do|did)\s+", "", name)
    name = re.sub(r"^(?:the)\s+", "", name)
    name = re.sub(r"[^a-z0-9 ]+", "", name)
    words = [w for w in name.split() if w not in ("today", "habit", "again")]
    # A rough stem so "reading", "read", "reads" and "prayers", "prayed", "pray" match.
    stems = [re.sub(r"(?:ers|er|ing|ed|s)$", "", w) if len(w) > 4 else w for w in words]
    return " ".join(stems)


class Habits(ListStore):
    FILE = "habits.json"

    def find(self, text: str) -> dict | None:
        k = key_of(text)
        if not k:
            return None
        for h in self.items:
            if h["key"] == k:
                return h
        for h in self.items:                          # "I went to the gym this morning" finds "gym"
            if re.search(rf"\b{re.escape(h['key'])}\b", k) or re.search(rf"\b{re.escape(k)}\b", h["key"]):
                return h
        return None

    def add(self, name: str) -> tuple[dict, bool]:
        """-> (habit, newly added)."""
        h = self.find(name)
        if h is not None:
            return h, False
        h = {"name": name.strip(" .!?").lower(), "key": key_of(name), "days": []}
        self.items.append(h)
        self.save()
        return h, True

    def remove(self, name: str) -> dict | None:
        h = self.find(name)
        if h is not None:
            self.items.remove(h)
            self.save()
        return h

    def done(self, h: dict, day: date) -> bool:
        """Mark today; False if it was already marked."""
        d = day.isoformat()
        if d in h["days"]:
            return False
        h["days"] = sorted(set(h["days"]) | {d})[-KEEP_DAYS:]
        self.save()
        return True

    def undo(self, h: dict, day: date) -> bool:
        d = day.isoformat()
        if d not in h["days"]:
            return False
        h["days"].remove(d)
        self.save()
        return True


def done_on(h: dict, day: date) -> bool:
    return day.isoformat() in h["days"]


def streak(h: dict, today: date) -> int:
    """Days in a row up to today (or up to yesterday, if today isn't done yet)."""
    days = set(h["days"])
    d = today if today.isoformat() in days else today - timedelta(days=1)
    n = 0
    while d.isoformat() in days:
        n += 1
        d -= timedelta(days=1)
    return n


def last_week(h: dict, today: date) -> int:
    return sum(1 for i in range(7) if (today - timedelta(days=i)).isoformat() in h["days"])


def week_marks(h: dict, today: date) -> str:
    """The last 7 days, oldest first: ★ done, ☆ not (the same size in Segoe UI, unlike ●○)."""
    return "".join("★" if (today - timedelta(days=i)).isoformat() in h["days"] else "☆" for i in range(6, -1, -1))


def evening_due(habits: list[dict], today: date) -> list[dict]:
    """Habits you've done at least twice this week but not yet today."""
    return [h for h in habits if not done_on(h, today) and last_week(h, today) >= 2]
