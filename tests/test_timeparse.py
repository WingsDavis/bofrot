"""Tests for features.timeparse."""
from __future__ import annotations

import unittest
from datetime import date, datetime, timedelta

from features import timeparse as tp

NOW = datetime(2026, 12, 14, 15, 0)      # a Monday, 3 pm


def moment(text: str) -> datetime | None:
    found = tp.find_moment(text, NOW)
    return found[0] if found else None


class Durations(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(tp.parse_duration("20 minutes"), timedelta(minutes=20))
        self.assertEqual(tp.parse_duration("2 hours"), timedelta(hours=2))
        self.assertEqual(tp.parse_duration("1 hour 30 mins"), timedelta(minutes=90))
        self.assertEqual(tp.parse_duration("an hour"), timedelta(hours=1))
        self.assertEqual(tp.parse_duration("half an hour"), timedelta(minutes=30))
        self.assertEqual(tp.parse_duration("an hour and a half"), timedelta(minutes=90))
        self.assertEqual(tp.parse_duration("90 secs"), timedelta(seconds=90))
        self.assertEqual(tp.parse_duration("two days"), timedelta(days=2))
        self.assertEqual(tp.parse_duration("5m"), timedelta(minutes=5))
        self.assertEqual(tp.parse_duration("2 hours and 30 minutes"), timedelta(minutes=150))
        self.assertEqual(tp.parse_duration("a few days"), timedelta(days=3))


class Moments(unittest.TestCase):
    def test_relative(self):
        self.assertEqual(moment("in 20 minutes to drink water"), NOW + timedelta(minutes=20))
        self.assertEqual(moment("to stretch in an hour"), NOW + timedelta(hours=1))
        self.assertEqual(moment("10 mins from now"), NOW + timedelta(minutes=10))

    def test_clock_today_or_tomorrow(self):
        self.assertEqual(moment("at 5pm"), datetime(2026, 12, 14, 17, 0))
        self.assertEqual(moment("at 17:30"), datetime(2026, 12, 14, 17, 30))
        self.assertEqual(moment("at 9am"), datetime(2026, 12, 15, 9, 0))        # passed -> tomorrow
        self.assertEqual(moment("at 5"), datetime(2026, 12, 14, 17, 0))         # 5 in the afternoon
        self.assertEqual(moment("at noon"), datetime(2026, 12, 15, 12, 0))

    def test_dates(self):
        self.assertEqual(moment("tomorrow at 9am"), datetime(2026, 12, 15, 9, 0))
        self.assertEqual(moment("tomorrow"), datetime(2026, 12, 15, 9, 0))
        self.assertEqual(moment("tonight"), datetime(2026, 12, 14, 20, 0))
        self.assertEqual(moment("tonight at 8"), datetime(2026, 12, 14, 20, 0))
        self.assertEqual(moment("on friday at 10:15 am"), datetime(2026, 12, 18, 10, 15))
        self.assertEqual(moment("next monday"), datetime(2026, 12, 21, 9, 0))
        self.assertEqual(moment("on jan 20 at 3pm"), datetime(2027, 1, 20, 15, 0))

    def test_nothing(self):
        self.assertIsNone(moment("to drink water"))


class Dates(unittest.TestCase):
    T = date(2026, 12, 14)

    def d(self, text):
        f = tp.find_date(text, self.T)
        return f.value if f else None

    def test_month_names(self):
        self.assertEqual(self.d("my exam on Jan 20"), date(2027, 1, 20))
        self.assertEqual(self.d("20th of January"), date(2027, 1, 20))
        self.assertEqual(self.d("december 25"), date(2026, 12, 25))
        self.assertEqual(self.d("March 3rd, 2028"), date(2028, 3, 3))

    def test_numeric(self):
        self.assertEqual(self.d("2027-02-01"), date(2027, 2, 1))
        self.assertEqual(self.d("25/12"), date(2026, 12, 25))                # unambiguous either way

    def test_relative(self):
        self.assertEqual(self.d("in 3 weeks"), date(2027, 1, 4))
        self.assertEqual(self.d("this friday"), date(2026, 12, 18))


class Describe(unittest.TestCase):
    def test_when_text(self):
        self.assertEqual(tp.when_text(NOW + timedelta(minutes=20), NOW), "in 20 minutes")
        self.assertEqual(tp.when_text(datetime(2026, 12, 14, 17, 30), NOW), "at 5:30 PM")
        self.assertEqual(tp.when_text(datetime(2026, 12, 15, 9, 0), NOW), "tomorrow at 9:00 AM")


if __name__ == "__main__":
    unittest.main()
