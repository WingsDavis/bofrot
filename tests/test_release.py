"""What a brand new owner gets, and that the download has what it needs."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data.settings import Settings

ROOT = Path(__file__).resolve().parent.parent


class NewOwner(unittest.TestCase):
    def test_mic_stays_off_until_you_say_so(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"APPDATA": tmp}):
            s = Settings()
            self.assertFalse(s.get("wake_word"))
            self.assertFalse(s.get("welcomed"))
            s.save()                                     # closed before answering: still off, still asks
            again = Settings()
            self.assertFalse(again.get("wake_word") or again.get("welcomed"))

    def test_nothing_changes_for_someone_who_has_him(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"APPDATA": tmp}):
            (Path(tmp) / "Bofrot").mkdir()
            (Path(tmp) / "Bofrot" / "settings.json").write_text('{"mode": "sass"}', encoding="utf-8")
            s = Settings()
            self.assertTrue(s.get("wake_word") and s.get("welcomed"))


class Download(unittest.TestCase):
    def test_pictures_in_the_welcome_window_exist(self):
        import re
        for name in re.findall(r'SPRITE_DIR / "(\S+?)"', (ROOT / "ui/welcome.py").read_text(encoding="utf-8")):
            self.assertTrue((ROOT / "assets/sprites" / name).exists(), name)


if __name__ == "__main__":
    unittest.main()
