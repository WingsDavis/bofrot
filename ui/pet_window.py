"""The frameless, transparent, always-on-top window Bofrot lives in.

The window is a little larger than Bofrot so effects (Zzz, stars, antenna
wobble) have room. Fully transparent pixels let clicks fall through to the
windows underneath, and presses outside his silhouette are ignored.

Position is tracked by Bofrot's *feet* (the anchor), so changing his size
keeps him standing in the same spot.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, Qt, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QMouseEvent, QPainter, QTransform
from PySide6.QtWidgets import QWidget

from character import rig as R
from character.renderer import BofrotRenderer
from character.rig import Pose

# Canvas around the character, in design units.
CANVAS_W, CANVAS_H = 300.0, 280.0
GROUND_X, GROUND_Y = 150.0, 260.0

DRAG_THRESHOLD = 4  # px before a press becomes a drag


class PetWindow(QWidget):
    context_menu_requested = Signal(QPoint)
    moved = Signal(QPoint)  # new feet anchor, emitted when a drag ends

    def __init__(self, size_px: int) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool              # no taskbar button
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Bofrot")

        self.renderer = BofrotRenderer()
        self.pose = Pose()
        self._scale = 1.0
        self._press_global: QPoint | None = None
        self._press_offset = QPoint()
        self._dragging = False

        self.set_size(size_px)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    # ----- geometry -------------------------------------------------------
    def set_size(self, size_px: int) -> None:
        anchor = self.anchor() if self.isVisible() else None
        self._scale = size_px / R.CHAR_HEIGHT
        self.setFixedSize(round(CANVAS_W * self._scale), round(CANVAS_H * self._scale))
        if anchor is not None:
            self.move_anchor_to(anchor)
        self.update()

    def anchor(self) -> QPoint:
        """Screen position of the point between Bofrot's feet."""
        return self.pos() + QPoint(round(GROUND_X * self._scale), round(GROUND_Y * self._scale))

    def move_anchor_to(self, anchor: QPoint) -> None:
        self.move(anchor - QPoint(round(GROUND_X * self._scale), round(GROUND_Y * self._scale)))

    def clamp_anchor(self, anchor: QPoint) -> QPoint:
        """Keep Bofrot fully on a screen's work area (above the taskbar)."""
        screen = QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        half_w = round(95 * self._scale)
        height = round(R.CHAR_HEIGHT * self._scale)
        x = min(max(anchor.x(), area.left() + half_w), area.right() - half_w)
        y = min(max(anchor.y(), area.top() + height), area.bottom() - 2)
        return QPoint(x, y)

    def default_anchor(self) -> QPoint:
        area = QGuiApplication.primaryScreen().availableGeometry()
        return QPoint(area.right() - round(130 * self._scale), area.bottom() - 2)

    def _char_transform(self) -> QTransform:
        t = QTransform()
        t.translate(GROUND_X * self._scale, GROUND_Y * self._scale)
        t.scale(self._scale, self._scale)
        return t

    def hit(self, pos: QPointF) -> bool:
        path = self._char_transform().map(self.renderer.silhouette(self.pose))
        return path.contains(pos)

    # ----- painting -------------------------------------------------------
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setTransform(self._char_transform())
        self.renderer.paint(p, self.pose)
        p.end()

    # ----- mouse ----------------------------------------------------------
    def mousePressEvent(self, e: QMouseEvent) -> None:
        if not self.hit(e.position()):
            e.ignore()
            return
        if e.button() == Qt.MouseButton.LeftButton:
            self._press_global = e.globalPosition().toPoint()
            self._press_offset = self._press_global - self.pos()
            self._dragging = False
        elif e.button() == Qt.MouseButton.RightButton:
            self.context_menu_requested.emit(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        if self._press_global is None:
            return
        g = e.globalPosition().toPoint()
        if not self._dragging and (g - self._press_global).manhattanLength() >= DRAG_THRESHOLD:
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        if self._dragging:
            self.move(g - self._press_offset)

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        if e.button() != Qt.MouseButton.LeftButton or self._press_global is None:
            return
        if self._dragging:
            self.move_anchor_to(self.clamp_anchor(self.anchor()))
            self.moved.emit(self.anchor())
        self._press_global = None
        self._dragging = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)
