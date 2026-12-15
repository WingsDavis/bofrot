"""Tests for the voice commands and the text helpers (no audio needed)."""
from __future__ import annotations

import random
import unittest
from datetime import datetime

from brain.commands import CommandHandler
from data.memory import Memory
from voice.listener import WAKE_PHRASES, strip_wake
from voice.tts import friendly_name, speakable


def make() -> CommandHandler:
    h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1), lambda: datetime(2026, 12, 14, 15))
    h.voice_names = lambda: ["Hazel (Great Britain)", "Zira (United States)"]
    return h


class Commands(unittest.TestCase):
    def action(self, text):
        return make().handle(text).action

    def test_on_off(self):
        for t in ("mute", "be quiet", "voice off", "turn off your voice", "stop talking"):
            self.assertEqual(self.action(t), "voice:off", t)
        for t in ("unmute", "voice on", "turn on your voice", "speak up"):
            self.assertEqual(self.action(t), "voice:on", t)
        self.assertEqual(self.action("stop"), "voice:stop")

    def test_speed_and_voices(self):
        self.assertEqual(self.action("talk faster"), "voice:faster")
        self.assertEqual(self.action("slow down"), "voice:slower")
        self.assertEqual(self.action("change your voice"), "voice:next")
        self.assertEqual(self.action("use zira"), "voice:use:zira")
        self.assertEqual(self.action("switch to hazel voice"), "voice:use:hazel")
        self.assertEqual(self.action("what voices do you have"), "voice:list")

    def test_not_a_voice(self):
        self.assertIsNone(self.action("use youtube"))
        self.assertIsNone(self.action("voice"))

    def test_wake(self):
        self.assertEqual(self.action("listen for hey bofrot"), "wake:on")
        self.assertEqual(self.action("stop listening"), "wake:off")

    def test_robot_voice(self):
        self.assertEqual(self.action("robot voice on"), "robot:on")
        self.assertEqual(self.action("Talk like a robot"), "robot:on")
        self.assertEqual(self.action("use your normal voice"), "robot:off")
        self.assertEqual(self.action("robot voice off"), "robot:off")

    def test_lines_exist_in_both_modes(self):
        from brain.lines import LINES
        for key in ("voice_on", "voice_off", "voice_changed", "wake_yes", "heard_nothing", "voice_privacy",
                    "robot_on", "robot_off"):
            self.assertIn("chill", LINES[key])
            self.assertIn("sass", LINES[key])


class Conversation(unittest.TestCase):
    def test_end_phrases(self):
        from voice.controller import _END
        for t in ("bye", "okay bye", "thanks, that's all", "never mind", "no thanks", "that's it", "OK thank you bye"):
            self.assertTrue(_END.match(t), t)
        for t in ("quit", "exit", "what time is it", "nothing much, how are you",
                  "never mind the joke, tell me a fact"):
            self.assertFalse(_END.match(t), t)

    def test_convo_commands(self):
        self.assertEqual(make().handle("conversation mode off").action, "convo:off")
        self.assertEqual(make().handle("keep listening").action, "convo:on")

    def test_wake_and_conversation_on_by_default(self):
        from data.settings import DEFAULTS
        self.assertTrue(DEFAULTS["wake_word"])
        self.assertTrue(DEFAULTS["conversation"])


class Helpers(unittest.TestCase):
    def test_speakable(self):
        self.assertEqual(speakable("45 * 12 = 540"), "45 times 12 equals 540")
        self.assertEqual(speakable("That's 1,024!"), "That's 1024!")
        self.assertEqual(speakable('Say "help".'), "Say help.")
        self.assertEqual(speakable("10 / 4 = 2.5"), "10 divided by 4 equals 2.5")

    def test_strip_wake(self):
        self.assertEqual(strip_wake("Hey Bofrot what time is it"), "what time is it")
        self.assertEqual(strip_wake("hey bow frot, open youtube"), "open youtube")
        self.assertEqual(strip_wake("hey bofrat tell me a joke"), "tell me a joke")
        self.assertEqual(strip_wake("what time is it"), "what time is it")
        self.assertEqual(strip_wake("hey bofrot"), "")

    def test_wake_phrases_include_mishearings(self):
        for p in ("hey bofrot", "hey bow frot", "hey bofrat", "hey bofro"):
            self.assertIn(p, WAKE_PHRASES)

    def test_friendly_name(self):
        self.assertEqual(friendly_name("Microsoft Hazel Desktop - English (Great Britain)"), "Hazel (Great Britain)")
        self.assertEqual(friendly_name("Microsoft Zira Desktop - English (United States)"), "Zira (United States)")


if __name__ == "__main__":
    unittest.main()
