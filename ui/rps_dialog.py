"""v2: the rock, paper, scissors window. Three buttons with drawn hands; he
counts "rock... paper... scissors!" with hops, then shows his move above his head."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from character.effects import paint_hand
from features.games.rps import MOVES


def hand_icon(sign: str, size: int = 64) -> QIcon:
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(size / 2, size / 2 + 4)
    p.scale(size / 80, size / 80)
    paint_hand(p, sign)
    p.end()
    return QIcon(pm)


class RpsDialog(QDialog):
    def __init__(self, on_move: Callable[[str], None]) -> None:
        super().__init__(None)
        self.setWindowTitle("Rock, paper, scissors")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._on_move = on_move
        layout = QVBoxLayout(self)
        title = QLabel("Rock, paper, scissors!")
        f = QFont("Segoe UI", 13)
        f.setWeight(QFont.Weight.Bold)
        title.setFont(f)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status = QLabel("Pick one. He's watching...")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.score = QLabel("You 0 : 0 Bofrot")
        sf = QFont("Segoe UI", 11)
        sf.setWeight(QFont.Weight.DemiBold)
        self.score.setFont(sf)
        self.score.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addWidget(self.score)
        row = QHBoxLayout()
        self.buttons: list[QPushButton] = []
        for move in MOVES:
            b = QPushButton(move.capitalize())
            b.setIcon(hand_icon(move))
            b.setIconSize(QSize(56, 56))
            b.setMinimumSize(110, 96)
            b.clicked.connect(lambda _=False, m=move: self._pick(m))
            row.addWidget(b)
            self.buttons.append(b)
        layout.addLayout(row)
        layout.addWidget(self.status)

    def _pick(self, move: str) -> None:
        self.set_waiting(True)
        self.status.setText("Rock... paper... scissors...")
        self._on_move(move)

    def set_waiting(self, waiting: bool) -> None:
        for b in self.buttons:
            b.setEnabled(not waiting)

    def show_result(self, text: str, score: str) -> None:
        self.status.setText(text)
        self.score.setText(score)
        self.set_waiting(False)
