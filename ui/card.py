"""The little list card Bofrot holds up beside him: tasks, notes, reminders, help.

Same family as the speech bubble: frameless, transparent, never takes focus.
Finished items get a tick and are crossed out. It hides itself after a time
scaled to its length, or when clicked.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from brain.reply import Card
from character import palette as C

WIDTH = 260
PAD = 14
MARGIN = 4
SHADOW = 3
MAX_ITEMS = 12
TICK_W = 18


class ListCard(QWidget):
    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint
                            | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.title_font = QFont("Segoe UI", 10)
        self.title_font.setWeight(QFont.Weight.Bold)
        self.item_font = QFont("Segoe UI", 9)
        self.done_font = QFont(self.item_font)
        self.done_font.setStrikeOut(True)
        self.foot_font = QFont("Segoe UI", 8)

        self._card: Card | None = None
        self._rows: list[tuple[str, bool, int]] = []       # text, done, height
        self._feet = QPoint()
        self._half_w = 80
        self._avoid: list[QRect] = []
        self._hider = QTimer(self)
        self._hider.setSingleShot(True)
        self._hider.timeout.connect(self.hide)

    # ----- public -------------------------------------------------------------------
    def show_card(self, card: Card) -> None:
        self._card = card
        self._layout()
        self._place()
        self.show()
        self.raise_()
        self._hider.start(min(30000, 8000 + 1500 * len(self._rows)))

    def follow(self, feet: QPoint, half_w: int, avoid: list[QRect] | None = None) -> None:
        """Stand beside him at `feet`, keeping clear of `avoid` (bubble, timer)."""
        self._feet, self._half_w, self._avoid = feet, half_w, avoid or []
        if self.isVisible():
            self._place()

    # ----- layout ---------------------------------------------------------------------
    def _text_w(self) -> int:
        return WIDTH - 2 * PAD - TICK_W

    def _layout(self) -> None:
        card = self._card
        items = card.items[:MAX_ITEMS]
        fm = QFontMetrics(self.item_font)
        self._rows = []
        for text, done in items:
            r = fm.boundingRect(QRect(0, 0, self._text_w(), 2000), Qt.TextFlag.TextWordWrap, text)
            self._rows.append((text, done, max(r.height(), fm.height())))
        more = len(card.items) - len(items)
        self._footer = (f"+ {more} more" + (f"   ·   {card.footer}" if card.footer else "")) if more > 0 else card.footer
        h = PAD + QFontMetrics(self.title_font).height() + 10
        h += sum(row[2] + 5 for row in self._rows)
        if self._footer:
            h += QFontMetrics(self.foot_font).height() + 8
        h += PAD - 4
        self._body_h = h
        self.setFixedSize(WIDTH + 2 * MARGIN + SHADOW, h + 2 * MARGIN + SHADOW)

    def _place(self) -> None:
        screen = QGuiApplication.screenAt(self._feet) or QGuiApplication.primaryScreen()
        area: QRect = screen.availableGeometry()
        w, h = self.width(), self.height()
        y = max(area.top() + 2, min(self._feet.y() - h, area.bottom() - h))
        right = self._feet.x() + self._half_w + 4
        left = self._feet.x() - self._half_w - w - 4
        spots = [right, left] if right + w <= area.right() else [left, right]
        spots = [max(area.left() + 2, min(x, area.right() - w - 2)) for x in spots]
        for x in spots:                                            # his right, else his left...
            if not any(QRect(x, y, w, h).intersects(r) for r in self._avoid):
                self.move(x, y)
                return
        # ...else tuck it under the things in the way, or above them.
        x = spots[0]
        avoid = QRect()
        for r in self._avoid:
            if QRect(x, y, w, h).intersects(r):
                avoid = avoid.united(r)
        below = avoid.bottom() + 6
        y = below if below + h <= area.bottom() else max(area.top() + 2, avoid.top() - h - 6)
        self.move(x, y)

    # ----- painting -------------------------------------------------------------------
    def paintEvent(self, _event) -> None:
        if not self._card:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        body = QRectF(MARGIN, MARGIN, WIDTH, self._body_h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(26, 26, 26, 70))
        p.drawRoundedRect(body.translated(SHADOW, SHADOW), 12, 12)
        p.setPen(QPen(C.OUTLINE, 2.6))
        p.setBrush(QColor("#FFFDF8"))
        p.drawRoundedRect(body, 12, 12)

        x, y = body.left() + PAD, body.top() + PAD
        p.setFont(self.title_font)
        th = QFontMetrics(self.title_font).height()
        p.setPen(C.OUTLINE)
        p.drawText(QRectF(x, y, WIDTH - 2 * PAD, th), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   self._card.title)
        p.setPen(QPen(C.ORANGE, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x, y + th + 3), QPointF(x + 34, y + th + 3))
        y += th + 10

        fm_h = QFontMetrics(self.item_font).height()
        for text, done, height in self._rows:
            self._paint_tick(p, QPointF(x + 6, y + fm_h / 2), done)
            p.setFont(self.done_font if done else self.item_font)
            p.setPen(QColor(150, 140, 132) if done else C.OUTLINE)
            p.drawText(QRectF(x + TICK_W, y, self._text_w(), height), Qt.TextFlag.TextWordWrap, text)
            y += height + 5
        if self._footer:
            p.setFont(self.foot_font)
            p.setPen(QColor(130, 120, 112))
            p.drawText(QRectF(x, y + 2, WIDTH - 2 * PAD, 20), Qt.AlignmentFlag.AlignLeft, self._footer)
        p.end()

    def _paint_tick(self, p: QPainter, c: QPointF, done: bool) -> None:
        if done:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(C.ORANGE)
            p.drawEllipse(c, 6, 6)
            path = QPainterPath(QPointF(c.x() - 3, c.y()))
            path.lineTo(c.x() - 0.8, c.y() + 2.4)
            path.lineTo(c.x() + 3.2, c.y() - 2.4)
            p.setPen(QPen(QColor("white"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        else:
            p.setPen(QPen(C.ORANGE, 1.8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, 2.6, 2.6)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self._hider.stop()
            self.hide()
