"""v2: habit tracker."""
from __future__ import annotations

import random
import unittest
from datetime import date, datetime, timedelta

from features import habits as H
from features.stores import Features

TODAY = date(2027, 3, 10)


def handler():
    from brain.commands import CommandHandler
    from data.memory import Memory
    f = Features()
    h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1),
                       clock=lambda: datetime(2027, 3, 10, 12, 0), features=f)
    h.ai_ready = lambda: True
    return h, f


class Logic(unittest.TestCase):
    def test_keys_match_loosely(self):
        self.assertEqual(H.key_of("Reading"), H.key_of("read"))
        self.assertEqual(H.key_of("prayer"), H.key_of("prayed"))
        self.assertEqual(H.key_of("the gym"), "gym")

    def test_streaks(self):
        h = {"name": "gym", "key": "gym", "days": []}
        for i in (0, 1, 2, 4):
            h["days"].append((TODAY - timedelta(days=i)).isoformat())
        self.assertEqual(H.streak(h, TODAY), 3)
        self.assertEqual(H.last_week(h, TODAY), 4)
        self.assertEqual(H.week_marks(h, TODAY), "☆☆★☆★★★")
        h["days"].remove(TODAY.isoformat())
        self.assertEqual(H.streak(h, TODAY), 2)              # today not done yet: still counts to yesterday
        self.assertEqual(H.evening_due([h], TODAY), [h])
        self.assertEqual(H.evening_due([{"name": "x", "key": "x", "days": []}], TODAY), [])


class Commands(unittest.TestCase):
    def test_flow(self):
        h, f = handler()
        self.assertIn("No habits", h.handle("show my habits").text)
        self.assertIn("gym", h.handle("track gym").text)
        h.handle("track reading")
        h.handle("new habit: prayer")
        self.assertIn("already", h.handle("track the gym").text)
        r = h.handle("I went to the gym")
        self.assertIn("gym", r.text)
        self.assertTrue(H.done_on(f.habits.find("gym"), TODAY))
        self.assertIn("already", h.handle("gym done").text)
        h.handle("I read today")
        self.assertTrue(H.done_on(f.habits.find("reading"), TODAY))
        h.handle("I prayed")
        self.assertTrue(H.done_on(f.habits.find("prayer"), TODAY))
        h.handle("I didn't do reading")
        self.assertFalse(H.done_on(f.habits.find("reading"), TODAY))
        card = h.handle("habits").card
        self.assertEqual(len(card.items), 3)
        self.assertIn("stopped", h.handle("stop tracking prayer").text)
        self.assertEqual(len(f.habits.items), 2)

    def test_streak_line(self):
        h, f = handler()
        h.handle("track gym")
        g = f.habits.find("gym")
        g["days"] = [(TODAY - timedelta(days=i)).isoformat() for i in (1, 2, 3)]
        text = h.handle("did gym").text                       # either streak line: both say 4 and gym
        self.assertIn("4", text)
        self.assertIn("gym", text)

    def test_other_commands_unharmed(self):
        h, f = handler()
        h.handle("track gym")
        f.todos.add("buy milk")
        r = h.handle("done 1")                                # a to-do, not a habit
        self.assertTrue(f.todos.items[0]["done"])
        self.assertEqual(h.handle("undo tidy").action, "tidy:undo")

    def test_lines(self):
        from brain.lines import pick
        for key in ("habit_added", "habit_exists", "habit_removed", "habit_unknown", "habit_none", "habit_show",
                    "habit_done", "habit_streak", "habit_already", "habit_undone", "habit_evening"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", habit="gym", days="3"))


if __name__ == "__main__":
    unittest.main()
