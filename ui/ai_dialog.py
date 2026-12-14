"""The "AI brain" window: pick the provider and paste your API key.

The key field is a password field; the key is checked with the provider,
then encrypted (Windows DPAPI) into settings.json. It is never shown in full
again, printed or logged. This folds into the settings window in stage 12.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout)

from brain.ai import PROVIDERS
from brain.secrets import mask, protect, unprotect

if TYPE_CHECKING:
    from app import BofrotApp

ERRORS = {
    "auth": "That key was rejected. Check you copied all of it.",
    "offline": "Couldn't reach the provider. Are you online?",
    "rate": "The provider says too many requests. Try again in a minute.",
    "no_model": "That key has no chat models available.",
    "server": "The provider had a problem. Try again in a moment.",
    "no_key": "Paste a key first.",
}


class AIDialog(QDialog):
    def __init__(self, app: "BofrotApp") -> None:
        super().__init__(None)
        self.app = app
        self.setWindowTitle("Bofrot's AI brain")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setMinimumWidth(420)
        s = app.settings

        title = QLabel("Give Bofrot an AI brain")
        f = QFont("Segoe UI", 12)
        f.setWeight(QFont.Weight.Bold)
        title.setFont(f)
        intro = QLabel("With a key, anything he doesn't have a command for goes to an AI model, "
                       "so you can chat about anything. The key is stored encrypted on this PC "
                       "and only ever sent to the provider.")
        intro.setWordWrap(True)

        self.provider = QComboBox()
        for pid, info in PROVIDERS.items():
            self.provider.addItem(info["name"], pid)
        i = self.provider.findData(s.get("ai_provider"))
        self.provider.setCurrentIndex(max(0, i))

        current = unprotect(s.get("ai_key") or "")
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText(f"Paste your key ({self._info()['key_hint']})"
                                    if not current else f"Saved: {mask(current)}  (paste a new one to change it)")
        get_key = QPushButton("Get a free key...")
        get_key.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self._info()["key_url"])))

        self.status = QLabel(f"Connected ({mask(current)})." if current else "No key yet.")
        self.status.setWordWrap(True)

        self.save_btn = QPushButton("Test and save")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self._test)
        remove = QPushButton("Remove key")
        remove.setEnabled(bool(current))
        remove.clicked.connect(self._remove)
        close = QPushButton("Close")
        close.clicked.connect(self.close)

        row = QHBoxLayout()
        row.addWidget(QLabel("Provider:"))
        row.addWidget(self.provider, 1)
        keyrow = QHBoxLayout()
        keyrow.addWidget(self.key, 1)
        keyrow.addWidget(get_key)
        buttons = QHBoxLayout()
        buttons.addWidget(remove)
        buttons.addStretch(1)
        buttons.addWidget(close)
        buttons.addWidget(self.save_btn)

        lay = QVBoxLayout(self)
        lay.addWidget(title)
        lay.addWidget(intro)
        lay.addSpacing(6)
        lay.addLayout(row)
        lay.addLayout(keyrow)
        lay.addWidget(self.status)
        lay.addSpacing(6)
        lay.addLayout(buttons)

        self._pending = ""
        app.ai.key_checked.connect(self._checked)

    def _info(self) -> dict:
        return PROVIDERS[self.provider.currentData()]

    def _test(self) -> None:
        key = self.key.text().strip()
        if not key:
            self.status.setText(ERRORS["no_key"])
            return
        self._pending = key
        self.save_btn.setEnabled(False)
        self.status.setText("Checking the key...")
        self.app.ai.brain.provider = self.provider.currentData()
        self.app.ai.check_key(key)

    def _checked(self, ok: bool, detail: str) -> None:
        if not self._pending:
            return
        key, self._pending = self._pending, ""
        self.save_btn.setEnabled(True)
        if not ok:
            self.status.setText(ERRORS.get(detail, ERRORS["server"]))
            return
        try:
            stored = protect(key)
        except OSError:
            self.status.setText("Couldn't store the key securely on this PC.")
            return
        self.app.settings.set("ai_provider", self.provider.currentData())
        self.app.settings.set("ai_key", stored)
        self.key.clear()
        self.key.setPlaceholderText(f"Saved: {mask(key)}")
        self.status.setText(f"Connected! Using {detail}.")
        self.app.ai_connected()

    def _remove(self) -> None:
        self.app.settings.set("ai_key", "")
        self.key.setPlaceholderText(f"Paste your key ({self._info()['key_hint']})")
        self.status.setText("Key removed. He's back to his built-in commands.")

    def closeEvent(self, e) -> None:
        try:
            self.app.ai.key_checked.disconnect(self._checked)
        except (RuntimeError, TypeError):
            pass
        super().closeEvent(e)
