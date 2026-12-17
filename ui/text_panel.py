"""v2: a window for text too long for his bubble: translations, summaries, explanations
and your saved clips. Scroll it, copy it, or have him read it out."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout


class TextPanel(QDialog):
    def __init__(self, read: Callable[[str], None], copying: Callable[[], None]) -> None:
        super().__init__(None)
        self.setWindowTitle("Bofrot")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)     # you may be typing somewhere
        self._copying = copying
        self.title = QLabel()
        f = QFont("Segoe UI", 12)
        f.setWeight(QFont.Weight.Bold)
        self.title.setFont(f)
        self.title.setWordWrap(True)
        self.body = QTextBrowser()
        self.body.setOpenLinks(False)                # it's only text: nothing in it can be opened
        self.body.setFont(QFont("Segoe UI", 10))
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color: #666;")
        self.copy = QPushButton("Copy")
        self.copy.clicked.connect(self._copy)
        self.read = QPushButton("Read it out")
        self.read.clicked.connect(lambda: read(self.body.toPlainText()))
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        row = QHBoxLayout()
        row.addWidget(self.copy)
        row.addWidget(self.read)
        row.addStretch(1)
        row.addWidget(close)
        lay = QVBoxLayout(self)
        lay.addWidget(self.title)
        lay.addWidget(self.body, 1)
        lay.addWidget(self.note)
        lay.addLayout(row)

    def show_text(self, title: str, text: str, note: str = "", markdown: bool = False, readable: bool = True) -> None:
        self.title.setText(title)
        if markdown:
            self.body.setMarkdown(text)
        else:
            self.body.setPlainText(text)
        self.note.setText(note)
        self.note.setVisible(bool(note))
        self.read.setVisible(readable)
        self.copy.setText("Copy")
        lines = len(text) / 55 + text.count("\n")
        self.resize(420, int(min(460, max(190, 130 + 21 * lines))))
        self.show()
        self.raise_()

    def _copy(self) -> None:
        self._copying()                              # so his clipboard helper ignores it
        QApplication.clipboard().setText(self.body.toPlainText())
        self.copy.setText("Copied")
        QTimer.singleShot(1500, self, lambda: self.copy.setText("Copy"))
