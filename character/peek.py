"""v2: hiding behind a window and peeking out from its edge.

He can't really go behind another program's window (his own is always on
top), so he fakes it: the part of him that overlaps the window is masked
away. He tucks himself in behind its left or right edge, then peeks out a
few times, looking around, before coming back out. Click him while he's
peeking and he's been spotted. If the window moves or closes, he gives up.

Only the window's position is read, nothing about what's in it.
"""
from __future__ import annotations

import random
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QRect, QTimer
from PySide6.QtGui import QGuiApplication, QRegion

from brain.lines import pick
from features import windows as W

if TYPE_CHECKING:
    from app import BofrotApp

GAP = (5 * 60, 11 * 60)          # s between peekaboo sessions
PEEKS = (2, 4)                   # how many times he peeks out
SLIDE = 0.45                     # s to slide out or back in
LOOK = (1.2, 2.2)                # s he stays peeking out
TUCKED = (1.2, 2.8)              # s hidden between peeks
TICK_MS = 16


class Peeker:
    def __init__(self, app: "BofrotApp") -> None:
        self.app = app
        self.a = app.animator
        self.rng = random.Random()
        self.next_at = time.monotonic() + self.rng.uniform(*GAP)
        self.state = ""                  # "", "in", "out", "sliding"
        self.hwnd: int | None = None
        self._box = None
        self._edge = 0                   # the window edge's x (logical px)
        self._side = -1                  # -1: he peeks out to the left, 1: to the right
        self._home = QPoint()
        self._hidden_x = 0
        self._peek_x = 0
        self._y = 0
        self._peeks_left = 0
        self._slide_from = self._slide_to = 0
        self._slide_t0 = 0.0
        self._then = None
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._watch = QTimer()
        self._watch.timeout.connect(self._check_window)

    @property
    def enabled(self) -> bool:
        return bool(self.app.settings.get("peek"))

    @property
    def active(self) -> bool:
        return bool(self.state)

    # ----- finding a spot -------------------------------------------------------------------
    def _dpr(self) -> float:
        screen = QGuiApplication.screenAt(self.app.pet.anchor()) or QGuiApplication.primaryScreen()
        return screen.devicePixelRatio() or 1.0

    def _window_rect(self, box) -> QRect:
        d = self._dpr()
        return QRect(round(box[0] / d), round(box[1] / d), round((box[2] - box[0]) / d), round((box[3] - box[1]) / d))

    def spot(self):
        """(hwnd, box, edge x, side, feet y) for the window you're in, or None."""
        hwnd = W.front_window()
        if not hwnd or not W.window_ok(hwnd) or W.is_maximised(hwnd):
            return None
        box = W.window_box(hwnd)
        if box is None:
            return None
        r = self._window_rect(box)
        pet = self.app.pet
        s = pet.scale
        area = (QGuiApplication.screenAt(r.center()) or QGuiApplication.primaryScreen()).availableGeometry()
        height = round(225 * s)
        if r.height() < height + 20 or r.width() < round(260 * s):
            return None                                  # too small to hide behind
        room_left = r.left() - area.left()
        room_right = area.right() - r.right()
        sides = [side for side, room in ((-1, room_left), (1, room_right)) if room > 90 * s]
        if not sides:
            return None
        side = self.rng.choice(sides)
        edge = r.left() if side < 0 else r.right()
        feet = min(r.bottom() - 12, area.bottom() - 2)
        if feet - height < area.top():
            return None
        return hwnd, box, edge, side, feet

    # ----- the show ---------------------------------------------------------------------------
    def start(self) -> bool:
        self.next_at = time.monotonic() + self.rng.uniform(*GAP)
        found = self.spot()
        if found is None or self.app.climber.active:
            return False
        self.hwnd, self._box, self._edge, self._side, self._y = found
        s = self.app.pet.scale
        self._home = self.app.pet.anchor()
        self._hidden_x = self._edge - self._side * round(95 * s)     # all of him behind the window
        self._peek_x = self._edge + self._side * round(28 * s)       # head and an arm poking out
        self.app.walker.stop(face_front=False)
        self.app.bubble.hide_now()
        self._peeks_left = self.rng.randint(*PEEKS)
        self.state = "in"
        # Poof over to the hiding place: shrink away, move, mask, grow back (unseen).
        self.a.set_grow(0.05)
        QTimer.singleShot(260, self._tuck_in)
        return True

    def _tuck_in(self) -> None:
        if not self.active:
            return
        self.app.pet.move_anchor_to(QPoint(self._hidden_x, self._y))
        self._apply_mask()
        self.a.set_grow(1.0)
        self.a.set_facing(self._side)
        self._watch.start(200)
        QTimer.singleShot(int(self.rng.uniform(*TUCKED) * 1000), self._peek_out)

    def _peek_out(self) -> None:
        if self.state != "in":
            return
        self._slide(self._peek_x, "out", self._looking)

    def _looking(self) -> None:
        self.state = "out"
        self.a.express(self.rng.choice(["surprised", "smug", "neutral", "excited"]), hold=1.4)
        if self.rng.random() < 0.35 and not self.app.bubble.isVisible():
            self.app.say(self._line("peek_boo"), None, hold=1.2, speak=False)
        QTimer.singleShot(int(self.rng.uniform(*LOOK) * 1000), self._duck)

    def _duck(self) -> None:
        if self.state != "out":
            return
        self._peeks_left -= 1
        if self._peeks_left <= 0:
            self.finish()
            return
        self._slide(self._hidden_x, "in",
                    lambda: QTimer.singleShot(int(self.rng.uniform(*TUCKED) * 1000), self._peek_out))

    def _slide(self, to_x: int, state_after: str, then) -> None:
        self.state = "sliding"
        self._slide_from, self._slide_to = self.app.pet.anchor().x(), to_x
        self._slide_t0 = time.monotonic()
        self._after = state_after
        self._then = then
        self._timer.start(TICK_MS)

    def _tick(self) -> None:
        u = min(1.0, (time.monotonic() - self._slide_t0) / SLIDE)
        e = u * u * (3 - 2 * u)
        x = round(self._slide_from + (self._slide_to - self._slide_from) * e)
        self.app.pet.move_anchor_to(QPoint(x, self._y))
        self._apply_mask()
        if u >= 1.0:
            self._timer.stop()
            self.state = self._after
            then, self._then = self._then, None
            if then:
                then()

    def _apply_mask(self) -> None:
        pet = self.app.pet
        if self._box is None:
            pet.clearMask()
            return
        r = self._window_rect(self._box).translated(-pet.pos())
        visible = QRegion(pet.rect()).subtracted(QRegion(r))
        if visible.isEmpty():
            visible = QRegion(0, 0, 1, 1)                # an empty mask would mean "no mask"
        pet.setMask(visible)

    def _check_window(self) -> None:
        if not self.hwnd or not W.window_ok(self.hwnd) or W.is_maximised(self.hwnd):
            self.finish(quiet=True)
            return
        box = W.window_box(self.hwnd)
        if box is None or any(abs(a - b) > 3 for a, b in zip(box, self._box)):
            self.finish(quiet=True)

    # ----- ending ------------------------------------------------------------------------------
    def spotted(self) -> None:
        """You clicked him while he was peeking."""
        if not self.active:
            return
        self.finish(line="peek_spotted", expression="celebrating")

    def finish(self, quiet: bool = False, line: str = "peek_done", expression: str = "smug") -> None:
        """Come out from behind the window and go back to where he was."""
        if not self.active:
            return
        self._timer.stop()
        self._watch.stop()
        self.state = ""
        self.a.set_grow(0.05)

        def back() -> None:
            self.app.pet.clearMask()
            self.app.pet.move_anchor_to(self.app.pet.clamp_anchor(self._home))
            self.a.set_grow(1.0)
            self.a.set_facing(1)
            if not quiet:
                self.app.say(self._line(line), expression, hold=2.5)
        QTimer.singleShot(260, back)

    def cancel(self) -> None:
        """Dragged, hidden or closed: stop at once, unmasked, where he is."""
        if not self.active:
            return
        self._timer.stop()
        self._watch.stop()
        self.state = ""
        self.app.pet.clearMask()
        self.a.set_grow(1.0)
        self.app.pet.move_anchor_to(self.app.pet.clamp_anchor(self._home))

    def _line(self, key: str) -> str:
        return pick(key, self.app.settings.get("mode"), name=self.app.memory.name or "friend")
