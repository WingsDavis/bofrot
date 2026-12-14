"""Tests for the stage 6 commands (reminders, notes, to-dos, countdowns, web, maths)."""
from __future__ import annotations

import random
import unittest
from datetime import datetime, timedelta

from brain.commands import CommandHandler
from data.memory import Memory

NOW = datetime(2026, 12, 14, 15, 0)


def make(mode: str = "chill") -> CommandHandler:
    return CommandHandler(Memory(autosave=False), lambda: mode, random.Random(2), lambda: NOW)


class Reminders(unittest.TestCase):
    def test_set_in_minutes(self):
        h = make()
        r = h.handle("remind me in 20 minutes to drink water")
        self.assertTrue(r.reminders_changed)
        self.assertIn("drink water", r.text)
        self.assertIn("in 20 minutes", r.text.lower())
        item = h.features.reminders.items[0]
        self.assertEqual(item["text"], "drink water")
        self.assertEqual(h.features.reminders.due_of(item), NOW + timedelta(minutes=20))

    def test_time_after_text_and_pronouns(self):
        h = make()
        r = h.handle("Remind me to call my mum at 5pm")
        self.assertIn("call your mum", r.text)
        self.assertEqual(h.features.reminders.next_due(), datetime(2026, 12, 14, 17, 0))

    def test_about(self):
        h = make()
        r = h.handle("remind me about the meeting tomorrow at 9am")
        self.assertIn("about the meeting", r.text)

    def test_leftover_words(self):
        h = make()
        self.assertIn("remind you to cook", make().handle("set a reminder for 6pm to cook").text)
        h.handle("remind me in 2 hours and 30 minutes to leave")
        self.assertEqual(h.features.reminders.next_due(), NOW + timedelta(minutes=150))

    def test_no_time(self):
        r = make().handle("remind me to stretch")
        self.assertEqual(r.expression, "confused")
        self.assertFalse(r.reminders_changed)

    def test_due_and_cancel(self):
        h = make()
        h.handle("remind me in 5 minutes to stretch")
        h.handle("remind me in 1 hour to eat")
        self.assertEqual(len(h.handle("show reminders").card.items), 2)
        self.assertEqual(h.features.reminders.pop_due(NOW + timedelta(minutes=6))[0]["text"], "stretch")
        r = h.handle("cancel reminder 1")
        self.assertTrue(r.reminders_changed)
        self.assertEqual(len(h.features.reminders), 0)


class Notes(unittest.TestCase):
    def test_add_show_delete(self):
        h = make()
        h.handle("note: buy a charger")
        h.handle("take a note that the wifi password is on the fridge")
        card = h.handle("show notes").card
        self.assertEqual([t for t, _ in card.items], ["1. buy a charger", "2. the wifi password is on the fridge"])
        h.handle("delete note 1")
        self.assertEqual(h.features.notes.items[0]["text"], "the wifi password is on the fridge")

    def test_feelings_in_a_note_are_saved_not_answered(self):
        h = make()
        h.handle("note: I'm tired of meetings")
        self.assertEqual(len(h.features.notes), 1)


class Todos(unittest.TestCase):
    def test_flow(self):
        h = make()
        h.handle("add task finish report")
        h.handle("add buy milk to my list")
        self.assertEqual([x["text"] for x in h.features.todos.items], ["finish report", "buy milk"])
        r = h.handle("done 1")
        self.assertEqual(r.expression, "celebrating")
        self.assertTrue(h.features.todos.items[0]["done"])
        self.assertTrue(r.card.items[0][1])                       # crossed out on the card
        r = h.handle("i finished buy milk")
        from brain.lines import LINES
        self.assertIn(r.text, LINES["todo_all_done"]["chill"])
        self.assertFalse(h.features.todos.open_items())
        h.handle("clear done")
        self.assertEqual(len(h.features.todos), 0)

    def test_unrelated_finish_falls_through(self):
        r = make().handle("I finished my lunch")
        self.assertNotIn("task", r.text.lower())

    def test_missing(self):
        self.assertEqual(make().handle("done 3").expression, "confused")


class Countdowns(unittest.TestCase):
    def test_set_and_ask(self):
        h = make()
        r = h.handle("countdown to my exam on Jan 20")
        self.assertIn("37 days", r.text)
        self.assertIn("your exam", r.text)
        self.assertIn("37 days", h.handle("how many days until my exam").text)
        self.assertIn("37 days", h.handle("days until exam?").text)

    def test_sentences_start_with_capitals(self):
        h = make("sass")
        for _ in range(4):
            text = h.handle("countdown to my exam on Jan 20").text
            self.assertNotRegex(text, r"(^|[.!?]\s+)[a-z]")

    def test_holiday(self):
        self.assertIn("11 days", make().handle("how long until christmas").text)

    def test_statement(self):
        h = make()
        h.handle("my birthday is on 20 december")
        self.assertEqual(len(h.features.countdowns), 1)

    def test_unknown(self):
        self.assertEqual(make().handle("countdown to the party").expression, "thinking")


class Web(unittest.TestCase):
    def test_search(self):
        self.assertEqual(make().handle("search cute robots").url, "https://www.google.com/search?q=cute+robots")
        self.assertEqual(make().handle("google python tutorials").url,
                         "https://www.google.com/search?q=python+tutorials")
        self.assertIn("youtube.com/results", make().handle("search youtube for lofi music").url)

    def test_open(self):
        self.assertEqual(make().handle("open youtube").url, "https://www.youtube.com")
        self.assertEqual(make().handle("open github").url, "https://github.com")
        self.assertEqual(make().handle("go to example.com").url, "https://example.com")
        self.assertIn("google.com/search", make().handle("open my favourite site").url)

    def test_open_notes_is_not_a_website(self):
        r = make().handle("open my notes")
        self.assertIsNone(r.url)


class Maths(unittest.TestCase):
    def test_calc_in_chat(self):
        self.assertIn("540", make().handle("what's 45 * 12").text)
        self.assertIn("540", make().handle("hey bofrot, what is 45 times 12?").text)
        self.assertEqual(make().handle("what's 5/0").expression, "confused")

    def test_time_still_wins(self):
        self.assertIn("3:00 PM", make().handle("what time is it").text)


if __name__ == "__main__":
    unittest.main()
