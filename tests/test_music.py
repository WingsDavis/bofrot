"""v2: music control and dancing (no media session is touched here)."""
from __future__ import annotations

import random
import unittest

from features import music as Mu


class Dancing(unittest.TestCase):
    def test_waits_then_grooves_now_and_then(self):
        d = Mu.DanceTimer(random.Random(1))
        self.assertFalse(d.update(True, 0.0))
        self.assertFalse(d.update(True, 5.0))
        self.assertTrue(d.update(True, 6.5))                 # playing for 6 s: groove
        self.assertFalse(d.update(True, 10.0))               # not again straight away
        self.assertTrue(d.update(True, 6.5 + 36))
        self.assertFalse(d.update(False, 50.0))              # stopped: start over
        self.assertFalse(d.update(True, 51.0))

    def test_names(self):
        self.assertTrue(Mu.is_meeting("Zoom.exe"))
        self.assertTrue(Mu.is_meeting("MSTeams_8wekyb3d8bbwe!MSTeams"))
        self.assertFalse(Mu.is_meeting("Spotify.exe"))
        self.assertEqual(Mu.app_name("SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify"), "Spotify")
        self.assertEqual(Mu.app_name("Chrome"), "Chrome")


class Commands(unittest.TestCase):
    def setUp(self):
        from brain.commands import CommandHandler
        from data.memory import Memory
        self.h = CommandHandler(Memory(autosave=False), lambda: "chill", random.Random(1))
        self.h.ai_ready = lambda: True

    def test_music(self):
        for text, cmd in (("play some music", "play"), ("resume the music", "play"), ("pause the music", "pause"),
                          ("stop the song", "pause"), ("next song", "next"), ("skip this song", "next"),
                          ("previous track", "prev"), ("what's this song?", "what"), ("what's playing", "what")):
            self.assertEqual(self.h.handle(text).action, f"music:{cmd}", text)

    def test_pomodoro_words_untouched(self):
        for text in ("pause", "resume", "skip"):
            action = self.h.handle(text).action or ""
            self.assertFalse(action.startswith("music:"), text)

    def test_lines(self):
        from brain.lines import pick
        for key in ("music_play", "music_pause", "music_next", "music_prev", "music_what", "music_is",
                    "music_is_untitled", "music_nothing"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", title="Song", artist="Band", app="Spotify"))


if __name__ == "__main__":
    unittest.main()
