"""v2 mini games."""
from __future__ import annotations

import random
import unittest

from features.games.rps import MOVES, Rps, result


class RockPaperScissors(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(result("rock", "scissors"), "win")
        self.assertEqual(result("rock", "paper"), "lose")
        self.assertEqual(result("paper", "paper"), "draw")
        self.assertEqual(result("scissors", "paper"), "win")

    def test_score(self):
        g = Rps(random.Random(3))
        for _ in range(30):
            g.play(random.choice(MOVES))
        self.assertEqual(g.you + g.him + g.draws, 30)
        self.assertRegex(g.score, r"^You \d+ : \d+ Bofrot$")

    def test_catches_repeats(self):
        g = Rps(random.Random(5))
        for _ in range(3):
            g.play("rock")
        wins_for_him = sum(g.play("rock")[0] == "paper" for _ in range(50))
        self.assertGreater(wins_for_him, 35)              # he mostly counters a spammed move

    def test_bad_move(self):
        with self.assertRaises(ValueError):
            Rps().play("lizard")


class Commands(unittest.TestCase):
    def test_start(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        for text in ("let's play rock paper scissors", "rock, paper, scissors", "play rps"):
            self.assertEqual(h.handle(text).action, "game:rps", text)

    def test_lines(self):
        from brain.lines import pick
        for key in ("rps_start", "rps_win", "rps_lose", "rps_draw", "rps_caught", "rps_bye_won",
                    "rps_bye_lost", "rps_bye_tie"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", you="rock", him="paper", score="3 to 2"))



class Catch(unittest.TestCase):
    def test_gets_faster(self):
        from features.games.catch import stay_time
        self.assertGreater(stay_time(0), stay_time(5))
        self.assertGreaterEqual(stay_time(100), 0.55)

    def test_command_and_lines(self):
        from brain.commands import CommandHandler
        from brain.lines import pick
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        for text in ("let's play catch", "catch me", "play catch bofrot"):
            self.assertEqual(h.handle(text).action, "game:catch", text)
        for key in ("catch_start", "catch_done", "catch_record", "catch_none"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", score="7", best="9"))


class TypingRace(unittest.TestCase):
    def test_maths(self):
        from features.games.typing import correct_prefix, next_speed, wpm, MAX_WPM, MIN_WPM
        self.assertEqual(wpm(50, 12), 50)                   # 10 words in 12 s = 50 WPM
        self.assertEqual(correct_prefix("hello", "helps"), 3)
        self.assertEqual(correct_prefix("hello", ""), 0)
        self.assertEqual(next_speed(40, True), 45)
        self.assertEqual(next_speed(40, False), 37)
        self.assertEqual(next_speed(MAX_WPM, True), MAX_WPM)
        self.assertEqual(next_speed(MIN_WPM, False), MIN_WPM)

    def test_sentences(self):
        from features.games.typing import SENTENCES, pick_sentence
        rng = random.Random(2)
        s = pick_sentence(rng)
        self.assertNotEqual(pick_sentence(rng, s), s)
        for text in SENTENCES:
            self.assertTrue(text.isascii() and 30 <= len(text) <= 70, text)

    def test_command_and_lines(self):
        from brain.commands import CommandHandler
        from brain.lines import pick
        from data.memory import Memory
        h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        h.ai_ready = lambda: True
        for text in ("typing race", "let's have a typing race", "race me at typing"):
            self.assertEqual(h.handle(text).action, "game:typing", text)
        for key in ("typing_start", "typing_you_won", "typing_record", "typing_he_won"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", wpm="50", his="40"))


if __name__ == "__main__":
    unittest.main()
