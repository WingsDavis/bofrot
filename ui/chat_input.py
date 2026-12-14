"""The little chat box that opens under Bofrot (double-click him or Ctrl+Shift+B).

Enter sends, Esc or clicking elsewhere closes it, Up/Down recall what you
typed before. It stays open after sending so you can keep chatting.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QWidget

from character import palette as C

WIDTH = 250
HISTORY = 30


class _Line(QLineEdit):
    """QLineEdit with history on Up/Down and Esc to close."""
    escape = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.history: list[str] = []
        self._pos = 0

    def remember(self, text: str) -> None:
        if text and (not self.history or self.history[-1] != text):
            self.history.append(text)
            del self.history[:-HISTORY]
        self._pos = len(self.history)

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.escape.emit()
        elif e.key() == Qt.Key.Key_Up and self.history:
            self._pos = max(0, self._pos - 1)
            self.setText(self.history[self._pos])
        elif e.key() == Qt.Key.Key_Down and self.history:
            self._pos = min(len(self.history), self._pos + 1)
            self.setText(self.history[self._pos] if self._pos < len(self.history) else "")
        else:
            super().keyPressEvent(e)


class ChatInput(QWidget):
    submitted = Signal(str)
    closed = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("Talk to Bofrot")

        self.line = _Line()
        self.line.setPlaceholderText("Say something to Bofrot…")
        self.line.setFrame(False)
        f = QFont("Segoe UI", 10)
        self.line.setFont(f)
        self.line.setStyleSheet(
            "QLineEdit { background: transparent; color: #1A1A1A; border: none;"
            " selection-background-color: #F7913D; selection-color: white; }")
        self.line.returnPressed.connect(self._send)
        self.line.escape.connect(self.close_box)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 9, 16, 12)
        lay.addWidget(self.line)
        self.setFixedSize(WIDTH, 46)
        self._feet = QPoint()
        self._char_half_w = 60
        self._char_h = 140

    # ----- open / close -------------------------------------------------------
    def open_box(self) -> None:
        self._place()
        self.show()
        self.raise_()
        self.activateWindow()
        self.line.setFocus(Qt.FocusReason.ActiveWindowFocusReason)

    def close_box(self) -> None:
        if self.isVisible():
            self.hide()
            self.closed.emit()

    def toggle(self) -> None:
        if self.isVisible() and self.isActiveWindow():
            self.close_box()
        else:
            self.open_box()

    def _send(self) -> None:
        text = self.line.text().strip()
        if not text:
            return
        self.line.remember(text)
        self.line.clear()
        self.submitted.emit(text)

    def changeEvent(self, e: QEvent) -> None:
        super().changeEvent(e)
        # Clicking anywhere else closes the box (after the click is handled,
        # so a double-click on Bofrot that re-opens it isn't fought).
        if e.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            QTimer.singleShot(150, self._close_if_inactive)

    def _close_if_inactive(self) -> None:
        if self.isVisible() and not self.isActiveWindow():
            self.close_box()

    # ----- placement ------------------------------------------------------------
    def follow(self, feet: QPoint, char_half_w: int, char_h: int) -> None:
        """Keep the box next to Bofrot: under his feet, or beside him near the taskbar."""
        self._feet, self._char_half_w, self._char_h = feet, char_half_w, char_h
        if self.isVisible():
            self._place()

    def _place(self) -> None:
        feet = self._feet
        screen = QGuiApplication.screenAt(feet) or QGuiApplication.primaryScreen()
        area: QRect = screen.availableGeometry()
        w, h = self.width(), self.height()
        x = feet.x() - w // 2
        y = feet.y() + 6
        if y + h > area.bottom():
            # Usually he stands on the taskbar: put the box beside him at knee height.
            y = feet.y() - h - 2
            x = feet.x() - self._char_half_w - w - 6
            if x < area.left():
                x = feet.x() + self._char_half_w + 6
        x = max(area.left() + 2, min(x, area.right() - w - 2))
        y = max(area.top() + 2, min(y, area.bottom() - h))
        self.move(x, y)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = self.rect().adjusted(3, 3, -6, -6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(26, 26, 26, 70))
        p.drawRoundedRect(r.translated(3, 3), 17, 17)
        p.setPen(QPen(C.OUTLINE, 2.6))
        p.setBrush(QColor("#FFFDF8"))
        p.drawRoundedRect(r, 17, 17)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C.ORANGE)                       # little antenna-orange dot as a cue
        p.drawEllipse(QPoint(r.left() + 9, r.center().y()), 3, 3)
        p.end()
