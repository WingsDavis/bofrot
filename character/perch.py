"""v2: perching on windows.

Every few minutes (if there's room) he jumps up onto the title bar of the
window you're using and sits there. If the window moves, is minimised or
closes, he falls off: tumbles down to the floor, lands dizzy and complains.
After a couple of minutes he hops back down by himself.

Windows reports window positions in physical pixels; Qt works in scaled
("logical") ones, so positions are divided by the screen's scale factor.
Only the window's position is read; nothing about what's in it.
"""
from __future__ import annotations

import random
import time
from typing import TYPE_CHECKING, Callable

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtGui import QGuiApplication

from brain.lines import pick
from character import rig as R
from features import windows as W

if TYPE_CHECKING:
    from app import BofrotApp

GAP = (3 * 60, 8 * 60)           # s between perching trips
STAY = (70, 200)                 # s he sits up there
JUMP_TIME = 0.75                 # s for a jump up or down
GRAVITY = 2400.0                 # logical px/s² when falling
POLL_MS = 150                    # how often he checks his window while perched
CAPTION_BUTTONS = 150            # logical px at the right of a title bar (minimise, maximise, close)


class Percher:
    def __init__(self, app: "BofrotApp") -> None:
        self.app = app
        self.a = app.animator
        self.rng = random.Random()
        self.state = ""                     # "", "jumping", "perched", "falling", "hopping"
        self.next_at = time.monotonic() + self.rng.uniform(*GAP)
        self.hwnd: int | None = None
        self._box: tuple[int, int, int, int] | None = None
        self._offset = 0.0                  # his x relative to the window's left edge (logical px)
        self._floor_y = 0
        self._leave_at = 0.0
        self._from = QPoint()
        self._to = QPoint()
        self._t0 = 0.0
        self._vy = 0.0
        self._then: Callable[[], None] | None = None
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)

    # ----- state -----------------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return bool(self.app.settings.get("perch"))

    @property
    def active(self) -> bool:
        return bool(self.state)

    @property
    def perched(self) -> bool:
        return self.state == "perched"

    @property
    def moving(self) -> bool:
        return self.state in ("jumping", "falling", "hopping")

    def _dpr(self) -> float:
        screen = QGuiApplication.screenAt(self.app.pet.anchor()) or QGuiApplication.primaryScreen()
        return screen.devicePixelRatio() or 1.0

    def _area(self):
        screen = QGuiApplication.screenAt(self.app.pet.anchor()) or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _logical_box(self, box) -> tuple[float, float, float, float]:
        d = self._dpr()
        return box[0] / d, box[1] / d, box[2] / d, box[3] / d

    # ----- getting up ----------------------------------------------------------------------
    def spot(self) -> tuple[int, tuple, QPoint] | None:
        """Where he'd sit on the window you're in, or None if there's no good spot."""
        hwnd = W.front_window()
        if not hwnd or not W.window_ok(hwnd) or W.is_maximised(hwnd):
            return None
        box = W.window_box(hwnd)
        if box is None:
            return None
        left, top, right, _bottom = self._logical_box(box)
        pet, area = self.app.pet, self._area()
        height = R.CHAR_HEIGHT * pet.scale
        half = 60 * pet.scale
        usable_right = right - CAPTION_BUTTONS - half
        if top - height < area.top() + 4 or usable_right - (left + half) < 40 or top > area.bottom() - 40:
            return None                                       # no room above it, or too narrow
        x = self.rng.uniform(left + half, usable_right)
        x = min(max(x, area.left() + half), area.right() - half)
        return hwnd, box, QPoint(round(x), round(top) + 2)

    def start(self) -> bool:
        """Jump up onto the window you're in. False if there's nowhere to sit."""
        self.next_at = time.monotonic() + self.rng.uniform(*GAP)
        found = self.spot()
        if found is None or self.app.peeker.active or self.app.climber.active:
            return False
        self.hwnd, self._box, target = found
        left = self._logical_box(self._box)[0]
        self._offset = target.x() - left
        self._floor_y = self.app.pet.anchor().y()
        self.app.walker.stop(face_front=False)
        self.app.bubble.hide_now()
        self.a.squash.kick(-2.0)                             # crouch...
        self._jump(target, "jumping")
        return True

    def _jump(self, target: QPoint, state: str, then: Callable[[], None] | None = None) -> None:
        self.state = state
        self._from, self._to = self.app.pet.anchor(), target
        self._t0 = time.monotonic()
        self._then = then
        self.a.squash.kick(2.4)                              # ...and spring
        self.a.express("excited", hold=JUMP_TIME + 0.2)
        self._timer.start(16)

    def _landed_up_there(self) -> None:
        self.state = "perched"
        self._leave_at = time.monotonic() + self.rng.uniform(*STAY)
        self.a.squish(1.0)
        self.app.life.refresh_base()                         # sits down (the chill pose)
        self._timer.start(POLL_MS)
        if self.rng.random() < 0.5:
            QTimer.singleShot(700, lambda: self.perched and not self.app.life.busy() and self.app.say(
                pick("perch_up", self.app.settings.get("mode"), name=self.app.memory.name or "friend"),
                hold=2.5))

    # ----- coming down -----------------------------------------------------------------------
    def hop_down(self, then: Callable[[], None] | None = None) -> None:
        if not self.active:
            if then:
                then()
            return
        self._timer.stop()
        a = self.app.pet.anchor()
        self.state = ""
        self.app.life.refresh_base()
        self._jump(QPoint(a.x(), self._floor_y), "hopping", then)

    def fall(self, why: str) -> None:
        """His window moved, closed or was minimised: down he goes."""
        self.app.diary.note("fell")
        self.state = "falling"
        self._vy = -180.0                                    # a little pop first
        self._t0 = self._last = time.monotonic()
        self.app.life.refresh_base()
        self.app.bubble.hide_now()
        self.a.express("surprised", hold=2.0)
        self._fall_why = why
        self._timer.start(16)

    def cancel(self) -> None:
        """Picked up (dragged) or put away: no more perching, no more falling."""
        self._timer.stop()
        was = self.state
        self.state = ""
        self.hwnd = None
        if was:
            self.app.life.refresh_base()

    def floor(self) -> QPoint:
        """Where he'd stand on the floor right now (for saving his place)."""
        a = self.app.pet.anchor()
        return QPoint(a.x(), self._floor_y or a.y())

    # ----- the clock ---------------------------------------------------------------------------
    def _tick(self) -> None:
        if self.state in ("jumping", "hopping"):
            u = min(1.0, (time.monotonic() - self._t0) / JUMP_TIME)
            x = self._from.x() + (self._to.x() - self._from.x()) * u
            peak = max(60.0, abs(self._to.y() - self._from.y()) * 0.35)
            y = self._from.y() + (self._to.y() - self._from.y()) * u - peak * 4 * u * (1 - u)
            self.app.pet.move_anchor_to(QPoint(round(x), round(y)))
            if u >= 1.0:
                self._timer.stop()
                if self.state == "jumping":
                    self._landed_up_there()
                else:
                    self.state = ""
                    self.a.squish(1.2)
                    self.app.life.refresh_base()
                    self._save()
                    then, self._then = self._then, None
                    if then:
                        then()
            return
        if self.state == "falling":
            now = time.monotonic()
            dt = min(0.05, now - self._last)
            self._last = now
            self._vy += GRAVITY * dt
            a = self.app.pet.anchor()
            y = a.y() + self._vy * dt
            if y >= self._floor_y:
                self._timer.stop()
                self.state = ""
                self.app.pet.move_anchor_to(QPoint(a.x(), self._floor_y))
                self.a.squish(1.8)
                self.a.express("dizzy", hold=2.2)
                self.app.life.refresh_base()
                self._save()
                self.app.life.mood_event("dizzy")
                key = "perch_fall_gone" if self._fall_why == "gone" else "perch_fall_moved"
                QTimer.singleShot(2300, lambda: self.app.say(
                    pick(key, self.app.settings.get("mode"), name=self.app.memory.name or "friend"),
                    "grumpy", hold=2.5))
            else:
                self.app.pet.move_anchor_to(QPoint(a.x(), round(y)))
            return
        if self.state == "perched":
            self._check_window()

    def _check_window(self) -> None:
        hwnd = self.hwnd
        if not hwnd or not W.window_ok(hwnd):
            self.fall("gone")
            return
        box = W.window_box(hwnd)
        if box is None:
            self.fall("gone")
            return
        if W.is_maximised(hwnd) or any(abs(a - b) > 3 for a, b in zip(box, self._box)):
            self.fall("moved")
            return
        if time.monotonic() >= self._leave_at and not self.app.life.busy():
            self.hop_down()

    def _save(self) -> None:
        a = self.app.pet.anchor()
        self.app.settings.set("position", [a.x(), a.y()])
