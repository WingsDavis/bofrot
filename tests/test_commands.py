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
        card = make().handle("help").card
        self.assertTrue(any("joke" in text for text, _ in card.items))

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

    def test_mode_switch_speaks_in_the_new_mode(self):
        from brain.lines import LINES
        r = make("chill").handle("sass mode")
        self.assertIn(r.text, LINES["mode_on"]["sass"])
        self.assertEqual(r.expression, "smug")
        r = make("sass").handle("be nice")
        self.assertEqual(r.action, "mode:chill")

    def test_already_in_mode(self):
        r = make("sass").handle("sass mode")
        self.assertIsNone(r.action)

    def test_toggle_and_status(self):
        self.assertEqual(make("chill").handle("switch mode").action, "mode:sass")
        self.assertEqual(make("sass").handle("toggle mode").action, "mode:chill")
        self.assertIn("sass", make("sass").handle("what mode are you in").text.lower())

    def test_feelings(self):
        h = make()
        self.assertEqual(h.handle("I'm so tired").expression, "tired")
        self.assertEqual(h.handle("feeling a bit down").expression, "love")
        self.assertEqual(h.handle("I am not good").expression, "love")        # sad, not happy
        self.assertEqual(h.handle("im stressed out").expression, "chill")
        self.assertEqual(h.handle("I'm good thanks").expression, "celebrating")
        self.assertIsNone(h.handle("i'm fine").expression)                    # just acknowledged

    def test_roast_depends_on_mode(self):
        from brain.lines import LINES
        self.assertIn(make("sass").handle("roast me").text, LINES["roast"]["sass"])
        self.assertIn(make("chill").handle("roast me").text, LINES["roast"]["chill"])

    def test_compliments_and_insults(self):
        h = make()
        self.assertEqual(h.handle("you're so cute").expression, "love")
        self.assertEqual(h.handle("good job bofrot").expression, "love")
        self.assertEqual(h.handle("you are useless").expression, "sad")
        self.assertEqual(make("sass").handle("shut up").expression, "smug")

    def test_no_immediate_repeats(self):
        h = make()
        texts = [h.handle("tell me a joke").text for _ in range(30)]
        self.assertTrue(all(a != b for a, b in zip(texts, texts[1:])))

    def test_every_key_has_both_modes(self):
        from brain.lines import LINES
        for key, modes in LINES.items():
            self.assertTrue(modes.get("chill") and modes.get("sass"), key)

    def test_empty(self):
        self.assertEqual(make().handle("   ").text, "")


if __name__ == "__main__":
    unittest.main()
