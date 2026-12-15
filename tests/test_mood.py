"""Tests for Bofrot's mood model and antic picking."""
from __future__ import annotations

import random
import unittest

from character import antics
from features import mood as M


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class MoodTests(unittest.TestCase):
    def setUp(self):
        self.c = Clock()
        self.m = M.Mood(15, self.c)

    def test_levels_and_bounce(self):
        for v, lvl in ((80, "great"), (30, "good"), (0, "okay"), (-30, "low"), (-80, "grumpy")):
            self.m.value = v
            self.assertEqual(self.m.level, lvl)
        self.m.value = -100
        self.assertAlmostEqual(self.m.bounce, 0.75)
        self.m.value = 100
        self.assertAlmostEqual(self.m.bounce, 1.3)

    def test_clicks_escalate(self):
        kinds = []
        for _ in range(8):
            kinds.append(self.m.click())
            self.c.t += 1
        self.assertEqual(kinds[:3], ["pat"] * 3)
        self.assertIn("annoyed", kinds)
        self.assertEqual(kinds[-1], "angry")

    def test_slow_clicks_are_pats(self):
        for _ in range(10):
            self.assertEqual(self.m.click(), "pat")
            self.c.t += 20
        self.assertGreater(self.m.value, 15)

    def test_good_things_lift_mood(self):
        self.m.event("task")
        self.m.event("pomodoro")
        self.assertEqual(self.m.value, 33)
        self.m.event("insult")
        self.assertEqual(self.m.value, 21)

    def test_ignored_sinks_and_sulks(self):
        for _ in range(60):                       # an hour at the PC, ignoring him
            self.c.t += 60
            self.m.tick(user_active=True)
        self.assertTrue(self.m.should_sulk())
        self.assertLess(self.m.value, 15)
        self.m.attention()
        self.assertFalse(self.m.should_sulk())

    def test_time_away_is_not_ignoring(self):
        for _ in range(120):
            self.c.t += 60
            self.m.tick(user_active=False)
        self.assertFalse(self.m.should_sulk())
        self.assertAlmostEqual(self.m.value, 15, places=3)

    def test_drifts_back_to_rest(self):
        self.m.value = 90
        for _ in range(240):
            self.c.t += 60
            self.m.attention()
            self.m.tick(user_active=True)
        self.assertLess(self.m.value, 30)

    def test_clamped(self):
        for _ in range(30):
            self.m.event("all_tasks")
        self.assertEqual(self.m.value, 100)


class AnticPicking(unittest.TestCase):
    def test_no_repeat_and_mood_weights(self):
        rng = random.Random(3)
        last = None
        for _ in range(200):
            name = antics.pick("grumpy", rng, last)
            self.assertNotEqual(name, last)
            self.assertNotIn(name, ("wave", "juggle", "chase_fly"))
            last = name
        self.assertEqual(set(antics.ANTICS) - set(antics.VETERAN), set(antics.WEIGHTS["great"]))   # veteran ones are picked apart


if __name__ == "__main__":
    unittest.main()
