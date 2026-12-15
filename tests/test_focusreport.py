"""v2: weekly focus score."""
from __future__ import annotations

import random
import unittest
from datetime import date, datetime, timedelta

from features import focusreport as Fr
from features.pomodoro import Pomodoro

SUN = date(2027, 3, 7)


def hist(days: dict[int, tuple[int, float]]) -> dict:
    return {(SUN - timedelta(days=i)).isoformat(): [s, m] for i, (s, m) in days.items()}


class Score(unittest.TestCase):
    def test_week(self):
        h = hist({0: (2, 50), 1: (4, 100), 3: (1, 25), 9: (2, 50)})     # 9 days back: the week before
        w = Fr.week(h, SUN)
        self.assertEqual((w.sessions, w.days, w.minutes, w.prev_minutes), (7, 3, 175, 50))
        self.assertEqual(w.best_day, SUN - timedelta(days=1))
        self.assertEqual(w.score, round(175 / 600 * 70 + 3 / 5 * 30))
        self.assertEqual(w.grade, "D")
        c = Fr.card(w)
        self.assertIn("Focus time: 2 h 55 min", [t for t, _ in c.items])
        self.assertIn("vs the week before: +2 h 5 min", [t for t, _ in c.items])
        self.assertTrue(c.footer.startswith("Score:"))

    def test_full_marks(self):
        h = hist({i: (5, 125) for i in range(7)})
        self.assertEqual(Fr.week(h, SUN).score, 100)
        self.assertEqual(Fr.week(h, SUN).grade, "A")

    def test_worth_it(self):
        self.assertFalse(Fr.worth_reporting({}, SUN))
        self.assertTrue(Fr.worth_reporting(hist({10: (1, 25)}), SUN))

    def test_pomodoro_logs_history(self):
        p = Pomodoro(autosave=False)
        now = datetime(2027, 3, 7, 10, 0)
        p.start(now, minutes=25)
        p.tick(now + timedelta(minutes=26))
        self.assertEqual(p.history["2027-03-07"], [1, 25.0])


class Commands(unittest.TestCase):
    def test_command(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        from features.stores import Features
        f = Features()
        h = CommandHandler(Memory(autosave=False), lambda: "sass", random.Random(1),
                           clock=lambda: datetime(2027, 3, 7, 12), features=f)
        h.ai_ready = lambda: True
        self.assertIn("start pomodoro", h.handle("focus score").text)
        f.pomodoro.history = hist({0: (2, 50), 8: (1, 25)})
        r = h.handle("how did I do this week?")
        self.assertIn("50 min", r.text)
        self.assertEqual(r.card.title, "Your focus week")

    def test_lines(self):
        from brain.lines import pick
        keys = ["focus_week_none"] + [f"focus_week_{g}" for g in "abcdf"] + [f"focus_trend_{t}" for t in ("up", "down", "same")]
        for key in keys:
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", score="70", time="5 h", sessions="12", days="4", diff="1 h"))


if __name__ == "__main__":
    unittest.main()
