"""The free shared brain vs your own key."""
import os
import unittest
from unittest import mock

from brain import shared
from brain.ai import PROVIDERS, AIBrain


class FakeSettings(dict):
    def get(self, k, default=None):
        return super().get(k, default)

    def set(self, k, v):
        self[k] = v


SERVER = "https://example.supabase.co/functions/v1/bofrot"


class SharedTest(unittest.TestCase):
    def test_off_until_there_is_a_server(self):
        with mock.patch.object(shared, "SERVER", ""), mock.patch.dict(os.environ, {"BOFROT_SERVER": ""}):
            s = FakeSettings(ai_source="shared")
            self.assertFalse(shared.using_shared(s))
            self.assertEqual(shared.key(s), "")
            self.assertIsNone(shared.speech(s))

    def test_shared_uses_a_random_install_id_not_a_key(self):
        with mock.patch.object(shared, "SERVER", SERVER + "/"):
            s = FakeSettings(ai_source="shared")
            key = shared.key(s)
            self.assertRegex(key, r"^bofrot-[0-9a-f]{32}$")
            self.assertEqual(shared.key(s), key, "the same ID every time")
            self.assertEqual(shared.provider(s), "bofrot")
            self.assertEqual(shared.speech(s), (SERVER + "/v1/audio/transcriptions", key))

    def test_own_key(self):
        with mock.patch.object(shared, "SERVER", SERVER), mock.patch.object(shared, "own_key", return_value="mine"):
            s = FakeSettings(ai_source="own", ai_provider="groq")
            self.assertEqual((shared.provider(s), shared.key(s)), ("groq", "mine"))
            self.assertEqual(shared.speech(s), (shared.GROQ_SPEECH, "mine"))
            s["ai_provider"] = "gemini"                      # Gemini can't do speech: the shared brain helps
            self.assertEqual(shared.speech(s)[0], SERVER + "/v1/audio/transcriptions")

    def test_provider_switch_forgets_the_model(self):
        b = AIBrain("groq")
        b._model = "openai/gpt-oss-120b"
        b.provider = "gemini"
        self.assertIsNone(b._model)
        b.provider = "nonsense"
        self.assertEqual(b.provider, "groq")
        self.assertIn("gemini", PROVIDERS)

    def test_gemini_asks_with_max_tokens(self):
        b = AIBrain("gemini")
        sent = {}

        def answer(method, path, key, body=None):
            if path == "/models":
                return {"data": [{"id": "models/gemini-2.5-flash"}, {"id": "models/imagen-4"}]}
            sent.update(body)
            return {"choices": [{"message": {"content": "hi"}}]}
        with mock.patch.object(b, "_request", side_effect=answer):
            try:
                b.ask("hello", "AIza-test", "chill")
            except Exception:
                pass
        self.assertTrue(sent, "a request was made")
        self.assertEqual(sent["model"], "gemini-2.5-flash")
        self.assertIn("max_tokens", sent)
        self.assertNotIn("max_completion_tokens", sent)


class MigrationTest(unittest.TestCase):
    def test_existing_key_keeps_working(self):
        from data import settings as settings_mod
        for stored, source in (({"ai_key": "dpapi:xyz", "welcomed": True}, "own"), ({"welcomed": True}, "shared"),
                               ({}, "shared")):
            with mock.patch.object(settings_mod, "load_json", return_value=dict(stored)):
                self.assertEqual(settings_mod.Settings().get("ai_source"), source, stored)


if __name__ == "__main__":
    unittest.main()
