"""v2: the birthday party: confetti raining down the whole screen, balloons floating up
and a banner. A see-through window you can click straight through; it goes away by itself."""
from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

DURATION = 14.0
COLOURS = [QColor(c) for c in ("#F7913D", "#FFC83D", "#F2644A", "#7EC8F2", "#8BD17C", "#C58BE8", "#FF8FB3")]


class Party(QWidget):
    def __init__(self, geometry, banner: str) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint
                            | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setGeometry(geometry)
        self.banner = banner
        w, h = geometry.width(), geometry.height()
        rng = random.Random()
        self.confetti = [(rng.uniform(0, w), rng.uniform(-h, 0), rng.uniform(80, 190), rng.uniform(0, 6.3),
                          rng.uniform(2, 6), rng.choice(COLOURS), rng.uniform(5, 10)) for _ in range(160)]
        self.balloons = [(rng.uniform(0.05, 0.95) * w, h + rng.uniform(40, 500), rng.uniform(70, 120),
                          rng.choice(COLOURS), rng.uniform(0, 6.3)) for _ in range(11)]
        self.font = QFont("Segoe UI", 34)
        self.font.setWeight(QFont.Weight.Black)
        self._t0 = time.monotonic()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def _tick(self) -> None:
        if time.monotonic() - self._t0 > DURATION:
            self._timer.stop()
            self.close()
            return
        self.update()

    def paintEvent(self, e) -> None:  # noqa: N802
        t = time.monotonic() - self._t0
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        fade = min(1.0, (DURATION - t) / 1.5)
        p.setOpacity(max(0.0, fade))
        w, h = self.width(), self.height()
        # Balloons drifting up, each on a wavy string.
        for x0, y0, speed, colour, ph in self.balloons:
            y = y0 - speed * t
            if y < -200:
                continue
            x = x0 + 22 * math.sin(t * 0.9 + ph)
            string = QPainterPath(QPointF(x, y + 34))
            for k in range(1, 6):
                string.lineTo(x + 6 * math.sin(t * 2 + ph + k), y + 34 + k * 16)
            p.setPen(QPen(QColor(90, 80, 70, 160), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(string)
            p.setPen(QPen(colour.darker(130), 2))
            p.setBrush(colour)
            p.drawEllipse(QPointF(x, y), 26, 33)
            knot = QPainterPath(QPointF(x - 5, y + 38))
            knot.lineTo(x + 5, y + 38)
            knot.lineTo(x, y + 31)
            knot.closeSubpath()
            p.drawPath(knot)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 110))
            p.drawEllipse(QPointF(x - 9, y - 12), 6, 10)
        # Confetti falling and fluttering.
        p.setPen(Qt.PenStyle.NoPen)
        for x0, y0, speed, ph, spin, colour, size in self.confetti:
            y = (y0 + speed * t) % (h + 40) - 20 if t > 0.3 else y0 + speed * t
            if y < -20:
                continue
            x = x0 + 18 * math.sin(t * 1.7 + ph)
            p.save()
            p.translate(x, y)
            p.rotate((t * spin * 60 + ph * 50) % 360)
            p.scale(1.0, abs(math.cos(t * spin + ph)) + 0.15)
            p.setBrush(colour)
            p.drawRect(QRectF(-size / 2, -size / 4, size, size / 2))
            p.restore()
        # The banner, popping in at the top.
        pop = min(1.0, t / 0.5)
        pop = 1 + 0.15 * math.sin(pop * math.pi) if pop < 1 else 1.0
        p.save()
        p.translate(w / 2, h * 0.16)
        p.scale(pop, pop)
        p.setFont(self.font)
        path = QPainterPath()
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(self.banner)
        path.addText(-tw / 2, fm.ascent() / 2 - 4, self.font, self.banner)
        p.setPen(QPen(QColor(40, 30, 25), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFC83D"))
        p.drawPath(path)
        p.restore()
        p.end()
