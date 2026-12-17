"""v2: read-aloud, translator, clipboard helper, code buddy and the focus guard."""
from __future__ import annotations

import unittest

from PySide6.QtCore import QMimeData

from brain.ai import asked_for
from brain.commands import CommandHandler
from data.memory import Memory
from data.settings import DEFAULTS
from features import codebuddy, textgrab
from features.focusguard import FocusGuard, distraction
from features.textbuddy import chunks, worth_offering

TRACEBACK = r'''Traceback (most recent call last):
  File "C:\Users\ama\proj\main.py", line 12, in <module>
    run()
  File "C:\Users\ama\proj\work.py", line 7, in run
    print(totl)
  File "C:\Python\Lib\site-packages\thing\core.py", line 900, in deep
    raise
NameError: name 'totl' is not defined. Did you mean: 'total'?
'''


def action(text: str) -> str | None:
    return CommandHandler(Memory(autosave=False), lambda: "chill").handle(text).action


class Commands(unittest.TestCase):
    def test_text_commands(self):
        for said, wanted in {
            "read this": "text:read::", "Read this out loud please": "text:read::", "read it aloud": "text:read::",
            "can you read the highlighted text to me?": "text:read::", "read aloud": "text:read::",
            "read this: Hello There": "text:read::Hello There",
            "translate this to French": "text:translate:french:", "translate this": "text:translate::",
            "translate": "text:translate::", "please translate the selected text into Twi": "text:translate:twi:",
            "translate Good morning to Spanish": "text:translate:spanish:Good morning",
            "how do you say thank you in Japanese?": "text:translate:japanese:thank you",
            "translate to german: I am here": "text:translate:german:I am here",
            "always translate to French": "set:translate_to:French",
            "summarise this": "text:summarise::", "tldr": "text:summarise::", "sum up this article": "text:summarise::",
            "explain this error": "text:explain::", "explain this": "text:explain::",
            "what's wrong with my code?": "text:explain::", "what does this mean": "text:explain::",
            "save this for later": "text:save::", "show my clips": "text:clips::",
            "turn on clipboard helper": "set:clipboard_helper:on", "stop watching my clipboard": "set:clipboard_helper:off",
            "code buddy on": "set:code_buddy:on", "turn off the focus guard": "set:focus_guard:off",
            "allow YouTube during focus": "guard:allow:youtube", "youtube is fine while i'm working": "guard:allow:youtube",
            "whatsapp is distracting": "guard:block:whatsapp", "nag me about twitter": "guard:block:x",
        }.items():
            self.assertEqual(action(said), wanted, said)

    def test_leaves_other_things_alone(self):
        for said in ("read your diary", "translate my feelings to words", "everything is fine", "life is distracting",
                     "stop", "save the world", "open google translate", "note: read this book", "what is the error",
                     "add task explain this to Sam", "remind me in 5 minutes to read this", "it is fine"):
            self.assertFalse((action(said) or "").startswith(("text:", "guard:", "set:")), said)

    def test_the_ai_needs_you_to_ask(self):
        self.assertTrue(asked_for("translate this to French", "what's this in French? translate it"))
        self.assertFalse(asked_for("translate this to French", "good morning!"))
        self.assertFalse(asked_for("clipboard helper on", "I love pizza"))
        self.assertTrue(asked_for("clipboard helper on", "watch what I copy"))
        self.assertTrue(asked_for("translate hello to French", "hello in French?"))        # only your own words

    def test_watching_is_off_until_you_say(self):
        self.assertFalse(DEFAULTS["clipboard_helper"] or DEFAULTS["code_buddy"])


class Grabbing(unittest.TestCase):
    def test_secrets(self):
        # Made-up values, put together here so nothing in the repo looks like a key.
        for text in ("gsk_" + "a1B2" * 8, "my key is sk-" + "abcd" * 6, "Tr0ub4dor&3", "-----BEGIN PRIVATE " + "KEY-----"):
            self.assertTrue(textgrab.looks_secret(text), text)
        for text in ("hello", "https://example.com/A1?b=2", "me.You9@example.com", "Antidisestablishmentarianism",
                     "A normal sentence, number 42."):
            self.assertFalse(textgrab.looks_secret(text), text)

    def test_private_copies_and_files(self):
        m = QMimeData()
        m.setText("hunter2 is here")
        self.assertEqual(textgrab.text_of(m), "hunter2 is here")
        m.setData('application/x-qt-windows-mime;value="ExcludeClipboardContentFromMonitorProcessing"', b"1")
        self.assertTrue(textgrab.private(m))
        self.assertEqual(textgrab.text_of(m), "")
        files = QMimeData()
        from PySide6.QtCore import QUrl
        files.setUrls([QUrl.fromLocalFile("C:/x.txt")])
        self.assertEqual(textgrab.text_of(files), "")

    def test_snapshot_keeps_every_format(self):
        m = QMimeData()
        m.setText("plain")
        m.setHtml("<b>rich</b>")
        m.setData("application/x-special", b"\x00\x01")
        copy = textgrab.snapshot(m)
        self.assertEqual((copy.text(), copy.html(), copy.data("application/x-special").data()),
                         ("plain", "<b>rich</b>", b"\x00\x01"))


class Reading(unittest.TestCase):
    def test_chunks(self):
        text = "Title here\nOne sentence. Another one! " + "word " * 120 + "end."
        parts = chunks(text)
        self.assertTrue(all(0 < len(p) <= 210 for p in parts))
        self.assertTrue(parts[0].startswith("Title here. One sentence."))
        self.assertEqual(" ".join(parts).split(), text.replace("here\n", "here. ").split())
        self.assertEqual(chunks(" \n ... \n"), [])
        self.assertEqual("".join(chunks("x" * 500)), "x" * 500)

    def test_worth_offering(self):
        prose = "The meeting moved to Thursday because the room was taken and nobody told us. " * 4
        self.assertTrue(worth_offering(prose))
        self.assertFalse(worth_offering("short"))
        self.assertFalse(worth_offering("1\t2\t3\t4\n" * 60))
        self.assertFalse(worth_offering(prose + "gsk_" + "a1B2" * 8))


class CodeBuddy(unittest.TestCase):
    def test_finds_your_line_not_the_librarys(self):
        p = codebuddy.find(TRACEBACK)
        self.assertEqual((p.kind, p.file, p.line, p.where), ("NameError", "work.py", 7, "run"))
        self.assertIn("totl", codebuddy.explain(p))

    def test_syntax_errors_and_chains(self):
        p = codebuddy.find('  File "a.py", line 3\n    if x\n        ^\nSyntaxError: expected \':\'')
        self.assertEqual((p.kind, p.line), ("SyntaxError", 3))
        chained = TRACEBACK + "\nDuring handling of the above exception, another exception occurred:\n\n" + (
            'Traceback (most recent call last):\n  File "b.py", line 4, in go\nrequests.exceptions.ConnectionError: no')
        p = codebuddy.find(chained)
        self.assertEqual((p.kind, p.file, p.line), ("ConnectionError", "b.py", 4))
        self.assertIsNone(codebuddy.explain(p))

    def test_not_an_error(self):
        for text in ("A ValueError means the value is wrong.", "ValueError: nope", 'File "x.py", line 3', ""):
            self.assertIsNone(codebuddy.find(text), text)

    def test_your_name_stays_here(self):
        cleaned = codebuddy.clean(TRACEBACK + '\n"C:\\\\Users\\\\Ama K\\\\x" /home/ama/y.py')
        self.assertNotIn("ama", cleaned.lower())
        self.assertIn(r"C:\Users\me\proj\main.py", cleaned)


class Guard(unittest.TestCase):
    def test_what_counts(self):
        c = "chrome.exe"
        for exe, title, wanted in (
                (c, "Cats - YouTube - Google Chrome", "YouTube"), (c, "(3) YouTube - Google Chrome", "YouTube"),
                ("msedge.exe", "Cats - YouTube and 4 more pages - Personal - Microsoft Edge", "YouTube"),
                (c, "Home / X - Google Chrome", "X"), (c, "funny dogs : r/aww - Google Chrome", "Reddit"),
                (c, "Ama (@ama) • Instagram photos and videos - Google Chrome", "Instagram"),
                ("steam.exe", "Steam", "Steam"), ("eldenring.exe", "", "Elden Ring"),
                (c, "How the YouTube algorithm works - Wikipedia - Google Chrome", None),
                (c, "youtube-dl/README - GitHub - Google Chrome", None), ("code.exe", "youtube.py - bofrot", None),
                ("javaw.exe", "IntelliJ", None), (c, "Solve for x - Google Chrome", None)):
            self.assertEqual(distraction(exe, title), wanted, title)

    def test_your_own_lists(self):
        self.assertIsNone(distraction("chrome.exe", "Cats - YouTube - Google Chrome", allowed=["youtube"]))
        self.assertEqual(distraction("whatsapp.exe", "", extra=["whatsapp"]), "Whatsapp")
        self.assertEqual(distraction("chrome.exe", "WhatsApp - Google Chrome", extra=["whatsapp"]), "Whatsapp")
        self.assertIsNone(distraction("cs2.exe", "", allowed=["games"]))

    def test_patience_and_escalation(self):
        g = FocusGuard()
        self.assertIsNone(g.update(0, "YouTube"))
        self.assertIsNone(g.update(6, "YouTube"))                   # a glance is fine
        self.assertEqual((g.update(10, "YouTube"), g.level), ("nag", 1))
        self.assertIsNone(g.update(40, "YouTube"))
        self.assertEqual((g.update(55, "YouTube"), g.level), ("nag", 2))
        self.assertEqual(g.update(60, None), "back")
        self.assertIsNone(g.update(63, None))
        self.assertIsNone(g.update(70, "Reddit"))
        self.assertEqual((g.update(80, "Reddit"), g.level, g.drifts), ("nag", 3, 2))
        g.update(90, None)
        g.update(300, None)                                         # back at work for a while: forgiven
        self.assertEqual((g.level, g.drifts), (0, 2))

    def test_he_gives_up_eventually(self):
        g = FocusGuard()
        nags = sum(g.update(float(t), "Netflix") == "nag" for t in range(0, 7200, 3))
        self.assertEqual((nags, g.drifts), (5, 1))

    def test_a_quick_look_says_nothing(self):
        g = FocusGuard()
        g.update(0, "X")
        self.assertIsNone(g.update(5, None))


if __name__ == "__main__":
    unittest.main()
