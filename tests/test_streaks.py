"""v2: streaks and levels."""
from __future__ import annotations

import random
import unittest
from datetime import datetime, timedelta

from features.streaks import LEVELS, TRICK_NAMES, TRICKS, Streaks, level_for


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 15, 10, 0)

    def __call__(self):
        return self.t


class Earning(unittest.TestCase):
    def test_first_of_the_day_starts_a_streak(self):
        c = Clock()
        s = Streaks(clock=c)
        r = s.earn("pomodoro")
        self.assertEqual(r["streak_day"], 1)
        self.assertEqual(r["xp"], 10 + 5)
        r = s.earn("task")
        self.assertNotIn("streak_day", r)
        self.assertEqual(r["xp"], 5)

    def test_streak_grows_and_breaks(self):
        c = Clock()
        saved = {}
        s = Streaks(save=saved.update, clock=c)
        for _ in range(3):
            s.earn("task")
            c.t += timedelta(days=1)
        self.assertEqual(s.streak, 3)
        self.assertEqual(s.current_streak(), 3)          # today not done yet, still alive
        c.t += timedelta(days=1)                           # missed a day
        self.assertEqual(s.current_streak(), 0)
        self.assertEqual(s.broken(), 3)
        s.earn("task")
        self.assertEqual((s.streak, s.best), (1, 3))
        self.assertEqual(Streaks(saved, clock=c).best, 3)   # survives a restart

    def test_1am_is_the_same_day(self):
        c = Clock()
        c.t = datetime(2026, 12, 15, 22, 0)
        s = Streaks(clock=c)
        s.earn("task")
        c.t = datetime(2026, 12, 16, 1, 30)
        self.assertNotIn("streak_day", s.earn("task"))

    def test_level_up_unlocks_a_trick(self):
        s = Streaks({"xp": LEVELS[1] - 1, "last_day": "2026-12-15", "streak": 1}, clock=Clock())
        r = s.earn("task")
        self.assertEqual(r["level_up"], 2)
        self.assertEqual(r["trick"], TRICKS[1])
        self.assertIn(TRICKS[1], s.tricks())

    def test_levels(self):
        self.assertEqual(level_for(0), 1)
        self.assertEqual(level_for(LEVELS[-1] + 99999), len(LEVELS))
        self.assertIsNone(Streaks({"xp": LEVELS[-1]}).to_next())
        self.assertTrue(all(t in TRICK_NAMES for t in TRICKS))


class Commands(unittest.TestCase):
    def handle(self, text):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        return h.handle(text).action

    def test_commands(self):
        for said in ("do a trick", "show me a trick", "another trick", "trick"):
            self.assertEqual(self.handle(said), "trick:any", said)
        for said in ("what's my streak?", "what level are you", "level", "show me your level"):
            self.assertEqual(self.handle(said), "streak:show", said)

    def test_lines(self):
        from brain.lines import pick
        for key in ("trick_ask", "streak_ask", "streak_show", "streak_day", "level_up"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", level="2", title="Helper", days="3", trick="a wave"))


if __name__ == "__main__":
    unittest.main()
