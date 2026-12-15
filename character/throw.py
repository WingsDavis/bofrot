"""v2: throwing him. Fling him while dragging and he flies off with real-ish physics:
gravity, bouncing off the sides and top of the screen and bouncing along the floor
until he settles, tilting with his speed. Thrown hard, he lands dizzy.

`Flight` is the pure physics (testable); `Thrower` runs it on a timer.
"""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QTimer

from brain.lines import pick

if TYPE_CHECKING:
    from app import BofrotApp

THROW_SPEED = 900.0            # px/s: a release faster than this is a throw
GRAVITY = 2600.0               # px/s²
WALL_BOUNCE = 0.62             # speed kept bouncing off a side or the top
FLOOR_BOUNCE = 0.48            # speed kept bouncing off the floor
FRICTION = 0.80                # sideways speed kept on each floor bounce
MAX_SPEED = 4200.0
DIZZY_SPEED = 2200.0           # thrown at least this hard: lands dizzy
TICK_MS = 16


@dataclass
class Box:
    left: float
    right: float
    top: float
    floor: float


class Flight:
    """A point (his feet) flying inside `box`."""

    def __init__(self, x: float, y: float, vx: float, vy: float, box: Box) -> None:
        speed = math.hypot(vx, vy)
        if speed > MAX_SPEED:
            vx, vy = vx * MAX_SPEED / speed, vy * MAX_SPEED / speed
        self.x, self.y, self.vx, self.vy, self.box = x, y, vx, vy, box
        self.bounces = 0
        self.done = False

    def step(self, dt: float) -> list[str]:
        """Advance; returns what it hit this step ("wall", "ceiling", "floor")."""
        hits: list[str] = []
        if self.done:
            return hits
        b = self.box
        self.vy += GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.x < b.left:
            self.x, self.vx = b.left, abs(self.vx) * WALL_BOUNCE
            hits.append("wall")
        elif self.x > b.right:
            self.x, self.vx = b.right, -abs(self.vx) * WALL_BOUNCE
            hits.append("wall")
        if self.y < b.top:
            self.y, self.vy = b.top, abs(self.vy) * WALL_BOUNCE
            hits.append("ceiling")
        if self.y >= b.floor:
            self.y = b.floor
            if self.vy > 0:
                hits.append("floor")
                self.bounces += 1
                self.vy = -self.vy * FLOOR_BOUNCE
                self.vx *= FRICTION
                if abs(self.vy) < 220:                  # too slow to bounce again: landed
                    self.vy = 0.0
                    if abs(self.vx) < 60 or self.bounces > 8:
                        self.done = True
                    else:
                        self.vx *= 0.6                  # a little skid
        return hits


class Thrower:
    def __init__(self, app: "BofrotApp") -> None:
        self.app = app
        self.a = app.animator
        self.rng = random.Random()
        self.flight: Flight | None = None
        self._peak = 0.0
        self._last = 0.0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)

    @property
    def active(self) -> bool:
        return self.flight is not None

    def throw(self, vx: float, vy: float) -> None:
        pet = self.app.pet
        a, s = pet.anchor(), pet.scale
        from PySide6.QtGui import QGuiApplication
        area = (QGuiApplication.screenAt(a) or QGuiApplication.primaryScreen()).availableGeometry()
        box = Box(area.left() + 115 * s, area.right() - 115 * s, area.top() + 225 * s, area.bottom() - 2)
        self.flight = Flight(a.x(), a.y(), vx, vy, box)
        self._peak = math.hypot(vx, vy)
        self._last = time.monotonic()
        self.a.express("surprised", hold=30.0)
        if self._peak > 1400:
            self.app.say(self._line("throw_wheee"), None, hold=1.2, speak=False)
        self._timer.start(TICK_MS)

    def _tick(self) -> None:
        f = self.flight
        if f is None:
            self._timer.stop()
            return
        now = time.monotonic()
        dt = min(0.033, now - self._last)
        self._last = now
        for hit in f.step(dt):
            if hit in ("wall", "ceiling"):
                self.a.squish(0.9)
                self.a.antenna.kick(160 * self.rng.choice((-1, 1)))
            elif hit == "floor":
                self.a.squish(min(1.8, 0.5 + abs(f.vy) / 900))
        # Tilt with the sideways speed while airborne (a full spin would leave his window).
        self.a.throw_lean = max(-35.0, min(35.0, f.vx / 60.0)) if f.y < f.box.floor - 1 else 0.0
        self.app.pet.move_anchor_to(QPoint(round(f.x), round(f.y)))
        if f.done:
            self._land()

    def _land(self) -> None:
        self._timer.stop()
        self.flight = None
        self.a.throw_lean = 0.0
        pet = self.app.pet
        pet.move_anchor_to(pet.clamp_anchor(pet.anchor()))
        a = pet.anchor()
        self.app.settings.set("position", [a.x(), a.y()])
        self.app.diary.note("thrown")
        if self._peak >= DIZZY_SPEED:
            self.a.express("dizzy", hold=2.6)
            self.app.life.mood_event("dizzy")
            QTimer.singleShot(2700, lambda: self.app.say(self._line("throw_dizzy"), "grumpy", hold=2.5))
        else:
            self.a.express("celebrating", hold=1.6)
            QTimer.singleShot(500, lambda: self.app.say(self._line("throw_land"), None, hold=2.5))

    def cancel(self) -> None:
        """Caught mid-air (grabbed again), hidden or closed."""
        if self.flight is None:
            return
        self._timer.stop()
        self.flight = None
        self.a.throw_lean = 0.0
        self.a.express(self.app.animator.base_expression)

    def _line(self, key: str) -> str:
        return pick(key, self.app.settings.get("mode"), name=self.app.memory.name or "friend")
