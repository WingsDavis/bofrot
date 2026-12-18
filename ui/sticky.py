"""v2: a sticky note he leaves for you ("You left me for 3 hours").

A little yellow square, slightly crooked, with a strip of tape and his
handwriting. It stays stuck beside him until you click it (then it peels
off), or for 20 minutes.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

SIZE = 168
PAPER = QColor("#FFE97A")
PAPER_EDGE = QColor("#E9CF52")
TAPE = QColor(255, 255, 255, 150)
INK = QColor("#3B2F2A")
LIFETIME_MS = 20 * 60 * 1000


class StickyNote(QWidget):
    peeled = Signal()

    def __init__(self, text: str, signature: str = "- Bofrot", tilt: float = -4.0) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint
                            | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click to peel it off")
        self.text, self.signature, self.tilt = text, signature, tilt
        pad = 26
        self.resize(SIZE + pad * 2, SIZE + pad * 2)
        self.font = QFont("Segoe Print", 11)
        if not self.font.exactMatch():
            self.font = QFont("Comic Sans MS", 11)
        self.sig_font = QFont(self.font)
        self.sig_font.setPointSize(9)
        self._peel = 0.0                      # 0 stuck .. 1 gone
        self._anim = QTimer(self)
        self._anim.timeout.connect(self._step)
        QTimer.singleShot(LIFETIME_MS, self.peel)

    def peel(self) -> None:
        if not self._anim.isActive() and self.isVisible():
            self._anim.start(16)

    def _step(self) -> None:
        self._peel += 0.06
        if self._peel >= 1.0:
            self._anim.stop()
            self.close()
            self.peeled.emit()
            return
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.peel()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        u = self._peel
        p.setOpacity(1.0 - u)
        p.translate(self.width() / 2, self.height() / 2 + 40 * u * u)
        p.rotate(self.tilt + 25 * u)
        s = SIZE / 2
        # A soft shadow, then the paper with a curled bottom-right corner.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawRect(QRectF(-s + 4, -s + 6, SIZE, SIZE))
        paper = QPainterPath()
        paper.moveTo(-s, -s)
        paper.lineTo(s, -s)
        paper.lineTo(s, s - 18)
        paper.quadTo(s - 4, s - 4, s - 18, s)
        paper.lineTo(-s, s)
        paper.closeSubpath()
        p.setBrush(PAPER)
        p.drawPath(paper)
        curl = QPainterPath()
        curl.moveTo(s, s - 18)
        curl.quadTo(s - 14, s - 14, s - 18, s)
        curl.quadTo(s - 6, s - 6, s, s - 18)
        p.setBrush(PAPER_EDGE)
        p.drawPath(curl)
        # Tape across the top.
        p.save()
        p.rotate(3)
        p.setBrush(TAPE)
        p.drawRect(QRectF(-30, -s - 9, 60, 20))
        p.restore()
        # The note, in his handwriting.
        p.setPen(INK)
        p.setFont(self.font)
        p.drawText(QRectF(-s + 14, -s + 20, SIZE - 28, SIZE - 52),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, self.text)
        p.setFont(self.sig_font)
        p.drawText(QRectF(-s + 14, s - 34, SIZE - 34, 22), Qt.AlignmentFlag.AlignRight, self.signature)
        # A tiny doodle heart by the signature.
        h = QPainterPath()
        cx, cy = -s + 24, s - 22
        h.moveTo(cx, cy + 5)
        h.cubicTo(cx - 9, cy - 2, cx - 4, cy - 9, cx, cy - 3)
        h.cubicTo(cx + 4, cy - 9, cx + 9, cy - 2, cx, cy + 5)
        p.setPen(QPen(QColor("#E2574C"), 1.6))
        p.setBrush(QColor("#F2644A"))
        p.drawPath(h)
        p.end()
