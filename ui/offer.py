"""v2: a few buttons he holds out when you copy something ("Summarise", "Read it"...).

Never takes the keyboard focus, and goes away by itself if you ignore it."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from character import palette as C

SHOW_MS = 11_000
STYLE = """QPushButton { border: none; border-radius: 9px; padding: 6px 11px; background: #FCE6D2; color: #2A2320;
           font: 600 9pt "Segoe UI"; }
           QPushButton:hover { background: #F7B27A; }
           QPushButton#no { background: transparent; color: #8A7F78; padding: 6px 7px; }
           QPushButton#no:hover { background: #F1EAE4; }"""


class OfferBar(QWidget):
    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint
                            | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setStyleSheet(STYLE)
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(10, 9, 10, 9)
        self._row.setSpacing(6)
        self.buttons: list[QPushButton] = []
        self._feet, self._half_w, self._avoid = QPoint(), 80, []
        self._hider = QTimer(self)
        self._hider.setSingleShot(True)
        self._hider.timeout.connect(self.hide)

    def offer(self, choices: list[tuple[str, Callable[[], None]]]) -> None:
        for b in self.buttons:
            self._row.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.buttons = []
        for label, run in [*choices, ("No thanks", None)]:
            b = QPushButton(label, self)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            if run is None:
                b.setObjectName("no")
            b.clicked.connect(lambda _=False, r=run: self._pick(r))
            self._row.addWidget(b)
            b.show()
            self.buttons.append(b)
        self.adjustSize()
        self._place()
        self.show()
        self.raise_()
        self._hider.start(SHOW_MS)

    def _pick(self, run: Callable[[], None] | None) -> None:
        self.hide()
        if run is not None:
            run()

    def hideEvent(self, _e) -> None:  # noqa: N802
        self._hider.stop()

    def follow(self, feet: QPoint, half_w: int, avoid: list[QRect]) -> None:
        self._feet, self._half_w, self._avoid = feet, half_w, avoid
        if self.isVisible():
            self._place()

    def _place(self) -> None:
        """Beside him, near his feet; on whichever side has room."""
        screen = QGuiApplication.screenAt(self._feet) or QGuiApplication.primaryScreen()
        area, w, h = screen.availableGeometry(), self.width(), self.height()
        y = max(area.top() + 2, min(self._feet.y() - h - 14, area.bottom() - h))
        right, left = self._feet.x() + self._half_w + 2, self._feet.x() - self._half_w - w - 2
        spots = [x for x in (right, left) if area.left() <= x and x + w <= area.right()]
        spots = spots or [max(area.left() + 2, min(right, area.right() - w - 2))]
        free = [x for x in spots if not any(QRect(x, y, w, h).intersects(r) for r in self._avoid)]
        self.move((free or spots)[0], y)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(C.OUTLINE, 2.6))
        p.setBrush(QColor("#FFFDF8"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 13, 13)
        p.end()
