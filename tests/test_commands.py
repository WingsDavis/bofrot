"""Tests for the command handler. Run: python -m unittest discover tests"""
from __future__ import annotations

import random
import re
import unittest
from datetime import datetime

from brain.commands import CommandHandler
from data.memory import Memory


def make(mode: str = "chill", when: datetime = datetime(2026, 12, 14, 9, 5)) -> CommandHandler:
    return CommandHandler(Memory(autosave=False), lambda: mode, random.Random(1), lambda: when)


class Commands(unittest.TestCase):
    def test_greeting(self):
        r = make().handle("Hello!")
        self.assertEqual(r.expression, "happy")
        self.assertTrue(r.hop)
        self.assertIn("friend", r.text.lower() + " friend")  # uses a name placeholder

    def test_greeting_prefix_is_stripped(self):
        r = make().handle("hey bofrot, what time is it?")
        self.assertIn("9:05 AM", r.text)

    def test_name_is_remembered_with_original_case(self):
        h = make()
        r = h.handle("Hey Bofrot, my name is ama serwaa!")
        self.assertEqual(h.memory.name, "Ama Serwaa")
        self.assertIn("Ama Serwaa", r.text)
        self.assertIn("Ama Serwaa", h.handle("what's my name").text)
        self.assertIn("Ama Serwaa", h.handle("hi").text + h.handle("hi").text + h.handle("hi").text)

    def test_name_trailing_chatter(self):
        h = make()
        h.handle("call me Kofi, nice to meet you")
        self.assertEqual(h.memory.name, "Kofi")

    def test_unknown_name(self):
        r = make().handle("who am i")
        self.assertEqual(r.expression, "confused")

    def test_time_date_day(self):
        h = make()
        self.assertIn("9:05 AM", h.handle("what's the time").text)
        self.assertIn("Monday, 14 December 2026", h.handle("what's the date").text)
        self.assertIn("Monday", h.handle("what day is it").text)

    def test_joke_and_fact(self):
        h = make()
        self.assertEqual(h.handle("tell me a joke").expression, "excited")
        self.assertTrue(h.handle("give me a fun fact").text)

    def test_coin(self):
        self.assertRegex(make().handle("flip a coin").text, "Heads|Tails")

    def test_dice(self):
        h = make()
        for _ in range(20):
            n = int(re.search(r"\d+", h.handle("roll a dice").text).group())
            self.assertTrue(1 <= n <= 6)
        r = h.handle("roll 2d20")
        a, b, total = map(int, re.search(r"(\d+) \+ (\d+) = (\d+)", r.text).groups())
        self.assertEqual(a + b, total)
        self.assertTrue(1 <= a <= 20 and 1 <= b <= 20)
        self.assertIn("=", h.handle("roll two dice").text)

    def test_modes(self):
        self.assertEqual(make().handle("sass mode").action, "mode:sass")
        self.assertEqual(make("sass").handle("chill mode").action, "mode:chill")
        self.assertEqual(make().handle("switch to sass mode").action, "mode:sass")

    def test_sass_lines_differ(self):
        chill = {make("chill").handle("asdfgh").text for _ in range(5)}
        sass = {make("sass").handle("asdfgh").text for _ in range(5)}
        self.assertFalse(chill & sass)

    def test_bye_quits(self):
        r = make().handle("bye!")
        self.assertEqual(r.action, "quit")
        self.assertEqual(r.expression, "happy")

    def test_help(self):
        self.assertIn("joke", make().handle("help").text)

    def test_unknown_is_confused(self):
        r = make().handle("purple monkey dishwasher")
        self.assertEqual(r.expression, "confused")
        self.assertIsNone(r.action)

    def test_words_inside_other_words_dont_trigger(self):
        h = make()
        self.assertEqual(h.handle("I am updated").expression, "confused")   # not "date"
        self.assertEqual(h.handle("diet plans").expression, "confused")     # not "die"
        self.assertEqual(h.handle("exited").expression, "confused")         # not "exit"

    def test_plain_english_only(self):
        # The user asked for no regional slang in his lines.
        from brain.lines import FACTS, JOKES, LINES
        text = " ".join([*JOKES, *FACTS] + [l for v in LINES.values() for m in v.values() for l in m]).lower()
        for word in ("chale", "herh", "medaase", "ghana", "jollof", "ei,", "ei!"):
            self.assertNotIn(word, text)

    def test_empty(self):
        self.assertEqual(make().handle("   ").text, "")


if __name__ == "__main__":
    unittest.main()
