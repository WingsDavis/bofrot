"""v2: the typing race window. The race starts with your first key; his bar fills at
his speed. Pasting doesn't count."""
from __future__ import annotations

import html
import random
import time
from typing import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
                               QVBoxLayout)

from features.games.typing import correct_prefix, pick_sentence, wpm


class TypingDialog(QDialog):
    def __init__(self, his_wpm: Callable[[], int], on_start: Callable[[], None],
                 on_finish: Callable[[bool, int, int], None]) -> None:
        super().__init__(None)
        self.setWindowTitle("Typing race")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMinimumWidth(560)
        self._his_wpm, self._on_start, self._on_finish = his_wpm, on_start, on_finish
        self.rng = random.Random()
        self.sentence = ""
        self._t0: float | None = None
        self._done = False
        self._keys = 0
        self._last_text = ""

        layout = QVBoxLayout(self)
        title = QLabel("Typing race!")
        f = QFont("Segoe UI", 13)
        f.setWeight(QFont.Weight.Bold)
        title.setFont(f)
        self.info = QLabel()
        self.target = QLabel()
        tf = QFont("Consolas", 13)
        self.target.setFont(tf)
        self.target.setWordWrap(True)
        self.target.setTextFormat(Qt.TextFormat.RichText)
        self.box = QLineEdit()
        self.box.setFont(tf)
        self.box.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.box.textEdited.connect(self._typed)
        self.you_bar, self.his_bar = QProgressBar(), QProgressBar()
        for bar in (self.you_bar, self.his_bar):
            bar.setTextVisible(False)
            bar.setFixedHeight(14)
        self.you_bar.setStyleSheet("QProgressBar::chunk { background: #5BC46A; border-radius: 4px; }")
        self.his_bar.setStyleSheet("QProgressBar::chunk { background: #F7913D; border-radius: 4px; }")
        self.status = QLabel("Start typing when you're ready. The clock starts with your first key.")
        self.again = QPushButton("Race again")
        self.again.clicked.connect(self.new_race)
        self.again.hide()

        layout.addWidget(title)
        layout.addWidget(self.info)
        layout.addWidget(self.target)
        layout.addWidget(self.box)
        for name, bar in (("You", self.you_bar), ("Bofrot", self.his_bar)):
            row = QHBoxLayout()
            lab = QLabel(name)
            lab.setFixedWidth(52)
            row.addWidget(lab)
            row.addWidget(bar)
            layout.addLayout(row)
        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.again)
        layout.addLayout(bottom)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.new_race()

    def new_race(self) -> None:
        self.sentence = pick_sentence(self.rng, self.sentence or None)
        self._t0, self._done, self._keys, self._last_text = None, False, 0, ""
        self.info.setText(f"Bofrot types at {self._his_wpm()} words per minute. Can you beat him?")
        for bar in (self.you_bar, self.his_bar):
            bar.setRange(0, len(self.sentence))
            bar.setValue(0)
        self.box.clear()
        self.box.setEnabled(True)
        self.box.setFocus()
        self.again.hide()
        self.status.setText("Start typing when you're ready. The clock starts with your first key.")
        self._paint_target("")

    def _paint_target(self, typed: str) -> None:
        n = correct_prefix(self.sentence, typed)
        ok = html.escape(self.sentence[:n])
        bad_len = max(0, min(len(typed), len(self.sentence)) - n)
        bad = html.escape(self.sentence[n:n + bad_len])
        rest = html.escape(self.sentence[n + bad_len:])
        self.target.setText(f"<span style='color:#5BC46A'>{ok}</span>"
                            f"<span style='background:#E8452C;color:white'>{bad}</span>"
                            f"<span style='color:#9A9A9A'>{rest}</span>")

    def _typed(self, text: str) -> None:
        if self._done:
            return
        if len(text) - len(self._last_text) > 2:            # pasted: doesn't count
            self.box.setText(self._last_text)
            self.status.setText("No pasting! Type it out.")
            return
        self._last_text = text
        if self._t0 is None and text:
            self._t0 = time.monotonic()
            self._timer.start(50)
            self.status.setText("Go go go!")
            self._on_start()
        self._keys += 1
        self._paint_target(text)
        self.you_bar.setValue(correct_prefix(self.sentence, text))
        if text == self.sentence:
            self._end(you_won=True)

    def _tick(self) -> None:
        if self._t0 is None or self._done:
            return
        chars = (time.monotonic() - self._t0) * self._his_wpm() * 5 / 60
        self.his_bar.setValue(min(len(self.sentence), int(chars)))
        if chars >= len(self.sentence):
            self._end(you_won=False)

    def _end(self, you_won: bool) -> None:
        self._done = True
        self._timer.stop()
        secs = time.monotonic() - (self._t0 or time.monotonic())
        typed = correct_prefix(self.sentence, self.box.text())
        your_wpm = wpm(typed, secs)
        if you_won:
            self.his_bar.setValue(min(len(self.sentence), int(secs * self._his_wpm() * 5 / 60)))
            self.status.setText(f"You win! {your_wpm} words per minute.")
        else:
            self.status.setText(f"Bofrot wins! You were at {your_wpm} words per minute.")
        self.box.setEnabled(False)
        self.again.show()
        self.again.setFocus()
        self._on_finish(you_won, your_wpm, self._his_wpm())
