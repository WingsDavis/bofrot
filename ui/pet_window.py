"""The frameless, transparent, always-on-top window Bofrot lives in.

The window is larger than Bofrot so hops, stretches, antenna wobble and
effects (Zzz, stars) have room. Fully transparent pixels let clicks fall through to the
windows underneath, and presses outside his silhouette are ignored.

Position is tracked by Bofrot's *feet* (the anchor), so changing his size
keeps him standing in the same spot.
"""
from __future__ import annotations

import time
from collections import OrderedDict, deque

from PySide6.QtCore import QPoint, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QMouseEvent, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QApplication, QWidget

from character import rig as R
from character.renderer import BofrotRenderer
from character.rig import Pose

# Canvas around the character, in design units.
# Height leaves room for a full stretch (+14%) at the top of a 38-unit hop.
CANVAS_W, CANVAS_H = 300.0, 330.0
GROUND_X, GROUND_Y = 150.0, 310.0

DRAG_THRESHOLD = 4  # px before a press becomes a drag
THROW_SPEED = 900.0  # px/s: let go faster than this and he's thrown (v2)
FRAME_CACHE_SIZE = 40  # breathing poses kept as ready-made images (32 per breath)


class PetWindow(QWidget):
    context_menu_requested = Signal(QPoint)
    pressed = Signal()
    clicked = Signal()       # a single click (waits out the double-click time)
    double_clicked = Signal()
    drag_started = Signal()
    moved = Signal(QPoint)  # new feet anchor, emitted when a drag ends
    thrown = Signal(float, float)  # v2: let go while moving fast: release velocity (px/s)
    geometry_moved = Signal()  # any move (drags included), for things that follow him
    hovered = Signal(bool)     # the mouse came in (True) or left (False)

    def __init__(self, size_px: int, pose: Pose | None = None, renderer: BofrotRenderer | None = None,
                 preload: bool = True) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool              # no taskbar button
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Bofrot")

        self.renderer = renderer or BofrotRenderer()
        if preload:
            self.renderer.preload()
        self.pose = pose or Pose()  # shared with the Animator, which mutates it
        self._scale = 1.0
        self._press_global: QPoint | None = None
        self._press_offset = QPoint()
        self._dragging = False
        self._trail: deque = deque(maxlen=12)   # (time, global pos) while dragging, for throwing
        self._cache_key: tuple | None = None
        self.effects = None                 # EffectLayer, set by the app
        self.clock = lambda: 0.0            # animation clock, set by the app
        self._frames: OrderedDict[tuple, QPixmap] = OrderedDict()
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.timeout.connect(self.clicked.emit)

        self.set_size(size_px)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    # ----- geometry -------------------------------------------------------
    @property
    def scale(self) -> float:
        """Screen pixels per design unit."""
        return self._scale

    def set_size(self, size_px: int) -> None:
        anchor = self.anchor() if self.isVisible() else None
        self._scale = size_px / R.CHAR_HEIGHT
        self._frames.clear()
        self.setFixedSize(round(CANVAS_W * self._scale), round(CANVAS_H * self._scale))
        if anchor is not None:
            self.move_anchor_to(anchor)
        self.update()

    def anchor(self) -> QPoint:
        """Screen position of the point between Bofrot's feet."""
        return self.pos() + QPoint(round(GROUND_X * self._scale), round(GROUND_Y * self._scale))

    def move_anchor_to(self, anchor: QPoint) -> None:
        self.move(anchor - QPoint(round(GROUND_X * self._scale), round(GROUND_Y * self._scale)))

    def head_top(self, grow: float = 1.0) -> QPoint:
        """Screen point just above his head, for the speech bubble's tail."""
        a = self.anchor()
        s = self._scale * grow
        return QPoint(a.x() + round(R.FACE_X * s), a.y() - round((R.CHAR_HEIGHT + 4) * s))

    def moveEvent(self, e) -> None:
        super().moveEvent(e)
        self.geometry_moved.emit()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self.geometry_moved.emit()

    def clamp_anchor(self, anchor: QPoint) -> QPoint:
        """Keep Bofrot fully on a screen's work area (above the taskbar)."""
        screen = QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        half_w = round(115 * self._scale)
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
    def show_frame(self, cache_key: tuple | None) -> None:
        """Repaint. A non-None key names a repeatable body pose that can be cached."""
        self._cache_key = cache_key
        self.update()

    def _render_frame(self) -> QPixmap:
        dpr = self.devicePixelRatioF()
        pm = QPixmap(round(self.width() * dpr), round(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setTransform(self._char_transform())
        self.renderer.paint_base(p, self.pose)
        p.end()
        return pm

    def paintEvent(self, _event) -> None:
        key = self._cache_key
        # Clip frames change almost every tick: one image each, nothing to reuse.
        if key is None or self.pose.frame or self.pose.sprite.startswith("anim:"):
            p = QPainter(self)
            p.setTransform(self._char_transform())
            self.renderer.paint(p, self.pose, self.effects, self.clock())
            p.end()
            return
        key = (key, self.devicePixelRatioF())
        pm = self._frames.get(key)
        if pm is None:
            pm = self._render_frame()
            self._frames[key] = pm
            if len(self._frames) > FRAME_CACHE_SIZE:
                self._frames.popitem(last=False)
        else:
            self._frames.move_to_end(key)
        p = QPainter(self)
        p.drawPixmap(0, 0, pm)
        p.setTransform(self._char_transform())
        self.renderer.paint_live(p, self.pose, self.effects, self.clock())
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
            self.pressed.emit()
        elif e.button() == Qt.MouseButton.RightButton:
            self.context_menu_requested.emit(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        if self._press_global is None:
            return
        g = e.globalPosition().toPoint()
        if not self._dragging and (g - self._press_global).manhattanLength() >= DRAG_THRESHOLD:
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.drag_started.emit()
        if self._dragging:
            self.move(g - self._press_offset)
            self._trail.append((time.monotonic(), g))

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        if e.button() != Qt.MouseButton.LeftButton or self._press_global is None:
            return
        if self._dragging:
            v = self._release_velocity()
            if v is not None and (v[0] ** 2 + v[1] ** 2) ** 0.5 >= THROW_SPEED:
                self.thrown.emit(*v)                     # v2: flung: he flies
            else:
                self.move_anchor_to(self.clamp_anchor(self.anchor()))
                self.moved.emit(self.anchor())
            self._trail.clear()
        else:
            self._click_timer.start(QApplication.doubleClickInterval())
        self._press_global = None
        self._dragging = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def _release_velocity(self) -> tuple[float, float] | None:
        """How fast the pointer was moving over the last ~0.1 s of the drag."""
        now = time.monotonic()
        recent = [(t, p) for t, p in self._trail if now - t <= 0.1]
        if len(recent) < 2 or now - recent[-1][0] > 0.05:
            return None                                  # it had stopped before you let go
        (t0, p0), (t1, p1) = recent[0], recent[-1]
        if t1 - t0 < 0.01:
            return None
        return (p1.x() - p0.x()) / (t1 - t0), (p1.y() - p0.y()) / (t1 - t0)

    def enterEvent(self, _e) -> None:
        self.hovered.emit(True)

    def leaveEvent(self, _e) -> None:
        self.hovered.emit(False)

    def mouseDoubleClickEvent(self, e: QMouseEvent) -> None:
        if e.button() != Qt.MouseButton.LeftButton or not self.hit(e.position()):
            e.ignore()
            return
        self._click_timer.stop()
        self._press_global = None
        self.double_clicked.emit()
