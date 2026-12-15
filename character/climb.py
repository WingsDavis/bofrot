"""v2: climbing the screen edges and hanging from the top.

He walks to the left or right edge of the screen, presses up against it
and climbs, a step at a time. Sometimes he stops partway, clings on and
slides back down. Sometimes he goes all the way up, grabs the top edge with
one arm and hangs there, swinging and shuffling along hand over hand, then
lets go and drops back to the floor.
"""
from __future__ import annotations

import math
import random
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtGui import QGuiApplication

from brain.lines import pick
from character.tween import Timeline
from ui.pet_window import GROUND_Y

if TYPE_CHECKING:
    from app import BofrotApp

GAP = (8 * 60, 16 * 60)          # s between climbs
STEP_UP = 30                     # design units per climbing step
STEP_TIME = 0.42                 # s per step
GRAVITY = 2400.0                 # logical px/s² falling
SLIDE_SPEED = 260.0              # logical px/s sliding down a wall
TICK_MS = 16
TO_TOP = 0.6                     # chance he climbs all the way and hangs from the top


class Climber:
    def __init__(self, app: "BofrotApp") -> None:
        self.app = app
        self.a = app.animator
        self.rng = random.Random()
        self.next_at = time.monotonic() + self.rng.uniform(*GAP)
        self.state = ""                  # "", "climbing", "clinging", "hanging", "falling", "sliding"
        self._going = False              # walking over to the wall first
        self._side = 1
        self._floor = 0
        self._top_y = 0
        self._stop_y = 0
        self._x = 0.0
        self._y = 0.0
        self._vy = 0.0
        self._t0 = 0.0
        self._last = 0.0
        self._from_y = 0.0
        self._shuffles = 0
        self._shuffle_t0: float | None = None
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)

    @property
    def enabled(self) -> bool:
        return bool(self.app.settings.get("climb"))

    @property
    def active(self) -> bool:
        return bool(self.state) or self._going

    @property
    def off_floor(self) -> bool:
        return bool(self.state)

    def _area(self):
        screen = QGuiApplication.screenAt(self.app.pet.anchor()) or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    # ----- starting --------------------------------------------------------------------------
    def start(self, to_top: bool | None = None) -> bool:
        self.next_at = time.monotonic() + self.rng.uniform(*GAP)
        if self.active:
            return False
        pet, area = self.app.pet, self._area()
        a, s = pet.anchor(), pet.scale
        self._side = 1 if a.x() > area.center().x() else -1          # the nearer wall
        self._floor = a.y()
        self._top_y = area.top() + round(GROUND_Y * s) - 2            # his hand at the top edge
        to_top = self.rng.random() < TO_TOP if to_top is None else to_top
        if to_top:
            self._stop_y = self._top_y
        else:
            self._stop_y = round(self._floor - (self._floor - self._top_y) * self.rng.uniform(0.3, 0.65))
        self._going = True
        self.app.bubble.hide_now()
        wall_x = area.right() if self._side > 0 else area.left()
        self.app.walker.go_to(wall_x - self._side * 200, then=self._at_wall)
        return True

    def _at_wall(self) -> None:
        if not self._going:
            return
        self._going = False
        pet, area, s = self.app.pet, self._area(), self.app.pet.scale
        wall_x = area.right() if self._side > 0 else area.left()
        self._x = wall_x - self._side * 62 * s                         # pressed right up against it
        self._y = float(pet.anchor().y())
        pet.move_anchor_to(QPoint(round(self._x), round(self._y)))
        self.a.set_facing(self._side)
        self.a.express("excited", hold=0.8)
        self.a.effects.add("climb_arms", self.a.now())
        tl = Timeline()                                  # lean into the wall the whole way up
        tl.curve("lean", 0.0, 0.3, lambda u: self._side * 7 * u)
        tl.curve("lean", 0.3, 60.0, lambda u: self._side * 7)
        self.a.play(tl)
        self.state = "climbing"
        self._next_step()

    # ----- climbing ---------------------------------------------------------------------------
    def _next_step(self) -> None:
        if self.state != "climbing":
            return
        s = self.app.pet.scale
        self._from_y = self._y
        self._to_y = max(self._stop_y, self._y - STEP_UP * s)
        self._t0 = time.monotonic()
        self.a.squash.kick(1.4)
        self._timer.start(TICK_MS)

    def _stop_climbing_pose(self) -> None:
        self.a.effects.drop("climb_arms", self.a.now())
        self.a.player.stop_all()                         # stop leaning into the wall

    def _reached(self) -> None:
        self._stop_climbing_pose()
        if self._stop_y <= self._top_y + 1:
            self._hang()
        else:
            self.state = "clinging"
            self.a.express("smug", hold=2.4)
            if self.rng.random() < 0.6:
                self.app.say(self._line("climb_cling"), None, hold=2.0)
            QTimer.singleShot(2600, self._slide_down)

    def _hang(self) -> None:
        self.state = "hanging"
        self.a.set_facing(-self._side)                                 # turn round to face the room
        self.a.effects.add("hang_arm", self.a.now())
        self.a.express("excited", hold=1.5)
        self._shuffles = self.rng.randint(2, 4)
        self._t0 = time.monotonic()
        self._shuffle_t0 = None
        self._timer.start(TICK_MS)
        self.app.say(self._line("climb_hang"), None, hold=2.5)
        QTimer.singleShot(1800, self._shuffle)

    def _shuffle(self) -> None:
        """Hand over hand along the top edge, away from the wall."""
        if self.state != "hanging":
            return
        if self._shuffles <= 0:
            self._let_go()
            return
        self._shuffles -= 1
        s = self.app.pet.scale
        self._shuffle_from = self._x
        self._shuffle_to = self._x - self._side * 55 * s
        self._shuffle_t0 = time.monotonic()
        QTimer.singleShot(900, self._shuffle)

    def _let_go(self) -> None:
        if self.state != "hanging":
            return
        self.a.effects.drop("hang_arm", self.a.now())
        self.state = "falling"
        self._vy = 0.0
        self._last = time.monotonic()
        self.a.express("surprised", hold=1.2)

    def _slide_down(self) -> None:
        if self.state != "clinging":
            return
        self.state = "sliding"
        self._last = time.monotonic()
        self.a.express("excited", hold=3.0)
        self._timer.start(TICK_MS)

    # ----- the clock -----------------------------------------------------------------------------
    def _tick(self) -> None:
        pet, now = self.app.pet, time.monotonic()
        if self.state == "climbing":
            u = min(1.0, (now - self._t0) / STEP_TIME)
            e = 1 - (1 - u) ** 2
            self._y = self._from_y + (self._to_y - self._from_y) * e
            wobble = math.sin(u * math.pi) * 3 * self.app.pet.scale
            pet.move_anchor_to(QPoint(round(self._x - self._side * wobble), round(self._y)))
            if u >= 1.0:
                self._timer.stop()
                if self._y <= self._stop_y + 0.5:
                    self._reached()
                else:
                    QTimer.singleShot(60, self._next_step)
            return
        if self.state == "hanging":
            if self._shuffle_t0 is not None:
                u = min(1.0, (now - self._shuffle_t0) / 0.6)
                self._x = self._shuffle_from + (self._shuffle_to - self._shuffle_from) * (u * u * (3 - 2 * u))
                if u >= 1.0:
                    self._shuffle_t0 = None
            sway = math.sin((now - self._t0) * 2.6) * 7 * self.app.pet.scale
            pet.move_anchor_to(QPoint(round(self._x + sway), round(self._top_y)))
            return
        if self.state in ("falling", "sliding"):
            dt = min(0.05, now - self._last)
            self._last = now
            if self.state == "falling":
                self._vy += GRAVITY * dt
            else:
                self._vy = SLIDE_SPEED
            self._y += self._vy * dt
            if self._y >= self._floor:
                self._land()
            else:
                pet.move_anchor_to(QPoint(round(self._x), round(self._y)))

    def _land(self) -> None:
        hard = self.state == "falling"
        self._timer.stop()
        self.state = ""
        pet = self.app.pet
        pet.move_anchor_to(pet.clamp_anchor(QPoint(round(self._x), self._floor)))
        self.a.set_facing(1)
        self.a.squish(1.6 if hard else 0.9)
        self.a.express("celebrating" if hard else "happy", hold=2.0)
        a = pet.anchor()
        self.app.settings.set("position", [a.x(), a.y()])
        QTimer.singleShot(400, lambda: self.app.say(self._line("climb_land"), None, hold=2.5))

    def cancel(self) -> None:
        """Picked up, hidden or closed: stop climbing at once."""
        self._going = False
        if not self.state:
            return
        self._timer.stop()
        self.a.effects.drop("hang_arm", self.a.now())
        self._stop_climbing_pose()
        self.state = ""
        self.a.set_facing(1)

    def floor(self) -> QPoint:
        a = self.app.pet.anchor()
        return QPoint(a.x(), self._floor or a.y())

    def _line(self, key: str) -> str:
        return pick(key, self.app.settings.get("mode"), name=self.app.memory.name or "friend")
