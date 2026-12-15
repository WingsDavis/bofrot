"""v2: morning briefing."""
from __future__ import annotations

import random
import unittest
from datetime import date, datetime, timedelta

from features import briefing as Br
from features.stores import Features


def features() -> Features:
    return Features.in_memory() if hasattr(Features, "in_memory") else Features()


class Build(unittest.TestCase):
    NOW = datetime(2027, 3, 1, 8, 0)

    def test_empty(self):
        parts, card = Br.build(features(), self.NOW)
        self.assertEqual(parts, [])
        self.assertIsNone(card)

    def test_full_day(self):
        f = features()
        f.reminders.add("dentist", datetime(2027, 3, 1, 9, 30))
        f.reminders.add("call mum", datetime(2027, 3, 1, 18, 0))
        f.reminders.add("tomorrow thing", datetime(2027, 3, 2, 9, 0))      # not today
        f.reminders.add("already gone", datetime(2027, 3, 1, 7, 0))        # earlier today
        f.todos.add("finish essay")
        f.countdowns.set("maths exam", date(2027, 3, 6))
        f.countdowns.set("holiday", date(2027, 6, 1))                      # too far off
        parts, card = Br.build(f, self.NOW, birthday="03-04", weather={"temp": 13.2, "code": 3})
        text = Br.sentence(parts)
        self.assertIn("2 reminders today, the first at 9:30 am", text)
        self.assertIn("1 task on your list", text)
        self.assertIn("maths exam is in 5 days", text)
        self.assertIn("your birthday's in 3 days", text)
        self.assertNotIn("holiday", text)
        self.assertIn("Weather: 13°C, cloudy", [t for t, _ in card.items])

    def test_sentence(self):
        self.assertEqual(Br.sentence(["a"]), "a")
        self.assertEqual(Br.sentence(["a", "b", "c"]), "a, b and c")


class Commands(unittest.TestCase):
    def test_brief_me(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        f = features()
        now = datetime.now().replace(hour=8, minute=0)
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1), clock=lambda: now, features=f)
        h.ai_ready = lambda: True
        self.assertIn("Nothing planned", h.handle("what's on today?").text)
        f.todos.add("water the plants")
        r = h.handle("brief me")
        self.assertIn("1 task", r.text)
        self.assertEqual(r.card.title, "Today")
        r = h.briefing(morning=True)
        self.assertIn("1 task", r.text)

    def test_lines(self):
        from brain.lines import pick
        for key in ("brief", "brief_morning", "brief_empty"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", today="1 task on your list"))


if __name__ == "__main__":
    unittest.main()
