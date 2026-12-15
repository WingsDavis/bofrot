"""v2: git nag (uses throwaway repos in a temp folder)."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from features import gitnag as G

HAVE_GIT = shutil.which("git") is not None


class Rules(unittest.TestCase):
    def test_should_nag(self):
        now = 100_000.0
        s = G.RepoState("r", "r", 3, last_commit=now - 3 * 3600, last_edit=now - 60)
        self.assertTrue(G.should_nag(s, now, None))
        self.assertFalse(G.should_nag(s, now, now - 600))                        # nagged recently
        s.last_edit = now - 2 * 3600
        self.assertFalse(G.should_nag(s, now, None))                             # not working on it now
        s.last_edit, s.last_commit = now - 60, now - 3600
        self.assertFalse(G.should_nag(s, now, None))                             # committed an hour ago
        s.last_commit = None
        self.assertTrue(G.should_nag(s, now, None))                              # never committed

    def test_porcelain(self):
        text = " M app.py\n?? new file.txt\nR  old.py -> new.py\n"
        self.assertEqual(G.parse_porcelain(text), ["app.py", "new file.txt", "new.py"])


@unittest.skipUnless(HAVE_GIT, "git not installed")
class RealRepo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "Desktop" / "myproj"
        self.repo.mkdir(parents=True)
        run = lambda *a: subprocess.run(["git", "-C", str(self.repo), *a], capture_output=True, check=True)
        run("init", "-q")
        run("config", "user.email", "test@example.com")
        run("config", "user.name", "Test")
        (self.repo / "a.txt").write_text("one")
        run("add", ".")
        run("commit", "-q", "-m", "first")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_finds_and_reads(self):
        self.assertEqual([Path(p).name for p in G.find_repos(home=self.tmp)], ["myproj"])
        self.assertIsNone(G.repo_state(str(self.repo)))                          # clean: nothing to nag
        (self.repo / "a.txt").write_text("two")
        (self.repo / "b.txt").write_text("new")
        s = G.repo_state(str(self.repo))
        self.assertEqual(s.changed, 2)
        self.assertAlmostEqual(s.last_commit, time.time(), delta=120)
        self.assertAlmostEqual(s.last_edit, time.time(), delta=120)
        self.assertFalse(G.should_nag(s, time.time(), None))                     # committed just now


class Lines(unittest.TestCase):
    def test_lines(self):
        from brain.lines import pick
        for key in ("git_nag", "git_nag_first"):
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", repo="bofrot", files="3 changed files", hours="2"))


if __name__ == "__main__":
    unittest.main()
