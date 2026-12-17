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
    answered = Signal(int, object)        # request id, Answer
    failed = Signal(int, str)             # request id, error kind
    key_checked = Signal(bool, str)       # ok, model name or error kind
    task_done = Signal(int, str)          # v2: request id, result
    thought = Signal(int, object)         # request id, Answer or None
    task_failed = Signal(int, str)        # v2: request id, error kind

    def __init__(self, brain: AIBrain, get_key: Callable[[], str]) -> None:
        super().__init__()
        self.brain = brain
        self._get_key = get_key
        self._latest = 0
        self._latest_task = 0
        self._latest_thought = 0

    @property
    def ready(self) -> bool:
        return bool(self._get_key())

    def ask(self, question: str, mode: str, name: str | None,
            steps: list[tuple[str, str]] | None = None) -> int:
        self._latest += 1
        rid = self._latest
        key = self._get_key()

        def run() -> None:
            try:
                answer = self.brain.ask(question, key, mode, name, steps=steps)
            except AIError as e:
                if rid == self._latest:
                    self.failed.emit(rid, e.kind)
                return
            except Exception:                        # never let a thread die noisily
                if rid == self._latest:
                    self.failed.emit(rid, "server")
                return
            if rid == self._latest:
                self.answered.emit(rid, answer)

        threading.Thread(target=run, name="bofrot-ai", daemon=True).start()
        return rid

    def think(self, prompt: str, mode: str, name: str | None) -> int:
        """A thought of his own, in the background. Emits `thought` with an Answer, or None if it failed."""
        self._latest_thought += 1
        rid = self._latest_thought
        key = self._get_key()

        def run() -> None:
            try:
                answer = self.brain.ask(prompt, key, mode, name)
            except Exception:                        # nobody is waiting for it: no harm done
                answer = None
            self.thought.emit(rid, answer)

        threading.Thread(target=run, name="bofrot-thought", daemon=True).start()
        return rid

    def task(self, instruction: str, text: str, temperature: float = 0.9, tokens: int = 2500) -> int:
        """A text job on a background thread."""
        self._latest_task += 1
        rid = self._latest_task
        key = self._get_key()

        def run() -> None:
            try:
                out = self.brain.task(instruction, text, key, temperature, tokens)
            except AIError as e:
                self.task_failed.emit(rid, e.kind)
                return
            except Exception:
                self.task_failed.emit(rid, "server")
                return
            self.task_done.emit(rid, out)

        threading.Thread(target=run, daemon=True).start()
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
