"""Tests for the AI brain, with a fake provider (no network, no key)."""
from __future__ import annotations

import io
import random
import unittest
import urllib.error
from datetime import datetime

from brain import ai as A
from brain.commands import CommandHandler
from brain.secrets import mask, protect, unprotect
from data.memory import Memory


class FakeBrain(A.AIBrain):
    def __init__(self, models, reply="[happy] Hello there!", fail=None):
        super().__init__("groq")
        self.models, self.reply, self.fail = models, reply, fail
        self.posts = []

    def _request(self, method, path, key, body=None):
        if path == "/models":
            return {"data": [{"id": m} for m in self.models]}
        self.posts.append(body)
        if self.fail:
            err = self.fail.pop(0) if isinstance(self.fail, list) else self.fail
            if err:
                raise err
        return {"choices": [{"message": {"content": self.reply}}]}


class Models(unittest.TestCase):
    def test_prefers_best_available(self):
        b = FakeBrain(["llama-3.1-8b-instant", "openai/gpt-oss-120b", "whisper-large-v3"])
        self.assertEqual(b.check_key("k"), "openai/gpt-oss-120b")

    def test_retired_models_skipped(self):
        b = FakeBrain(["whisper-large-v3-turbo", "some-new-model-2027"])
        self.assertEqual(b.check_key("k"), "some-new-model-2027")

    def test_no_chat_model(self):
        with self.assertRaises(A.AIError) as e:
            FakeBrain(["whisper-large-v3"]).check_key("k")
        self.assertEqual(e.exception.kind, "no_model")


class Asking(unittest.TestCase):
    def test_answer_and_mood(self):
        b = FakeBrain(["openai/gpt-oss-120b"], "[excited] Pizza is great! Want a fact about it?")
        a = b.ask("do you like pizza", "k", "chill", "Ama", datetime(2026, 12, 14, 15))
        self.assertEqual(a.mood, "excited")
        self.assertEqual(a.text, "Pizza is great! Want a fact about it?")
        self.assertEqual(b.posts[0]["reasoning_effort"], "low")
        system = b.posts[0]["messages"][0]["content"]
        self.assertIn("CHILL", system)
        self.assertIn("Ama", system)

    def test_no_key(self):
        with self.assertRaises(A.AIError) as e:
            FakeBrain(["x"]).ask("hi", "", "chill")
        self.assertEqual(e.exception.kind, "no_key")

    def test_retry_without_reasoning_on_400(self):
        b = FakeBrain(["openai/gpt-oss-120b"], fail=[A.AIError("server", "HTTP 400"), None])
        self.assertEqual(b.ask("hi", "k", "sass").text, "Hello there!")
        self.assertNotIn("reasoning_effort", b.posts[-1])

    def test_history_is_sent(self):
        b = FakeBrain(["openai/gpt-oss-120b"])
        b.remember("my name is Ama", "Nice to meet you, Ama!")
        msgs = b.messages("what's my name", "chill", None, datetime(2026, 12, 14))
        self.assertEqual([m["role"] for m in msgs], ["system", "user", "assistant", "user"])

    def test_http_errors(self):
        b = A.AIBrain("groq")
        def boom(code):
            def opener(*a, **k):
                raise urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b""))
            return opener
        orig = A.net.send
        try:
            for code, kind in ((401, "auth"), (429, "rate"), (500, "server")):
                A.net.send = boom(code)
                with self.assertRaises(A.AIError) as e:
                    b._get("/models", "k")
                self.assertEqual(e.exception.kind, kind)
            A.net.send = lambda *a, **k: (_ for _ in ()).throw(urllib.error.URLError("down"))
            with self.assertRaises(A.AIError) as e:
                b._get("/models", "k")
            self.assertEqual(e.exception.kind, "offline")
        finally:
            A.net.send = orig


class Parsing(unittest.TestCase):
    def test_strips_markdown_and_tags(self):
        a = A.parse_answer("[smug] **Obviously** I know. [happy] - Here's `why`.")
        self.assertEqual(a.mood, "smug")
        self.assertEqual(a.text, "Obviously I know. Here's why.")

    def test_unknown_tag_and_no_tag(self):
        self.assertIsNone(A.parse_answer("[jazzy] Hi").mood)
        self.assertEqual(A.parse_answer("Just text.").text, "Just text.")

    def test_long_reply_trimmed_at_sentence(self):
        long = "This is a sentence that goes on. " * 20
        text = A.parse_answer(long).text
        self.assertLessEqual(len(text), A.MAX_REPLY_CHARS)
        self.assertTrue(text.endswith("."))


class Routing(unittest.TestCase):
    def make(self, ready):
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1), lambda: datetime(2026, 12, 14))
        h.ai_ready = lambda: ready
        return h

    def test_unknown_goes_to_ai_when_ready(self):
        r = self.make(True).handle("why is the sky blue")
        self.assertEqual(r.ai_query, "why is the sky blue")
        self.assertEqual(r.expression, "thinking")

    def test_commands_still_win(self):
        self.assertIsNone(self.make(True).handle("what time is it").ai_query)

    def test_ask_prefix(self):
        self.assertEqual(self.make(True).handle("ask what's the tallest mountain").ai_query,
                         "what's the tallest mountain")
        self.assertEqual(self.make(True).handle("ask me a riddle").ai_query, "ask me a riddle")

    def test_chit_chat_goes_to_ai_with_a_key(self):
        h = self.make(True)
        for said in ("tell me something deep", "tell me a joke", "how are you", "I'm feeling sad",
                     "you're so cute", "motivate me", "are you a robot"):
            r = h.handle(said)
            self.assertIsNotNone(r.ai_query, said)
            self.assertIsNotNone(r.fallback, said)              # his own line, if the AI fails
            self.assertTrue(r.fallback.text, said)
        self.assertEqual(h.handle("you're so cute").mood, "compliment")   # mood still moves

    def test_chit_chat_is_canned_without_a_key(self):
        r = self.make(False).handle("tell me something deep")
        self.assertIsNone(r.ai_query)
        self.assertTrue(r.text)

    def test_yeah_is_an_answer(self):
        """Short reactions carry the conversation on, with his own line if the AI can't be reached."""
        h = self.make(True)
        for said in ("lol", "ok", "sorry", "yeah", "no"):
            r = h.handle(said)
            self.assertTrue(r.ai_query and r.fallback.text, said)
            self.assertIsNone(self.make(False).handle(said).ai_query, said)
        self.assertIsNone(h.handle("thanks").ai_query)

    def test_no_key_fallback(self):
        h = self.make(False)
        self.assertIsNone(h.handle("why is the sky blue").ai_query)
        self.assertIsNone(h.handle("ask why is the sky blue").ai_query)


class Secrets(unittest.TestCase):
    def test_roundtrip_and_mask(self):
        stored = protect("gsk_abcdefghijklmnop1234")
        self.assertNotIn("gsk_abcdefghijklmnop1234", stored)
        self.assertEqual(unprotect(stored), "gsk_abcdefghijklmnop1234")
        self.assertEqual(unprotect("garbage"), "")
        self.assertEqual(mask("gsk_abcdefghijklmnop1234"), "gsk_...1234")


if __name__ == "__main__":
    unittest.main()
