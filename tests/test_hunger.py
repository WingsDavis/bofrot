"""v2: feed him a bofrot."""
from __future__ import annotations

import random
import unittest
from datetime import datetime, timedelta

from features.hunger import Hunger


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 15, 9, 0)

    def __call__(self):
        return self.t

    def later(self, hours):
        self.t += timedelta(hours=hours)


class Meter(unittest.TestCase):
    def test_gets_hungry_over_time(self):
        c = Clock()
        h = Hunger({"fed_at": c.t.isoformat(), "base": 0}, clock=c)
        self.assertEqual(h.level, "full")
        c.later(4)
        self.assertEqual(h.level, "peckish")
        c.later(2)
        self.assertEqual(h.level, "hungry")
        c.later(20)
        self.assertEqual(h.percent, 100)

    def test_feeding(self):
        c = Clock()
        saved = {}
        h = Hunger({"fed_at": c.t.isoformat(), "base": 80}, save=saved.update, clock=c)
        self.assertEqual(h.feed(), "starving")
        self.assertEqual(h.percent, 20)
        self.assertEqual(h.feed(), "yum")
        self.assertEqual(h.feed(), "stuffed")
        self.assertEqual(h.percent, 0)
        self.assertEqual(Hunger(saved, clock=c).percent, 0)                  # survives a restart

    def test_hints_are_spaced_out(self):
        c = Clock()
        h = Hunger({"fed_at": c.t.isoformat(), "base": 75}, clock=c)
        self.assertTrue(h.hint_due())
        h.hinted()
        c.later(0.5)
        self.assertFalse(h.hint_due())
        c.later(0.5)
        self.assertTrue(h.hint_due())

    def test_full_means_no_hints(self):
        c = Clock()
        self.assertFalse(Hunger({"fed_at": c.t.isoformat(), "base": 0}, clock=c).hint_due())

    def test_bad_state_starts_fresh(self):
        self.assertLess(Hunger({"fed_at": "nonsense"}).percent, 40)


class Commands(unittest.TestCase):
    def handler(self, level=("peckish", 55)):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        h.hunger_level = lambda: level
        return h

    def test_feed_commands(self):
        h = self.handler()
        for said in ("feed you", "here's a bofrot", "have a snack", "snack time", "eat a bofrot"):
            self.assertEqual(h.handle(said).action, "feed:give", said)

    def test_are_you_hungry(self):
        r = self.handler(("hungry", 82)).handle("are you hungry?")
        self.assertIsNone(r.ai_query)
        self.assertIn("82", r.text)

    def test_lines(self):
        from brain.lines import pick
        keys = ["feed_ask", "fed_starving", "fed_yum", "fed_stuffed", "hunger_peckish", "hunger_hungry",
                "hunger_ask_full", "hunger_ask_peckish", "hunger_ask_hungry"]
        for key in keys:
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", percent="50"), key)


if __name__ == "__main__":
    unittest.main()
