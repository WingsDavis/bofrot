"""The "AI brain" window: Bofrot's free shared brain, or your own key.

Your own key goes in a password field, is checked with the provider, then stored encrypted
(Windows DPAPI, or the Mac keychain). It is never shown in full again, printed or logged.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QRadioButton, QVBoxLayout, QWidget)

from brain import shared
from brain.ai import OWN_PROVIDERS, PROVIDERS
from brain.secrets import mask, protect, unprotect

if TYPE_CHECKING:
    from app import BofrotApp

ERRORS = {
    "auth": "That key was rejected. Check you copied all of it.",
    "offline": "Couldn't reach it. Are you online?",
    "rate": "Too many requests just now. Try again in a minute.",
    "used_up": "The free brain has used up today's allowance. It resets tomorrow.",
    "no_model": "That key has no chat models available.",
    "server": "Something went wrong on the other end. Try again in a moment.",
    "no_key": "Paste a key first.",
}
SHARED_NOTE = ("Free, nothing to set up. Everyone who uses Bofrot shares it, so there's a daily limit. "
               "What you say to him goes through Bofrot's server to the AI company and isn't stored.")
OWN_NOTE = "For developers, or if you talk to him a lot: no shared limit. Free keys work."


def _small(text: str) -> QLabel:
    label = QLabel(f"<small>{text}</small>")
    label.setWordWrap(True)
    label.setContentsMargins(24, 0, 0, 0)
    return label


class AIDialog(QDialog):
    def __init__(self, app: "BofrotApp") -> None:
        super().__init__(None)
        self.app = app
        self.setWindowTitle("Bofrot's AI brain")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setMinimumWidth(460)
        s = app.settings

        title = QLabel("Give Bofrot an AI brain")
        f = QFont(title.font())
        f.setPointSize(13)
        f.setWeight(QFont.Weight.Bold)
        title.setFont(f)
        intro = QLabel("With a brain, he can chat about anything and understand what you say.")
        intro.setWordWrap(True)

        self.use_shared = QRadioButton("Bofrot's free brain")
        self.use_own = QRadioButton("My own key")
        group = QButtonGroup(self)
        group.addButton(self.use_shared)
        group.addButton(self.use_own)
        self.use_shared.setEnabled(shared.available())
        (self.use_shared if shared.using_shared(s) else self.use_own).setChecked(True)

        self.provider = QComboBox()
        for pid in OWN_PROVIDERS:
            self.provider.addItem(PROVIDERS[pid]["name"], pid)
        self.provider.setCurrentIndex(max(0, self.provider.findData(s.get("ai_provider"))))
        current = unprotect(s.get("ai_key") or "")
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.get_key = QPushButton("Get a free key...")
        self.get_key.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self._info()["key_url"])))
        self.remove = QPushButton("Remove my key")
        self.remove.setEnabled(bool(current))
        self.remove.clicked.connect(self._remove)
        self.provider.currentIndexChanged.connect(self._hint)
        self._hint()

        own = QWidget()
        own_lay = QVBoxLayout(own)
        own_lay.setContentsMargins(24, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(QLabel("From:"))
        row.addWidget(self.provider, 1)
        keyrow = QHBoxLayout()
        keyrow.addWidget(self.key, 1)
        keyrow.addWidget(self.get_key)
        own_lay.addLayout(row)
        own_lay.addLayout(keyrow)
        self._own = own

        if shared.using_shared(s):
            now = "Using Bofrot's free brain."
        elif current:
            now = f"Using your {PROVIDERS[s.get('ai_provider') or 'groq']['name']} key ({mask(current)})."
        else:
            now = "No brain yet: he uses his built-in commands."
        self.status = QLabel(now)
        self.status.setWordWrap(True)

        self.save_btn = QPushButton("Save")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self._test)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addWidget(self.remove)
        buttons.addStretch(1)
        buttons.addWidget(close)
        buttons.addWidget(self.save_btn)

        lay = QVBoxLayout(self)
        lay.setSpacing(8)
        lay.addWidget(title)
        lay.addWidget(intro)
        lay.addSpacing(4)
        lay.addWidget(self.use_shared)
        lay.addWidget(_small(SHARED_NOTE if shared.available() else "Not available in this version."))
        lay.addWidget(self.use_own)
        lay.addWidget(_small(OWN_NOTE))
        lay.addWidget(own)
        lay.addWidget(self.status)
        lay.addSpacing(4)
        lay.addLayout(buttons)
        self.use_own.toggled.connect(self._mode)
        self._mode()

        self._pending: tuple[str, str] | None = None        # (what's being checked, the key)
        app.ai.key_checked.connect(self._checked)

    def _info(self) -> dict:
        return PROVIDERS[self.provider.currentData()]

    def _hint(self) -> None:
        current = unprotect(self.app.settings.get("ai_key") or "")
        same = current and self.provider.currentData() == self.app.settings.get("ai_provider")
        self.key.setPlaceholderText(f"Saved: {mask(current)}  (paste a new one to change it)" if same
                                    else f"Paste your key ({self._info()['key_hint']})")

    def _mode(self) -> None:
        self._own.setEnabled(self.use_own.isChecked())

    def _test(self) -> None:
        s = self.app.settings
        if self.use_shared.isChecked():
            self._pending = ("shared", "bofrot-" + shared.install_id(s))
            self.app.ai.brain.provider = "bofrot"
        else:
            key = self.key.text().strip()
            same = self.provider.currentData() == s.get("ai_provider")
            if not key and same:
                key = unprotect(s.get("ai_key") or "")        # switching back to the key you saved before
            if not key:
                self.status.setText(ERRORS["no_key"])
                return
            self._pending = (self.provider.currentData(), key)
            self.app.ai.brain.provider = self.provider.currentData()
        self.save_btn.setEnabled(False)
        self.status.setText("Checking...")
        self.app.ai.check_key(self._pending[1])

    def _checked(self, ok: bool, detail: str) -> None:
        if self._pending is None:
            return
        (which, key), self._pending = self._pending, None
        self.save_btn.setEnabled(True)
        s = self.app.settings
        if not ok:
            self.app.use_brain()                              # back to what was working
            self.status.setText(ERRORS.get(detail, ERRORS["server"]))
            return
        if which == "shared":
            s.set("ai_source", "shared")
            self.status.setText("Connected to Bofrot's free brain!")
        else:
            try:
                stored = protect(key)
            except OSError:
                self.app.use_brain()
                self.status.setText("Couldn't store the key securely on this computer.")
                return
            s.set("ai_provider", which)
            s.set("ai_key", stored)
            s.set("ai_source", "own")
            self.key.clear()
            self._hint()
            self.remove.setEnabled(True)
            self.status.setText(f"Connected! Using {detail}.")
        self.app.ai_connected()

    def _remove(self) -> None:
        s = self.app.settings
        s.set("ai_key", "")
        if shared.available():
            s.set("ai_source", "shared")
            self.use_shared.setChecked(True)
        self.app.use_brain()
        self.remove.setEnabled(False)
        self._hint()
        self.status.setText("Your key is removed." + (" He's back on the free brain." if shared.available()
                                                     else " He's back to his built-in commands."))

    def closeEvent(self, e) -> None:
        try:
            self.app.ai.key_checked.disconnect(self._checked)
        except (RuntimeError, TypeError):
            pass
        if self._pending is not None:
            self.app.use_brain()
        super().closeEvent(e)
