"""v2: he gets older."""
from __future__ import annotations

import random
import unittest
from datetime import date, timedelta

from character import antics
from features.age import Age, describe


class Ageing(unittest.TestCase):
    def test_stages(self):
        born = date(2026, 1, 1)
        a = Age(born)
        self.assertEqual(a.stage(born), "new")
        self.assertEqual(a.stage(born + timedelta(days=10)), "settled")
        self.assertTrue(a.veteran(born + timedelta(days=30)))
        self.assertEqual(a.stage(born + timedelta(days=400)), "elder")

    def test_milestones_once_each(self):
        born = date(2026, 1, 1)
        a = Age(born)
        self.assertIsNone(a.milestone_due(born + timedelta(days=3)))
        self.assertEqual(a.milestone_due(born + timedelta(days=8)), 7)
        a.celebrate(7)
        self.assertIsNone(a.milestone_due(born + timedelta(days=9)))
        self.assertEqual(a.milestone_due(born + timedelta(days=120)), 100)   # missed 30: no pile-up
        a.celebrate(100)
        self.assertEqual(a.celebrated, [7, 30, 100])

    def test_describe(self):
        self.assertIn("first day", describe(0))
        self.assertEqual(describe(12), "12 days old")
        self.assertEqual(describe(90), "3 months old (90 days)")
        self.assertEqual(describe(800), "2 years old (800 days)")

    def test_veteran_antics(self):
        rng = random.Random(4)
        picks = {antics.pick("great", rng, None, veteran=True) for _ in range(200)}
        self.assertTrue(set(antics.VETERAN) <= picks)
        rng = random.Random(4)
        self.assertFalse(set(antics.VETERAN) & {antics.pick("great", rng) for _ in range(200)})
        for name in antics.VETERAN:
            self.assertIn(name, antics.ANTICS)


class Commands(unittest.TestCase):
    def test_how_old(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        h.age_days = lambda: 12
        self.assertIn("12 days", h.handle("how old are you?").text)
        h.age_days = lambda: 45
        self.assertIn("45 days", h.handle("how long have we been together").text)

    def test_lines(self):
        from brain.lines import pick
        for key in ("age_ask", "age_ask_veteran", "age_milestone", "age_veteran", "veteran_story"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", age="12 days old", left="18", days="30"))


if __name__ == "__main__":
    unittest.main()
