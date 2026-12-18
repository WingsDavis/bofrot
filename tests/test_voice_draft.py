"""Tests for the opt-in voice_draft_only setting."""
from __future__ import annotations

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from ui.chat_input import ChatInput

from data.settings import DEFAULTS
from voice.controller import VoiceController


class _FakeTimer:
    def stop(self) -> None:
        pass


class _FakeApp:
    def __init__(self, draft_only: bool) -> None:
        self.chat = ChatInput()
        self.chat.submitted.connect(self.handle_text)
        self.commands = SimpleNamespace(_reply=Mock(return_value=SimpleNamespace(text="No speech")))
        self.handled: list[str] = []
        self.ai_pending = False
        self._say_id = 1
        self._settings = {"voice_draft_only": draft_only, "conversation": True}
        self.settings = type("Settings", (), {"get": lambda _s, k: self._settings.get(k)})()

    def handle_text(self, text: str) -> None:
        self.handled.append(text)

    def say(self, *_a, **_kw) -> None:
        pass


def _make_controller(draft_only: bool) -> tuple[VoiceController, _FakeApp]:
    vc = VoiceController.__new__(VoiceController)
    app = _FakeApp(draft_only)
    vc.app = app
    vc._from_chat = True
    vc._capture_draft_only = False
    vc._discard_capture = False
    vc.stop = Mock()
    vc._woken = False
    vc._called = False
    vc._follow_up = False
    vc._reply_sid = None
    vc.in_conversation = True
    vc._more_timer = _FakeTimer()
    vc._back_timer = _FakeTimer()
    vc._wake_timer = Mock(isActive=lambda: False)
    vc.listener = SimpleNamespace(busy=False)
    vc.whisper = SimpleNamespace(busy=False, ready=lambda: True, listen_once=Mock(), cancel=Mock())
    return vc, app


class VoiceDraftOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def make(self, draft_only: bool):
        vc, app = _make_controller(draft_only)
        self.addCleanup(app.chat.close)
        return vc, app

    def test_defaults_off(self):
        self.assertIs(DEFAULTS["voice_draft_only"], False)

    def test_draft_only_inserts_text_without_auto_sending(self):
        vc, app = self.make(draft_only=True)
        vc._heard("remind me in 10 minutes")
        self.assertTrue(app.chat.isVisible())
        self.assertEqual(app.chat.line.text(), "remind me in 10 minutes")
        self.assertEqual(app.handled, [])
        self.assertEqual(app.chat.line.history, [])
        self.assertFalse(vc.in_conversation)

    def test_draft_only_does_not_auto_end_on_bye(self):
        vc, app = self.make(draft_only=True)
        vc._heard("bye")
        self.assertTrue(app.chat.isVisible())
        self.assertEqual(app.chat.line.text(), "bye")
        self.assertEqual(app.handled, [])

    def test_visible_draft_keeps_edits_across_partial_and_final_results(self):
        vc, app = self.make(draft_only=True)
        chat = app.chat
        chat.open_box()
        QTest.keyClicks(chat.line, "My note")
        vc._partial("rough guess")
        self.assertEqual(chat.line.text(), "My note")
        QTest.keyClicks(chat.line, " so far")
        chat.line.selectAll()
        vc._heard("move left")
        self.assertEqual(chat.line.text(), "My note so far move left")
        self.assertEqual(app.handled, [])
        self.assertEqual(chat.line.history, [])
        # Only an explicit press of Enter submits the reviewed text.
        QTest.keyClick(chat.line, Qt.Key.Key_Return)
        self.assertEqual(app.handled, ["My note so far move left"])

    def test_silence_and_later_final_preserve_a_prior_draft(self):
        vc, app = self.make(draft_only=True)
        vc._heard("first thought")
        vc._partial("discarded partial")
        vc._heard("")
        self.assertEqual(app.chat.line.text(), "first thought")
        app.chat.close_box()
        vc._from_chat = False  # a later hotkey recording, with Chat hidden
        vc._heard("second thought")
        self.assertTrue(app.chat.isVisible())
        self.assertEqual(app.chat.line.text(), "first thought second thought")
        self.assertEqual(app.handled, [])

    def test_turning_review_off_while_listening_cannot_send_recorded_command(self):
        vc, app = self.make(draft_only=True)
        app.chat.open_box()
        app.chat.line.setText("Keep this")
        vc._mic_clicked()
        vc.whisper.listen_once.assert_called_once()
        app._settings["voice_draft_only"] = False
        vc._partial("rough guess")
        self.assertEqual(app.chat.line.text(), "Keep this")
        vc._heard("open calculator")
        self.assertEqual(app.chat.line.text(), "Keep this open calculator")
        self.assertEqual(app.handled, [])
        # The next recording uses the newly selected normal mode.
        vc._mic_clicked()
        vc._heard("what time is it")
        self.assertEqual(app.handled, ["what time is it"])

    def test_late_results_after_cancel_do_not_touch_draft_or_reopen_chat(self):
        vc, app = self.make(draft_only=True)
        app.chat.open_box()
        app.chat.line.setText("Keep this")
        vc._mic_clicked()
        vc.whisper.busy = True
        vc._mic_clicked()  # Cancel during transcription
        vc.whisper.cancel.assert_called_once()
        app.chat.close_box()
        app._settings["voice_draft_only"] = False
        vc._partial("late guess")
        vc._heard("canceled words")
        self.assertEqual(app.chat.line.text(), "Keep this")
        self.assertFalse(app.chat.isVisible())
        self.assertEqual(app.handled, [])

    def test_default_still_auto_sends(self):
        vc, app = self.make(draft_only=False)
        app.chat.open_box()
        vc._partial("what time")
        self.assertEqual(app.chat.line.text(), "what time")
        vc._heard("what time is it")
        self.assertEqual(app.chat.line.text(), "")
        self.assertEqual(app.handled, ["what time is it"])
        self.assertEqual(app.chat.line.history, ["what time is it"])
        self.assertTrue(vc.in_conversation)


if __name__ == "__main__":
    unittest.main()
