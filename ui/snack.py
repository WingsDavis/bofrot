"""v2: the bofrot snack you feed him. A little golden, sugar-dusted ball in
its own small window that you can drag.

  * Drop it on Bofrot: `eaten` (he eats it there and then).
  * Drop it anywhere else: it falls to his floor with a bounce, then
    `landed(x)` so he can walk over and eat it.
  * Left alone for a couple of minutes, it fades away.
"""
from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

GRAVITY = 2600.0              # px/s², scaled by size
EXPIRE_S = 150.0


class Snack(QWidget):
    eaten = Signal()          # dropped on him
    landed = Signal(int)      # fell to the floor at this x (centre)
    gone = Signal()           # faded away uneaten

    def __init__(self, size: int, over_him, floor_y) -> None:
        """over_him(QRect) -> bool; floor_y() -> int (screen y of his feet)."""
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._over_him, self._floor_y = over_him, floor_y
        self._press: QPoint | None = None
        self._vy = 0.0
        self._bounced = False
        self._born = time.monotonic()
        self._fade = 1.0
        rng = random.Random()
        self._sugar = [(rng.uniform(-0.75, 0.75), rng.uniform(-0.75, 0.75), rng.uniform(0.6, 1.2)) for _ in range(16)]
        self._fall = QTimer(self)
        self._fall.timeout.connect(self._step_fall)
        self._life = QTimer(self)
        self._life.timeout.connect(self._check_expire)
        self._life.start(500)
        self.on_floor = False

    # ----- drawing -------------------------------------------------------------------------
    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(self._fade)
        s = self.width()
        r = s * 0.42
        c = QPointF(s / 2, s / 2)
        # Soft shadow under it.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(90, 60, 30, 50))
        p.drawEllipse(QPointF(c.x(), c.y() + r * 0.92), r * 0.8, r * 0.16)
        # The golden-brown ball.
        g = QRadialGradient(QPointF(c.x() - r * 0.35, c.y() - r * 0.4), r * 1.5)
        g.setColorAt(0.0, QColor("#F6C46A"))
        g.setColorAt(0.45, QColor("#DB8E36"))
        g.setColorAt(1.0, QColor("#9C561B"))
        p.setBrush(g)
        p.setPen(QPen(QColor("#5E3410"), max(1.2, s * 0.025)))
        p.drawEllipse(c, r, r * 0.94)
        # A dusting of sugar.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 250, 240, 230))
        for x, y, k in self._sugar:
            if x * x + y * y < 0.6:
                p.drawEllipse(QPointF(c.x() + x * r, c.y() + y * r), s * 0.018 * k, s * 0.018 * k)
        # Shine.
        p.setBrush(QColor(255, 255, 255, 120))
        p.drawEllipse(QPointF(c.x() - r * 0.4, c.y() - r * 0.45), r * 0.22, r * 0.14)
        p.end()

    # ----- dragging --------------------------------------------------------------------------
    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self._fall.stop()
            self.on_floor = False
            self._press = e.globalPosition().toPoint() - self.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e) -> None:
        if self._press is not None:
            self.move(e.globalPosition().toPoint() - self._press)

    def mouseReleaseEvent(self, e) -> None:
        if self._press is None:
            return
        self._press = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.drop()

    def drop(self) -> None:
        self._born = time.monotonic()
        if self._over_him(self.frameGeometry()):
            self.eaten.emit()
            return
        self._vy = 0.0
        self._bounced = False
        self._last = time.monotonic()
        self._fall.start(16)

    # ----- falling -----------------------------------------------------------------------------
    def _step_fall(self) -> None:
        now = time.monotonic()
        dt = min(0.05, now - self._last)
        self._last = now
        floor = self._floor_y() - self.height() + round(self.height() * 0.08)
        self._vy += GRAVITY * dt
        y = self.y() + self._vy * dt
        if self._over_him(self.frameGeometry()):
            self._fall.stop()
            self.eaten.emit()                 # fell right into his hands
            return
        if y >= floor:
            y = floor
            if not self._bounced and self._vy > 300:
                self._vy = -self._vy * 0.3
                self._bounced = True
            else:
                self._fall.stop()
                self.move(self.x(), int(floor))
                self.on_floor = True
                self.landed.emit(self.x() + self.width() // 2)
                return
        self.move(self.x(), int(y))

    def _check_expire(self) -> None:
        if self._press is not None:
            return
        age = time.monotonic() - self._born
        if age > EXPIRE_S:
            self._fade = max(0.0, 1.0 - (age - EXPIRE_S) / 2.0)
            self.update()
            if self._fade <= 0:
                self._life.stop()
                self.gone.emit()
                self.close()

    def centre(self) -> QPoint:
        return self.frameGeometry().center()

    def wobble(self) -> None:
        """A tiny jiggle as he picks it up."""
        x0 = self.x()
        for i in range(6):
            QTimer.singleShot(i * 40, lambda i=i: self.move(x0 + round(3 * math.sin(i * 2.4)), self.y()))
