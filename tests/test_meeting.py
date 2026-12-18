"""v2: meeting mode."""
from __future__ import annotations

import unittest

from features import meeting as M


class Watch(unittest.TestCase):
    def test_start_and_end_with_patience(self):
        w = M.MeetingWatch()
        zoom = ["C:#Users#me#AppData#Roaming#Zoom#bin#Zoom.exe"]
        self.assertIsNone(w.update(zoom, 0))
        self.assertIsNone(w.update(zoom, 5))
        self.assertEqual(w.update(zoom, 9), "start")              # in use 8 s+: a call
        self.assertTrue(w.active)
        self.assertEqual(w.app, "Zoom")
        self.assertIsNone(w.update([], 100))                      # a blip off isn't the end
        self.assertIsNone(w.update(zoom, 110))
        self.assertIsNone(w.update([], 200))
        self.assertEqual(w.update([], 221), "end")
        self.assertFalse(w.active)

    def test_short_mic_use_is_not_a_call(self):
        w = M.MeetingWatch()
        self.assertIsNone(w.update(["x.exe"], 0))
        self.assertIsNone(w.update([], 3))
        self.assertIsNone(w.update(["x.exe"], 6))
        self.assertFalse(w.active)

    def test_names(self):
        self.assertTrue(M.is_ourselves(r"C:#Python313#python.exe"))
        self.assertTrue(M.is_ourselves(r"C:#Apps#Bofrot#Bofrot.exe"))
        self.assertFalse(M.is_ourselves(r"C:#Program Files#Google#Chrome#Application#chrome.exe"))
        self.assertEqual(M.friendly(r"C:#Program Files#Google#Chrome#Application#chrome.exe"), "your browser")
        self.assertEqual(M.friendly("MSTeams_8wekyb3d8bbwe"), "Teams")
        self.assertEqual(M.friendly(r"C:#Apps#Jitsi.exe"), "Jitsi")
        self.assertEqual(M.friendly("us.zoom.xos"), "Zoom")
        self.assertEqual(M.friendly("com.apple.FaceTime"), "FaceTime")
        self.assertEqual(M.friendly("com.example.CallApp"), "CallApp")

    def test_reads_registry(self):
        users = M.mic_users()                                    # read-only
        self.assertIsInstance(users, list)
        self.assertFalse(any(M.is_ourselves(u) for u in users))

    def test_lines(self):
        from brain.lines import pick
        for key in ("meeting_start", "meeting_over"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", app="Zoom", minutes="25"))



class OwnEars(unittest.TestCase):
    def test_his_own_wake_word_is_not_a_call(self):
        from features.meeting import is_ourselves
        for app in (r"C:#Windows#System32#Speech_OneCore#Common#SpeechRuntime.exe", "C:#x#pythonw.exe"):
            self.assertTrue(is_ourselves(app), app)
        self.assertFalse(is_ourselves("C:#Program Files#Zoom#bin#Zoom.exe"))


if __name__ == "__main__":
    unittest.main()
