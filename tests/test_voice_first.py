"""Voice first: the wake word's text handling, the bubble's pace, and what counts as speech."""
from __future__ import annotations

import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class Name(unittest.TestCase):
    def test_one_breath(self):
        from voice.listener import after_name
        for said, want in (("Hey Bofrot, what time is it?", "what time is it?"), ("Bofrot tell me a joke", "tell me a joke"),
                           ("so anyway. Hey Bo Frot, stop", "stop"), ("Hey Buffrot.", ""), ("what time is it", "what time is it")):
            self.assertEqual(after_name(said), want, said)

    def test_learned_phrases_are_distinctive(self):
        from voice.wake import usable
        for heard in ("HEY", "HELLO", "BEFORE", "", "HEY YOU", "I WENT TO THE SHOP AND BOUGHT BREAD"):
            self.assertIsNone(usable(heard), heard)
        self.assertEqual(usable("HEY BAR FRAUGHT TO"), "HEY BAR FRAUGHT")

    def test_the_sound_of_his_name(self):
        from voice.wake import sounds_like
        for heard in ("HEY BO FROAT", "PAY BOW FROAT AND", "HEY BAR FRAUGHT TO", "BOFF ROT", "FABLE THROAT"):
            self.assertTrue(sounds_like(heard), heard)
        for heard in ("", "HEY BROTHER", "HEY BEFORE YOU GO", "HEY BUDDY", "I BOUGHT A LOT OF FRUIT", "HEY SIRI",
                      "HELLO EVERYBODY", "THE FRONT DOOR"):
            self.assertFalse(sounds_like(heard), heard)

    def test_learn_command(self):
        from tests.test_voice import make
        self.assertEqual(make().handle("learn my voice").action, "wake:learn")


class Hearing(unittest.TestCase):
    def test_thank_you_counts_when_clear(self):
        from voice.whisper import invented
        self.assertFalse(invented("Thank you.", clear=True))
        self.assertTrue(invented("Thank you.", clear=False))
        self.assertTrue(invented("Thanks for watching!", clear=True))

    def test_more_said_after_his_name(self):
        from voice.whisper import BLOCK, Detector
        rng = np.random.default_rng(1)
        quiet = lambda: rng.normal(0, 20, BLOCK).astype(np.int16)
        loud = lambda: rng.normal(0, 3000, BLOCK).astype(np.int16)
        for carries_on in (True, False):
            d = Detector(True)
            for i in range(60):
                d.feed(loud() if 20 < i < 45 else quiet())
            d.lead = 60
            for _ in range(15):
                d.feed(loud() if carries_on else quiet())
            self.assertEqual(d.more_said(), carries_on)


class Pace(unittest.TestCase):
    def test_words_keep_up_with_the_voice(self):
        from PySide6.QtWidgets import QApplication
        from ui.bubble import CHAR_MS, PAUSE_MS, SpeechBubble
        self.app = QApplication.instance() or QApplication([])
        b, text = SpeechBubble(), "Hello there, how was your day? Mine was good."
        natural = sum(CHAR_MS + PAUSE_MS.get(c, 0) for c in text) / 1000
        b.say(text, seconds=natural * 1.5)
        self.assertAlmostEqual(b._pace, 1.38, places=2)
        b.say(text)
        self.assertEqual(b._pace, 1.0)
        b.hide_now()


if __name__ == "__main__":
    unittest.main()
