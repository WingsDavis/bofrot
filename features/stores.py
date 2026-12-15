"""Reminders, notes, to-dos and countdowns, each saved as a JSON list in
%APPDATA%\\Bofrot\\ (reminders.json, notes.json, todos.json, countdowns.json).

With autosave=False nothing touches the disk (tests).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Callable

from data.storage import load_json, save_json
from features.nudges import Nudges
from features.pomodoro import Pomodoro


class ListStore:
    FILE = ""

    def __init__(self, autosave: bool = True) -> None:
        self._autosave = autosave
        data = load_json(self.FILE, []) if autosave else []
        self.items: list[dict[str, Any]] = [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []

    def save(self) -> None:
        if self._autosave:
            save_json(self.FILE, self.items)

    def __len__(self) -> int:
        return len(self.items)


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ----- reminders --------------------------------------------------------------------

class Reminders(ListStore):
    FILE = "reminders.json"

    def add(self, text: str, due: datetime) -> dict:
        item = {"text": text, "due": due.isoformat(timespec="seconds"), "created": _now_iso()}
        self.items.append(item)
        self.items.sort(key=lambda r: r["due"])
        self.save()
        return item

    @staticmethod
    def due_of(item: dict) -> datetime:
        return datetime.fromisoformat(item["due"])

    def pending(self) -> list[dict]:
        return sorted(self.items, key=lambda r: r["due"])

    def next_due(self) -> datetime | None:
        return self.due_of(self.pending()[0]) if self.items else None

    def pop_due(self, now: datetime) -> list[dict]:
        """Take every reminder whose time has come (they fire once)."""
        due = [r for r in self.items if self.due_of(r) <= now]
        if due:
            self.items = [r for r in self.items if r not in due]
            self.save()
        return due

    def remove(self, number: int) -> dict | None:
        """Remove by the number shown in the list (1-based, soonest first)."""
        items = self.pending()
        if not 1 <= number <= len(items):
            return None
        item = items[number - 1]
        self.items.remove(item)
        self.save()
        return item

    def clear(self) -> int:
        n = len(self.items)
        self.items = []
        self.save()
        return n


# ----- notes ---------------------------------------------------------------------

class Notes(ListStore):
    FILE = "notes.json"

    def add(self, text: str) -> dict:
        item = {"text": text, "created": _now_iso()}
        self.items.append(item)
        self.save()
        return item

    def remove(self, number: int) -> dict | None:
        if not 1 <= number <= len(self.items):
            return None
        item = self.items.pop(number - 1)
        self.save()
        return item

    def clear(self) -> int:
        n = len(self.items)
        self.items = []
        self.save()
        return n


# ----- to-dos ---------------------------------------------------------------------

class Todos(ListStore):
    FILE = "todos.json"

    def add(self, text: str) -> dict:
        item = {"text": text, "done": False, "created": _now_iso()}
        self.items.append(item)
        self.save()
        return item

    def open_items(self) -> list[dict]:
        return [t for t in self.items if not t["done"]]

    def find(self, ref: str) -> dict | None:
        """A task by its number in the list, or by words in its text."""
        ref = ref.strip().lower()
        if ref.isdigit():
            n = int(ref)
            return self.items[n - 1] if 1 <= n <= len(self.items) else None
        ref = re.sub(r"^(?:the|my)\s+", "", ref)
        matches = [t for t in self.items if ref and ref in t["text"].lower()]
        open_matches = [t for t in matches if not t["done"]]
        return (open_matches or matches or [None])[0]

    def mark_done(self, ref: str) -> dict | None:
        item = self.find(ref)
        if item and not item["done"]:
            item["done"] = True
            item["done_at"] = _now_iso()
            self.save()
        return item

    def remove(self, ref: str) -> dict | None:
        item = self.find(ref)
        if item:
            self.items.remove(item)
            self.save()
        return item

    def clear_done(self) -> int:
        n = len(self.items) - len(self.open_items())
        self.items = self.open_items()
        self.save()
        return n


# ----- countdowns -----------------------------------------------------------------

def event_key(name: str) -> str:
    """ "My Exam" / "the exam" / "your exam" -> "exam"."""
    name = name.lower().strip(" ?.!'\"")
    name = re.sub(r"^(?:my|the|our|your)\s+", "", name)
    return re.sub(r"\s+", " ", name)


HOLIDAYS = {"christmas": (12, 25), "xmas": (12, 25), "christmas day": (12, 25), "new year": (1, 1),
            "new year's day": (1, 1), "new years": (1, 1), "new year's": (1, 1), "halloween": (10, 31),
            "valentine's day": (2, 14), "valentines day": (2, 14), "valentine's": (2, 14), "valentines": (2, 14)}


class Countdowns(ListStore):
    FILE = "countdowns.json"

    def __init__(self, autosave: bool = True) -> None:
        super().__init__(autosave)
        # Events more than a day in the past are done with.
        today = date.today()
        keep = [c for c in self.items if date.fromisoformat(c["date"]) >= today - timedelta(days=1)]
        if len(keep) != len(self.items):
            self.items = keep
            self.save()

    def set(self, name: str, when: date) -> dict:
        key = event_key(name)
        self.items = [c for c in self.items if c["key"] != key]
        item = {"name": name.strip(), "key": key, "date": when.isoformat()}
        self.items.append(item)
        self.items.sort(key=lambda c: c["date"])
        self.save()
        return item

    def get(self, name: str, today: date) -> tuple[str, date] | None:
        """A saved event, or a known holiday. -> (display name, date)."""
        key = event_key(name)
        for c in self.items:
            if c["key"] == key:
                return c["name"], date.fromisoformat(c["date"])
        for c in self.items:                           # "exam" finds "maths exam"
            if key and (key in c["key"] or c["key"] in key):
                return c["name"], date.fromisoformat(c["date"])
        if key in HOLIDAYS:
            m, d = HOLIDAYS[key]
            when = date(today.year, m, d)
            if when < today:
                when = date(today.year + 1, m, d)
            pretty = {"xmas": "Christmas", "new years": "New Year", "new year's": "New Year",
                      "valentines": "Valentine's Day", "valentine's": "Valentine's Day"}.get(key, key.title())
            return pretty, when
        return None

    def remove(self, name: str) -> dict | None:
        key = event_key(name)
        for c in self.items:
            if c["key"] == key or (key and key in c["key"]):
                self.items.remove(c)
                self.save()
                return c
        return None


def _habits(autosave: bool):
    from features.habits import Habits              # v2
    return Habits(autosave)


@dataclass
class Features:
    reminders: Reminders = field(default_factory=lambda: Reminders(False))
    notes: Notes = field(default_factory=lambda: Notes(False))
    todos: Todos = field(default_factory=lambda: Todos(False))
    countdowns: Countdowns = field(default_factory=lambda: Countdowns(False))
    pomodoro: Pomodoro = field(default_factory=lambda: Pomodoro(False))
    nudges: Nudges = field(default_factory=Nudges)
    habits: "Habits" = field(default_factory=lambda: _habits(False))

    @classmethod
    def load(cls, nudge_config: dict | None = None,
             save_nudges: Callable[[dict], None] | None = None) -> "Features":
        """The saved lists and timers from %APPDATA%\\Bofrot."""
        return cls(Reminders(), Notes(), Todos(), Countdowns(), Pomodoro(),
                   Nudges(nudge_config, save_nudges), _habits(True))
