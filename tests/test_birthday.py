"""v2: your birthday."""
from __future__ import annotations

import random
import unittest
from datetime import date

from features import birthday as B


class Parsing(unittest.TestCase):
    def test_formats(self):
        for text, want in (("3 March", (3, 3)), ("March 3rd", (3, 3)), ("the 21st of september", (9, 21)),
                           ("sept 21", (9, 21)), ("25/12", (12, 25)), ("25.12.2001", (12, 25)),
                           ("29 feb", (2, 29)), ("dec 1", (12, 1))):
            self.assertEqual(B.parse(text), want, text)
        for bad in ("soon", "31 february", "45/13"):
            self.assertIsNone(B.parse(bad), bad)

    def test_today_and_countdown(self):
        v = B.store(3, 3)
        self.assertTrue(B.is_today(v, date(2027, 3, 3)))
        self.assertFalse(B.is_today(v, date(2027, 3, 4)))
        self.assertEqual(B.days_until(v, date(2027, 3, 1)), 2)
        self.assertEqual(B.days_until(v, date(2027, 3, 4)), 365)   # 2028 is a leap year
        self.assertEqual(B.pretty(v), "3 March")
        leap = B.store(2, 29)
        self.assertTrue(B.is_today(leap, date(2027, 2, 28)))   # no 29th: the 28th instead
        self.assertTrue(B.is_today(leap, date(2028, 2, 29)))
        self.assertFalse(B.is_today(None, date(2027, 1, 1)))


class Commands(unittest.TestCase):
    def setUp(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        self.mem = Memory(autosave=False)
        self.h = CommandHandler(self.mem, lambda: "chill", random.Random(1))
        self.h.ai_ready = lambda: True

    def test_set_and_ask(self):
        self.assertIn("don't know", self.h.handle("when is my birthday?").text)
        r = self.h.handle("my birthday is 3 March")
        self.assertEqual(self.mem.get("birthday"), "03-03")
        self.assertIsNone(r.ai_query)
        self.assertIn("3 March", self.h.handle("when's my birthday").text)

    def test_its_my_birthday(self):
        r = self.h.handle("it's my birthday!")
        self.assertEqual(r.action, "party:now")
        self.assertTrue(B.is_today(self.mem.get("birthday"), date.today()))

    def test_bad_date(self):
        self.assertIn("3 March", self.h.handle("my birthday is soon").text)

    def test_lines(self):
        from brain.lines import pick
        for key in ("bday_set", "bday_today_set", "bday_confused", "bday_unknown", "bday_known", "bday_is_today",
                    "bday_party"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", date="3 March", days="5"), key)


if __name__ == "__main__":
    unittest.main()
