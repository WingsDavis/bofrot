"""Tests for calm-mode timer coalescing and the reduce_motion option."""
from __future__ import annotations

import unittest
from unittest.mock import Mock

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication

from app import BofrotApp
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

    def talk_app(self):
        # Exercise the controller and real Qt bubble, not microphone, tray,
        # hotkeys or persistent settings from a full desktop startup.
        app = BofrotApp.__new__(BofrotApp)
        app.bubble = SpeechBubble()
        app.bubble.reduce_motion = True
        app.bubble.typing_finished.connect(app._typed)
        self.addCleanup(app.bubble.hide_now)
        app._say_id, app._bubble_sid, app._held = 0, None, None
        app.voice, app.life, app.pet, app.features = Mock(), Mock(), Mock(), Mock()
        app.voice.speaking_sid = None
        app.voice.enabled = False
        app.features.pomodoro.focusing = True   # don't start random gestures
        app.animator = Animator(lambda: QPoint(100, 100), lambda: 1.0)
        app._follow, app._alerting = Mock(), False
        return app

    def flush(self):
        # The static line posts completion; then() is a separate queued action.
        self._app.processEvents()
        self._app.processEvents()

    def test_static_line_completes_after_talking_pose_and_runs_action_once(self):
        app, action = self.talk_app(), Mock()
        app.say("Goodbye", "happy", then=action, speak=False)
        self.assertEqual(app.animator.expression.name, "talking")
        app.voice.after_talking.assert_not_called()
        self.flush()
        self.assertEqual(app.animator.expression.name, "happy")
        app.bubble.dismiss()
        self.flush()
        action.assert_called_once_with()
        app.voice.after_talking.assert_called_once_with(1)

    def test_static_line_replacement_or_hide_cancels_old_completion(self):
        app, old, new = self.talk_app(), Mock(), Mock()
        app.say("First", then=old, speak=False)
        app.say("Second", then=new, speak=False)
        self.flush()
        old.assert_not_called()
        new.assert_called_once_with()
        app.voice.after_talking.assert_called_once_with(2)
        app.say("Hidden", then=old, speak=False)
        app.bubble.hide_now()
        self.flush()
        old.assert_not_called()
        app.voice.after_talking.assert_called_once_with(2)

    def test_before_new_lead_old_bubble_cannot_finish_incoming_line(self):
        app, stale, incoming = self.talk_app(), Mock(), Mock()
        app.say("First", then=stale, speak=False)
        app.say("Next", then=incoming, lead="happy", lead_ms=600, speak=False)
        self.flush()
        stale.assert_not_called()
        incoming.assert_not_called()
        app.voice.after_talking.assert_not_called()
        app._start_talking(2, "Next", False, False)
        self.flush()
        incoming.assert_called_once_with()
        app.voice.after_talking.assert_called_once_with(2)
        app._say_id += 1   # invalidate the real lead timer before teardown

    def test_spoken_static_line_waits_for_voice_in_either_completion_order(self):
        for audio_first in (True, False):
            with self.subTest(audio_first=audio_first):
                app, action = self.talk_app(), Mock()
                app.voice.speaking_sid = 1
                app.voice.speak.return_value = True
                app.say("Spoken", "happy", then=action)
                app.voice_started(1, 0.5)
                if not audio_first:
                    self.flush()
                self.assertEqual(app.animator.expression.name, "talking")
                app.voice.after_talking.assert_not_called()
                app.voice.speaking_sid = None
                app.speech_done(1)
                self.flush()
                self.assertEqual(app.animator.expression.name, "happy")
                action.assert_called_once_with()
                app.voice.after_talking.assert_called_once_with(1)

    def test_replacing_spoken_line_releases_its_pin_and_ignores_stale_voice(self):
        app = self.talk_app()
        for sid in (1, 2):
            app.voice.speaking_sid = sid
            app.voice.speak.return_value = True
            app.say("Spoken")
            app.voice_started(sid, 0.5)
        app.speech_done(1)
        self.assertTrue(app.bubble._pinned)        # the new voice still owns its pin
        app.say("Silent", speak=False)
        self.assertFalse(app.bubble._pinned)       # no stale pin on a silent replacement
        self.flush()
        app.voice.after_talking.assert_called_once_with(3)

    def test_superseded_delayed_action_is_not_run(self):
        app, stale = self.talk_app(), Mock()
        app.say("First", then=stale, speak=False)
        app.bubble.dismiss()                       # schedules its action, but has not run it
        app.say("Replacement", speak=False)
        self.flush()
        stale.assert_not_called()

    def test_dismiss_before_immediate_completion_finishes_once(self):
        app, action = self.talk_app(), Mock()
        app.say("Dismiss now", then=action, speak=False)
        app.bubble.dismiss()
        self.flush()
        action.assert_called_once_with()
        app.voice.after_talking.assert_called_once_with(1)

    def test_fullscreen_return_only_restarts_animation_if_motion_allowed(self):
        for reduced in (True, False):
            with self.subTest(reduced=reduced):
                app = BofrotApp.__new__(BofrotApp)
                app._stepped_aside = True
                app.pet, app.settings, app._follow = Mock(), {"reduce_motion": reduced}, Mock()
                app.animator = Animator(lambda: QPoint(100, 100), lambda: 1.0)
                self.addCleanup(app.animator.stop)
                app._step_back()
                self.assertFalse(app._stepped_aside)
                app.pet.show.assert_called_once_with()
                app._follow.assert_called_once_with()
                self.assertEqual(app.animator._timer.isActive(), not reduced)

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
