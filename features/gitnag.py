"""v2: git nag. If you've been changing files in a git repo but haven't committed for
two hours, he reminds you.

Repos are found in the usual places (Desktop, Documents, source/repos, projects...,
two levels deep). Every 10 minutes, on a background thread, each repo gets a
read-only `git status` and `git log -1`; only repos you've touched in the last half
hour count, so old projects never nag. Nothing is ever changed.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Signal

COMMIT_GAP_S = 2 * 3600          # no commit for this long...
ACTIVE_S = 30 * 60               # ...while you changed files this recently
NAG_GAP_S = 2 * 3600             # once per repo per this long
CHECK_S = 10 * 60
SEARCH_DIRS = ("Desktop", "Documents", "source/repos", "source", "repos", "projects", "Projects", "code",
               "dev", "src", "github", "GitHub", "Documents/GitHub", "OneDrive/Desktop", "OneDrive/Documents")
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0      # CREATE_NO_WINDOW: no console flashes


@dataclass
class RepoState:
    path: str
    name: str
    changed: int                  # files with uncommitted changes
    last_commit: float | None     # epoch seconds, None if no commits yet
    last_edit: float              # newest change among the changed files


def find_repos(home: Path | None = None, extra: list[str] | None = None) -> list[str]:
    home = home or Path.home()
    roots = [home / d for d in SEARCH_DIRS] + [Path(p) for p in (extra or [])]
    found: list[str] = []
    seen: set[str] = set()

    def add(p: Path) -> None:
        key = str(p.resolve()).lower()
        if key not in seen:
            seen.add(key)
            found.append(str(p))

    for root in roots:
        if not root.is_dir():
            continue
        if (root / ".git").exists():
            add(root)
        try:
            level1 = [p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")]
        except OSError:
            continue
        for p in level1[:200]:
            if (p / ".git").exists():
                add(p)
                continue
            try:
                for q in list(p.iterdir())[:100]:
                    if q.is_dir() and (q / ".git").exists():
                        add(q)
            except OSError:
                pass
    return found


def _git(repo: str, *args: str) -> str:
    out = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=15,
                         creationflags=_NO_WINDOW, encoding="utf-8", errors="replace")
    return out.stdout if out.returncode == 0 else ""


def parse_porcelain(text: str) -> list[str]:
    """Paths from `git status --porcelain` (renames give the new path)."""
    paths = []
    for line in text.splitlines():
        if len(line) < 4:
            continue
        p = line[3:]
        if " -> " in p:
            p = p.split(" -> ", 1)[1]
        paths.append(p.strip('"'))
    return paths


def repo_state(repo: str) -> RepoState | None:
    status = _git(repo, "status", "--porcelain", "--untracked-files=normal")
    paths = parse_porcelain(status)
    if not paths:
        return None
    log = _git(repo, "log", "-1", "--format=%ct").strip()
    last_commit = float(log) if log.isdigit() else None
    newest = 0.0
    for p in paths[:80]:
        try:
            newest = max(newest, os.path.getmtime(os.path.join(repo, p)))
        except OSError:
            pass
    return RepoState(repo, Path(repo).name, len(paths), last_commit, newest)


def should_nag(s: RepoState, now: float, last_nag: float | None) -> bool:
    if now - s.last_edit > ACTIVE_S:
        return False                                  # not something you're working on right now
    if s.last_commit is not None and now - s.last_commit < COMMIT_GAP_S:
        return False
    if last_nag is not None and now - last_nag < NAG_GAP_S:
        return False
    return True


class GitNag(QObject):
    nag = Signal(str, int, float)          # repo name, changed files, hours since the last commit (-1: never)

    def __init__(self) -> None:
        super().__init__()
        self._repos: list[str] | None = None
        self._repos_at = 0.0
        self._last_nag: dict[str, float] = {}
        self._busy = False

    def check(self) -> None:
        if self._busy:
            return
        self._busy = True
        threading.Thread(target=self._run, name="bofrot-gitnag", daemon=True).start()

    def _run(self) -> None:
        try:
            now = time.time()
            if self._repos is None or now - self._repos_at > 6 * 3600:
                self._repos, self._repos_at = find_repos(), now
            for repo in self._repos:
                try:
                    s = repo_state(repo)
                except (OSError, subprocess.SubprocessError):
                    continue
                if s and should_nag(s, now, self._last_nag.get(repo)):
                    self._last_nag[repo] = now
                    hours = (now - s.last_commit) / 3600 if s.last_commit else -1.0
                    self.nag.emit(s.name, s.changed, hours)
                    break                                   # one nag at a time
        finally:
            self._busy = False
