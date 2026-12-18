"""The first window a new owner sees: what he is, how to talk to him, and what he may do.

Nothing here is ticked for you. The microphone stays off until you say so.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout
from data.computer import words

from character.sprites import SPRITE_DIR
from brain import shared
from features import startup

if TYPE_CHECKING:
    from app import BofrotApp


def _text(html: str) -> QLabel:
    label = QLabel(html)
    label.setWordWrap(True)
    return label


class Welcome(QDialog):
    def __init__(self, app: "BofrotApp") -> None:
        super().__init__(None)
        self.app = app
        self.setWindowTitle("Meet Bofrot")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setFixedWidth(460)

        picture = QLabel()
        waving = QPixmap(str(SPRITE_DIR / "excited.png"))
        if not waving.isNull():
            picture.setPixmap(waving.scaled(QSize(96, 96), Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))
        title = QLabel("Hi, I'm Bofrot!")
        f = QFont(title.font())
        f.setPointSize(16)
        f.setWeight(QFont.Weight.Bold)
        title.setFont(f)
        top = QHBoxLayout()
        top.addWidget(picture)
        beside = QVBoxLayout()
        beside.addWidget(title)
        beside.addWidget(_text("I live on your desktop now. I help out, I talk back, and I might borrow an icon."))
        top.addLayout(beside, 1)

        how = _text("<b>Double-click me</b> to chat. <b>Drag me</b> anywhere. <b>Right-click me</b> for settings, "
                    "or to send me away.<br>Try: “remind me in 10 minutes to stretch”, “steal something”.")

        self.mic = QCheckBox("Listen for “Hey Bofrot” (uses your microphone)")
        mic_note = _text(words("<small>Listening for his name happens on this computer. What you say after it goes to the AI "
                         "to be understood" + (" (through Bofrot's server)" if shared.available() else
                                               " if you add a key, otherwise to Windows' speech recognition (Microsoft)")
                         + ".</small>"))
        self.start = QCheckBox("Start Bofrot when I sign in")

        brain = QPushButton("Use my own AI key..." if shared.available() else "Give him an AI brain (free key)...")
        brain.clicked.connect(app.open_ai_settings)
        brain.setAutoDefault(False)
        brain_note = _text(
            "<small>He uses Bofrot's free AI brain, shared by everyone, with a daily limit. What you say to him goes "
            "through Bofrot's server to the AI company and isn't stored. Developers can use their own key instead: "
            "right-click him, then AI brain.</small>" if shared.available() else
            "<small>Without an AI brain he still does reminders, notes, timers, music and tricks, but he can't really "
            "have a conversation. You can add it later: right-click him, then AI brain.</small>")
        go = QPushButton("Let's go")
        go.setDefault(True)
        go.clicked.connect(self._go)
        buttons = QHBoxLayout()
        buttons.addWidget(brain)
        buttons.addStretch(1)
        buttons.addWidget(go)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(10)
        lay.addLayout(top)
        for w in (how, self.mic, mic_note, self.start, brain_note):
            lay.addWidget(w)
            if w in (how, mic_note, self.start):
                lay.addSpacing(8)
        lay.addSpacing(6)
        lay.addLayout(buttons)

    def _go(self) -> None:
        if self.mic.isChecked():
            self.app.voice.set_wake(True)
        if self.start.isChecked():
            startup.set_enabled(True)
        self.accept()

    def done(self, result: int) -> None:
        """Closed either way: don't ask again."""
        self.app.settings.set("welcomed", True)
        super().done(result)
