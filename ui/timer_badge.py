"""The little Pomodoro timer that floats beside Bofrot.

A pill with a progress ring and the time left. It repaints once a second
while the timer runs and not at all while paused. Click it to pause or resume.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from character import palette as C

W, H = 112, 34
MARGIN, SHADOW = 3, 3

PHASE_COLOR = {"focus": QColor("#F47B2A"), "break": QColor("#3BAA8C"), "long_break": QColor("#3B8CD0")}
PHASE_LABEL = {"focus": "Focus", "break": "Break", "long_break": "Long break"}


class TimerBadge(QWidget):
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint
                            | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click to pause or resume")
        self.setFixedSize(W + 2 * MARGIN + SHADOW, H + 2 * MARGIN + SHADOW)

        self.time_font = QFont("Segoe UI", 11)
        self.time_font.setWeight(QFont.Weight.Bold)
        self.time_font.setStyleHint(QFont.StyleHint.SansSerif)
        self.label_font = QFont("Segoe UI", 7)

        self.phase = "focus"
        self.time_text = ""
        self.progress = 0.0
        self.paused = False
        self.below = True                     # under his feet (else beside him)

    def set_state(self, phase: str, time_text: str, progress: float, paused: bool) -> None:
        if (phase, time_text, round(progress, 3), paused) == (self.phase, self.time_text,
                                                               round(self.progress, 3), self.paused):
            return
        self.phase, self.time_text, self.progress, self.paused = phase, time_text, progress, paused
        self.update()

    def place(self, feet: QPoint, char_half_w: int) -> None:
        """Under his feet if there's room, otherwise beside him at knee height."""
        screen = QGuiApplication.screenAt(feet) or QGuiApplication.primaryScreen()
        area: QRect = screen.availableGeometry()
        w, h = self.width(), self.height()
        x, y = feet.x() - w // 2, feet.y() + 4
        self.below = y + h <= area.bottom()
        if not self.below:
            # The chat box takes his left side near the taskbar, so use his right.
            y = feet.y() - h - 2
            x = feet.x() + char_half_w + 4
            if x + w > area.right():
                x = feet.x() - char_half_w - w - 4
                y -= 52                        # stack above where the chat box goes
        x = max(area.left() + 2, min(x, area.right() - w - 2))
        y = max(area.top() + 2, min(y, area.bottom() - h))
        self.move(x, y)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        body = QRectF(MARGIN, MARGIN, W, H)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(26, 26, 26, 70))
        p.drawRoundedRect(body.translated(SHADOW, SHADOW), H / 2, H / 2)
        p.setPen(QPen(C.OUTLINE, 2.4))
        p.setBrush(QColor("#FFFDF8"))
        p.drawRoundedRect(body, H / 2, H / 2)

        colour = QColor(150, 140, 132) if self.paused else PHASE_COLOR.get(self.phase, C.ORANGE)
        # Progress ring.
        ring = QRectF(body.left() + 7, body.top() + 6, H - 12, H - 12)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(236, 228, 220), 3.4))
        p.drawEllipse(ring)
        p.setPen(QPen(colour, 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        span = -int(360 * 16 * (1.0 - self.progress))      # time left, shrinking clockwise
        if span:
            p.drawArc(ring, 90 * 16, span)
        if self.paused:                                      # pause bars in the ring
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(colour)
            c = ring.center()
            p.drawRoundedRect(QRectF(c.x() - 4, c.y() - 4.5, 3, 9), 1, 1)
            p.drawRoundedRect(QRectF(c.x() + 1, c.y() - 4.5, 3, 9), 1, 1)

        tx = ring.right() + 7
        label = "Paused" if self.paused else PHASE_LABEL.get(self.phase, "")
        p.setPen(colour)
        p.setFont(self.label_font)
        lh = QFontMetrics(self.label_font).height()
        p.drawText(QRectF(tx, body.top() + 3, body.right() - tx - 8, lh), Qt.AlignmentFlag.AlignLeft, label)
        p.setPen(C.OUTLINE)
        p.setFont(self.time_font)
        p.drawText(QRectF(tx, body.top() + lh, body.right() - tx - 8, body.height() - lh - 2),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, self.time_text)
        p.end()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
