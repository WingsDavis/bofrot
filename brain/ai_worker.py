"""Runs AI requests on background threads and reports back with Qt signals.

Only the newest question counts: an answer to an older one is dropped.
The key is read (decrypted) only when a request starts and is never logged.
"""
from __future__ import annotations

import threading
from typing import Callable

from PySide6.QtCore import QObject, Signal

from brain.ai import AIBrain, AIError


class AIWorker(QObject):
    answered = Signal(int, str, str)      # request id, text, mood ("" if none)
    failed = Signal(int, str)             # request id, error kind
    key_checked = Signal(bool, str)       # ok, model name or error kind

    def __init__(self, brain: AIBrain, get_key: Callable[[], str]) -> None:
        super().__init__()
        self.brain = brain
        self._get_key = get_key
        self._latest = 0

    @property
    def ready(self) -> bool:
        return bool(self._get_key())

    def ask(self, question: str, mode: str, name: str | None) -> int:
        self._latest += 1
        rid = self._latest
        key = self._get_key()

        def run() -> None:
            try:
                answer = self.brain.ask(question, key, mode, name)
            except AIError as e:
                if rid == self._latest:
                    self.failed.emit(rid, e.kind)
                return
            except Exception:                        # never let a thread die noisily
                if rid == self._latest:
                    self.failed.emit(rid, "server")
                return
            if rid == self._latest:
                self.answered.emit(rid, answer.text, answer.mood or "")

        threading.Thread(target=run, name="bofrot-ai", daemon=True).start()
        return rid

    def cancel(self) -> None:
        self._latest += 1                            # any answer in flight is now stale

    def check_key(self, key: str) -> None:
        def run() -> None:
            try:
                model = self.brain.check_key(key)
            except AIError as e:
                self.key_checked.emit(False, e.kind)
                return
            except Exception:
                self.key_checked.emit(False, "server")
                return
            self.key_checked.emit(True, model)

        threading.Thread(target=run, name="bofrot-ai-check", daemon=True).start()
