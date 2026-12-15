"""v2: time-of-day behaviour."""
from __future__ import annotations

import unittest
from datetime import datetime

from features.daytime import DayTime, night_of


def at(h, m=0, day=15):
    return datetime(2026, 12, day, h, m)


class Windows(unittest.TestCase):
    def test_each_kind_in_its_window(self):
        d = DayTime()
        self.assertEqual(d.due(at(7)), "morning")
        self.assertEqual(d.due(at(13)), "lunch")
        self.assertEqual(d.due(at(23, 30)), "late")
        self.assertEqual(d.due(at(2)), "very_late")
        self.assertIsNone(d.due(at(16)))
        self.assertIsNone(d.due(at(12, 10)))

    def test_once_a_day(self):
        saved = {}
        d = DayTime(save=saved.update)
        d.done("morning", at(7))
        self.assertIsNone(d.due(at(9)))
        self.assertEqual(DayTime(saved).due(at(8, 0, day=16)), "morning")   # next day
        self.assertIsNone(DayTime(saved).due(at(10)))                        # survives a restart

    def test_very_late_repeats_gently(self):
        d = DayTime()
        d.done("very_late", at(1, 10, day=16))
        self.assertIsNone(d.due(at(1, 40, day=16)))            # too soon
        self.assertEqual(d.due(at(2, 0, day=16)), "very_late")
        d.done("very_late", at(2, 0, day=16))
        d.done("very_late", at(3, 0, day=16))
        self.assertIsNone(d.due(at(4, 0, day=16)))             # three a night is plenty

    def test_late_counts_for_the_night_across_midnight(self):
        d = DayTime()
        d.done("late", at(23, 10))
        self.assertIsNone(d.due(at(0, 30, day=16)))
        self.assertEqual(night_of(at(2, 0, day=16)), at(23).date())

    def test_after_1am_late_is_skipped(self):
        d = DayTime()
        d.done("very_late", at(1, 30, day=16))
        self.assertNotEqual(d.due(at(0, 30, day=17)), None)    # next night, fine
        self.assertEqual(d.state["late"], at(1).date().isoformat())


class Lines(unittest.TestCase):
    def test_lines_in_both_modes(self):
        from brain.lines import pick
        for key in ("tod_morning", "tod_lunch", "tod_late", "tod_very_late"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", time="2:14"), key)


if __name__ == "__main__":
    unittest.main()
