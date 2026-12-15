"""v2: reacting to your PC."""
from __future__ import annotations

import unittest

from features import pcwatch as W


class Sleep(unittest.TestCase):
    def test_wall_clock_jump_means_it_slept(self):
        t = [1000.0]
        w = W.SleepWatch(clock=lambda: t[0])
        self.assertIsNone(w.update())
        t[0] += 5
        self.assertIsNone(w.update())
        t[0] += 3600
        self.assertEqual(w.update(), "woke")
        t[0] += 5
        self.assertIsNone(w.update())


class Lines(unittest.TestCase):
    KEYS = ["woke_morning", "woke_up"]

    def test_lines(self):
        from brain.lines import pick
        for key in self.KEYS:
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", drive="E:", label="USB", percent="80"), key)


if __name__ == "__main__":
    unittest.main()
