"""Tests for calm-mode timer coalescing and the reduce_motion option."""
from __future__ import annotations

import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication

from character.animator import ACTIVE_MS, CALM_MS, Animator
from data.settings import DEFAULTS
from ui.bubble import SpeechBubble


class IdleMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QApplication.instance() or QApplication([])

    def test_reduce_motion_defaults_off(self):
        self.assertIs(DEFAULTS["reduce_motion"], False)

    def test_animator_uses_coarse_timer_only_when_calm(self):
        anim = Animator(lambda: QPoint(100, 100), lambda: 1.0)
        anim._level = "calm"
        anim._sync_timer(CALM_MS)
        self.assertEqual(anim._timer.timerType(), Qt.TimerType.CoarseTimer)
        self.assertEqual(anim._timer.interval(), CALM_MS)

        anim._wake()
        self.assertEqual(anim._timer.timerType(), Qt.TimerType.PreciseTimer)
        self.assertEqual(anim._timer.interval(), ACTIVE_MS)

        anim._level = "light"
        anim._sync_timer(33)
        self.assertEqual(anim._timer.timerType(), Qt.TimerType.PreciseTimer)
        self.assertEqual(anim._timer.interval(), 33)

    def test_bubble_reduce_motion_skips_typing_and_fade(self):
        bubble = SpeechBubble()
        bubble.reduce_motion = True
        bubble.say("Hello there.")
        self.assertFalse(bubble.typing)
        self.assertFalse(bubble._typer.isActive())
        self.assertEqual(bubble._shown, len("Hello there."))
        self.assertTrue(bubble.isVisible())

        bubble.dismiss()
        self.assertFalse(bubble.closing)
        self.assertFalse(bubble.isVisible())

    def test_bubble_default_still_types_and_fades(self):
        bubble = SpeechBubble()
        self.assertFalse(bubble.reduce_motion)
        bubble.say("Hello there.")
        self.assertTrue(bubble.typing)
        self.assertTrue(bubble._typer.isActive())
        bubble.dismiss()
        self.assertTrue(bubble.closing)
        bubble.hide_now()


if __name__ == "__main__":
    unittest.main()
