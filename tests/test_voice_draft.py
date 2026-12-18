"""Tests for the opt-in voice_draft_only setting."""
from __future__ import annotations

import unittest

from data.settings import DEFAULTS
from voice.controller import VoiceController


class _FakeTimer:
    def stop(self) -> None:
        pass


class _FakeLine:
    def __init__(self) -> None:
        self.remembered: list[str] = []

    def remember(self, text: str) -> None:
        self.remembered.append(text)


class _FakeChat:
    def __init__(self) -> None:
        self.line = _FakeLine()
        self.opened = False
        self.shown: list[str] = []

    def isVisible(self) -> bool:
        return self.opened

    def open_box(self) -> None:
        self.opened = True

    def show_heard(self, text: str) -> None:
        self.shown.append(text)


class _FakeApp:
    def __init__(self, draft_only: bool) -> None:
        self.chat = _FakeChat()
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
    app = _make_app(draft_only)
    vc.app = app
    vc._woken = False
    vc._called = False
    vc._follow_up = False
    vc._reply_sid = None
    vc.in_conversation = True
    vc._more_timer = _FakeTimer()
    vc._back_timer = _FakeTimer()
    vc._wake_timer = type("T", (), {"isActive": lambda _s: False})()
    vc.whisper = vc.listener = type("E", (), {"busy": False})()
    return vc, app


def _make_app(draft_only: bool) -> _FakeApp:
    return _FakeApp(draft_only)


class VoiceDraftOnlyTests(unittest.TestCase):
    def test_defaults_off(self):
        self.assertIs(DEFAULTS["voice_draft_only"], False)

    def test_draft_only_inserts_text_without_auto_sending(self):
        vc, app = _make_controller(draft_only=True)
        vc._heard("remind me in 10 minutes")
        self.assertTrue(app.chat.opened)
        self.assertEqual(app.chat.shown[-1], "remind me in 10 minutes")
        self.assertEqual(app.handled, [])
        self.assertEqual(app.chat.line.remembered, [])
        self.assertFalse(vc.in_conversation)

    def test_draft_only_does_not_auto_end_on_bye(self):
        vc, app = _make_controller(draft_only=True)
        vc._heard("bye")
        self.assertTrue(app.chat.opened)
        self.assertEqual(app.chat.shown[-1], "bye")
        self.assertEqual(app.handled, [])

    def test_default_still_auto_sends(self):
        vc, app = _make_controller(draft_only=False)
        vc._heard("what time is it")
        self.assertEqual(app.handled, ["what time is it"])
        self.assertEqual(app.chat.line.remembered, ["what time is it"])
        self.assertTrue(vc.in_conversation)


if __name__ == "__main__":
    unittest.main()
