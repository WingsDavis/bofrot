"""Stage 13: Bofrot walks along the floor and plays around.

Every so often (more often when he's happy) he gets up and does something:

  stroll     walk somewhere along the floor, then turn back to face you
  edge       walk to the edge of the screen, peek around, come back a bit
  hop        bounce along in a few hops
  trip       stroll, trip over nothing (dizzy), shake it off, carry on
  hi         walk over to under your mouse pointer and wave
  zoomies    run to one side, turn, run back, hop (only when he's very happy)
  moonwalk   glide backwards, looking pleased with himself
  wander     most of the time: an outing he makes up as he goes

The "floor" is the line he's standing on: normally the bottom of the screen
(above the taskbar). If you've put him somewhere else he walks along there.

A routine is a list of steps run one after another on a 30 fps timer that
only runs while he's walking. Anything that needs him (a bubble, the chat
box, a click, a drag, listening, a reminder, focus time) stops him on the
spot. The walk frames come from the animation sheet (walk1-3).
"""
from __future__ import annotations

import math
import random
import time
from typing import TYPE_CHECKING, Callable

from PySide6.QtCore import QObject, QPoint, QTimer
from PySide6.QtGui import QCursor, QGuiApplication

from character import antics, improv

if TYPE_CHECKING:
    from app import BofrotApp

TICK_MS = 33
SPEED = 125.0                       # design units per second (just over half his height)
STEP_TIME = 0.15                    # s per walk frame
CYCLE = ("walk1", "walk2", "walk1", "walk3")   # contact, step, contact, other step
ART_FACES = 1                       # the walk art faces left: unflipped (facing 1) = moving left
BOB = 2.6                           # design units of bounce per step
HOP_TIME = 0.62                     # one hop (Animator.hop) from crouch to landing

# Seconds between outings, and which routines, by mood.
GAPS = {"great": (20, 50), "good": (30, 70), "okay": (40, 95), "low": (75, 150), "grumpy": (90, 180)}
WEIGHTS = {
    "great":  {"stroll": 2, "edge": 1, "hop": 3, "trip": 1, "hi": 2, "zoomies": 3, "moonwalk": 1},
    "good":   {"stroll": 3, "edge": 2, "hop": 2, "trip": 1, "hi": 2, "zoomies": 1, "moonwalk": 1},
    "okay":   {"stroll": 4, "edge": 2, "hop": 1, "trip": 1, "hi": 1},
    "low":    {"stroll": 3, "edge": 1},
    "grumpy": {"stroll": 1},
}
MAKE_IT_UP = 0.65                   # how often he invents an outing instead of doing a known one
MOOD_SPEED = {"great": 1.15, "good": 1.0, "okay": 0.95, "low": 0.75, "grumpy": 0.7}


def pick(level: str, rng: random.Random, last: str | None = None) -> str:
    weights = dict(WEIGHTS.get(level, WEIGHTS["okay"]))
    if last in weights and len(weights) > 1:
        weights[last] = max(0, weights[last] - 1)       # less likely twice in a row
    names = [n for n, w in weights.items() if w > 0]
    return rng.choices(names, [weights[n] for n in names])[0]


class Walker(QObject):
    def __init__(self, app: "BofrotApp") -> None:
        super().__init__()
        self.app = app
        self.a = app.animator
        self.rng = random.Random()
        self.steps: list[tuple] = []
        self.current: tuple | None = None
        self.routine = ""
        self._last_routine: str | None = None
        self._step_start = 0.0
        self._from_x = 0.0
        self._x = 0.0                         # exact position (window moves in whole pixels)
        self._walk_t = 0.0
        self._last = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.next_at = time.monotonic() + self.rng.uniform(25, 50)
        self.frozen: Callable[[], bool] | None = None      # while this is true he stands still (sneaking)
        self._asked = False                   # you asked for this: fine even during a call or focus time
        self._chatty = False                  # asked to go: his reply bubble may come along

    # ----- state ---------------------------------------------------------------------
    @property
    def walking(self) -> bool:
        return self._timer.isActive()

    @property
    def enabled(self) -> bool:
        """Walking is on, and he isn't saving power on battery (v2 unplugged mode)."""
        return (bool(self.app.settings.get("walk_around")) and not self.app.power_saving
                and not self.app.percher.active and not self.app.peeker.active
                and not self.app.climber.active)

    @property
    def on_errand(self) -> bool:
        """Doing something you asked for."""
        return self.walking and self._asked

    def schedule(self, level: str) -> None:
        lo, hi = GAPS.get(level, GAPS["okay"])
        # Not clockwork: sometimes twice in a row, sometimes not for ages.
        self.next_at = time.monotonic() + self.rng.uniform(lo, hi) * self.rng.lognormvariate(0, .55)

    def _interrupted(self) -> bool:
        app = self.app
        # Asked to go (typed or said): his answer bubble and the chat box come along.
        bubble = app.bubble.isVisible() and not self._chatty
        chat = app.chat.isVisible() and not self._chatty
        return (not app.pet.isVisible() or bubble or chat
                or app.card.isVisible() or app.ai_pending or app._alerting
                or app.voice.in_conversation or app.voice.busy or self.a._dragging
                or app.life.state != "awake" or (app.quiet and not self._asked) or app.chaos.active
                or app.percher.active or app.peeker.active or app.climber.off_floor
                or app.thrower.active or app.playing or app.friend.active)

    # ----- the floor -------------------------------------------------------------------
    def _limits(self) -> tuple[float, float]:
        pet = self.app.pet
        anchor = pet.anchor()
        screen = QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        half = 115 * pet.scale
        return area.left() + half, area.right() - half

    def _body(self) -> float:
        """His width on screen, in pixels (for distances)."""
        return 150 * self.app.pet.scale

    # ----- starting and stopping --------------------------------------------------------------
    def start(self, routine: str | None = None, chatty: bool = False) -> str:
        """Begin a routine now (a random one for his mood if none is given).
        `chatty`: you asked him to, so the bubble with his answer can come along."""
        if self.walking:
            self.stop()
        self._chatty = self._asked = chatty
        level = self.app.life.mood.level
        self.frozen = None
        if routine is None and self.rng.random() < MAKE_IT_UP:
            routine = "wander"                             # no plan: he makes one up
        routine = routine or pick(level, self.rng, self._last_routine)
        self._last_routine = routine
        self.routine = routine
        speed = MOOD_SPEED.get(level, 1.0)
        self.steps = getattr(self, f"_plan_{routine}")(speed)
        self.current = None
        self._x = float(self.app.pet.anchor().x())
        self._last = time.monotonic()
        self.a.interrupt()
        self._timer.start(TICK_MS)
        self._next_step()
        return routine

    def go_to(self, x: float, then=None, speed: float = 1.25) -> None:
        """Walk to `x` on his floor (whether or not wandering is on), then call `then`."""
        if self.walking:
            self.stop(face_front=False)
        lo, hi = self._limits()
        self._chatty = self._asked = False
        self.frozen = None
        self.routine = "go_to"
        self.steps = [("walk", min(hi, max(lo, x)), speed, False), ("face", 1)]
        if then is not None:
            self.steps.append(("call", then))
        self.current = None
        self._x = float(self.app.pet.anchor().x())
        self._last = time.monotonic()
        self.a.interrupt()
        self._timer.start(TICK_MS)
        self._next_step()

    def run(self, steps: list[tuple], routine: str, asked: bool = True) -> None:
        """Act out a list of steps someone else planned (his bubble can come along)."""
        if self.walking:
            self.stop(face_front=False)
        self._chatty, self._asked, self.frozen = True, asked, None
        self.routine, self.steps, self.current = routine, list(steps), None
        self._x = float(self.app.pet.anchor().x())
        self._last = time.monotonic()
        self.a.interrupt()
        self._timer.start(TICK_MS)
        self._next_step()

    def stop(self, face_front: bool = True) -> None:
        """Stop where he is (something needs him)."""
        if not self.walking:
            return
        self.frozen = None
        self._timer.stop()
        self.steps, self.current, self.routine = [], None, ""
        self.a.end_walk()
        if face_front:
            self.a.set_facing(1)
        self._save()
        self.schedule(self.app.life.mood.level)

    def _finish(self) -> None:
        self.frozen = None
        self._timer.stop()
        self.steps, self.current, self.routine = [], None, ""
        self.a.end_walk()
        self._save()
        self.schedule(self.app.life.mood.level)
        self.app.life.walked()

    def _save(self) -> None:
        a = self.app.pet.anchor()
        self.app.settings.set("position", [a.x(), a.y()])

    # ----- plans (lists of steps) -------------------------------------------------------------
    # ("walk", target_x, speed, backwards) ("hop", target_x) ("pause", s) ("face", dir)
    # ("express", name, hold) ("antic", name) ("trip",) ("call", fn)
    def _spot(self, near: float | None = None, min_d: float = 0.0) -> float:
        lo, hi = self._limits()
        x = self._x if near is None else near
        for _ in range(12):
            t = self.rng.uniform(lo, hi)
            if abs(t - x) >= min_d:
                return t
        return lo if x - lo > hi - x else hi

    def _plan_wander(self, speed: float) -> list[tuple]:
        """Made up on the spot: bits of walking, changes of mind, odd little moments."""
        rng, (lo, hi) = self.rng, self._limits()
        level = self.app.life.mood.level
        traits = self.app.mind.traits
        lively = level in ("great", "good", "okay")
        x, plan = self._x, []

        def improvise() -> None:
            plan.append(("face", 1))
            plan.append(("improv", improv.improvise(traits, level, rng)))

        for _ in range(rng.randint(1, 4 if lively else 2)):
            pace = speed * min(2.4, max(.5, rng.gauss(.7 + .6 * traits["energy"], .3)))
            target = min(hi, max(lo, x + rng.choice((-1, 1)) * rng.uniform(.08, .45) * (hi - lo)))
            if abs(target - x) < self._body() * .6:        # up against a wall: the other way then
                target = min(hi, max(lo, x + (1 if x - lo < hi - x else -1) * rng.uniform(.15, .4) * (hi - lo)))
            roll = rng.random()
            if roll < .22:                                 # sets off... no, the other way
                plan += [("walk", x + (target - x) * rng.uniform(.2, .5), pace, False),
                         ("pause", rng.uniform(.3, 1.0))]
                target = min(hi, max(lo, x - (target - x) * rng.uniform(.4, 1)))
                plan.append(("walk", target, pace * rng.uniform(.8, 1.4), False))
            elif roll < .38 and lively:                    # hops part of the way
                d = 1 if target > x else -1
                for _hop in range(rng.randint(1, 4)):
                    x = min(hi, max(lo, x + d * self._body() * rng.uniform(.35, .7)))
                    plan.append(("hop", x))
                target = x
            elif roll < .5 and lively and traits["mischief"] > .4:    # a dash, then strolls off innocently
                plan += [("walk", x + (target - x) * .7, 2.3 * speed, False), ("pause", .5),
                         ("walk", target, .6 * speed, False)]
            elif roll < .57 and lively:
                plan.append(("walk", target, .7 * speed, True))        # backwards, because why not
            else:
                plan.append(("walk", target, pace, False))
            x = target
            if rng.random() < .55:
                improvise()
            elif rng.random() < .6:
                plan.append(("pause", rng.uniform(.2, 1.8)))
        return plan + [("pause", .2), ("face", 1)]

    def _plan_tour(self, speed: float) -> list[tuple]:
        """The whole width of the screen and back, making the most of it."""
        rng, (lo, hi) = self.rng, self._limits()
        traits, level = self.app.mind.traits, self.app.life.mood.level
        first, second = (lo, hi) if self._x - lo < hi - self._x else (hi, lo)
        plan: list[tuple] = []
        for start, end in ((self._x, first), (first, second), (second, rng.uniform(.3, .7) * (hi - lo) + lo)):
            stops = rng.randint(1, 2) if abs(end - start) > (hi - lo) * .5 else 0
            for i in range(stops):
                at = start + (end - start) * (i + rng.uniform(.4, .7)) / stops
                plan += [("walk", at, speed * rng.uniform(1.0, 2.0), False), ("face", 1),
                         ("improv", improv.improvise(traits, level, rng))]
            plan += [("walk", end, speed * rng.uniform(1.0, 1.8), False), ("face", 1), ("pause", .3)]
        return plan + [("improv", improv.improvise(traits, level, rng)), ("face", 1)]

    def _plan_stroll(self, speed: float) -> list[tuple]:
        lo, hi = self._limits()
        target = self._spot(min_d=min(max(self._body() * 2.5, (hi - lo) * 0.3), (hi - lo) * 0.45))
        return [("walk", target, speed, False), ("pause", 0.4), ("face", 1)]

    def _plan_edge(self, speed: float) -> list[tuple]:
        lo, hi = self._limits()
        edge = lo if self.rng.random() < 0.5 else hi
        back = edge + (1 if edge == lo else -1) * self.rng.uniform(0.15, 0.3) * (hi - lo)
        return [("walk", edge, speed, False), ("pause", 0.3), ("antic", "look_around"),
                ("walk", back, speed, False), ("pause", 0.3), ("face", 1)]

    def _plan_hop(self, speed: float) -> list[tuple]:
        lo, hi = self._limits()
        d = 1 if self.rng.random() < 0.5 else -1
        if (d > 0 and hi - self._x < self._body() * 3) or (d < 0 and self._x - lo < self._body() * 3):
            d = -d
        x, plan = self._x, []
        for _ in range(self.rng.randint(3, 5)):
            x = min(hi, max(lo, x + d * self._body() * 0.55))
            plan.append(("hop", x))
        return plan + [("pause", 0.3), ("express", "content", 1.5), ("face", 1)]

    def _plan_trip(self, speed: float) -> list[tuple]:
        lo, hi = self._limits()
        target = self._spot(min_d=(hi - lo) / 3)
        mid = self._x + (target - self._x) * self.rng.uniform(0.35, 0.6)
        return [("walk", mid, speed, False), ("trip",), ("pause", 0.2),
                ("walk", target, speed * 0.9, False), ("pause", 0.3), ("face", 1)]

    def _plan_hi(self, speed: float) -> list[tuple]:
        lo, hi = self._limits()
        cx = QCursor.pos().x()
        side = 1 if cx < self._x else -1                       # stop just beside the pointer
        target = min(hi, max(lo, cx + side * self._body() * 0.9))
        if abs(target - self._x) < self._body():
            return [("face", 1), ("express", "happy", 2.0), ("pause", 2.2)]
        return [("walk", target, speed * 1.1, False), ("face", 1), ("pause", 0.2),
                ("express", "happy", 2.0), ("pause", 2.2)]

    def _plan_zoomies(self, speed: float) -> list[tuple]:
        lo, hi = self._limits()
        first, second = (lo, hi) if self._x - lo > hi - self._x else (hi, lo)
        back = second + (first - second) * self.rng.uniform(0.3, 0.6)
        return [("express", "excited", 0.8), ("pause", 0.6), ("walk", first, speed * 2.6, False),
                ("pause", 0.25), ("walk", back, speed * 2.6, False), ("hop", back),
                ("face", 1), ("express", "celebrating", 1.6), ("pause", 1.7)]

    def _plan_moonwalk(self, speed: float) -> list[tuple]:
        lo, hi = self._limits()
        d = 1 if hi - self._x > self._x - lo else -1
        target = min(hi, max(lo, self._x + d * self.rng.uniform(0.15, 0.25) * (hi - lo)))
        return [("walk", target, speed * 0.7, True), ("pause", 0.3), ("face", 1),
                ("express", "smug", 1.8), ("pause", 1.9)]

    # ----- running the steps --------------------------------------------------------------------
    def _next_step(self) -> None:
        if not self.steps:
            self._finish()
            return
        step = self.current = self.steps.pop(0)
        self._step_start = time.monotonic()
        self._from_x = self._x
        kind = step[0]
        if kind == "walk":
            _, target, _speed, backwards = step
            moving = 1 if target > self._x else -1
            facing = -moving * ART_FACES if not backwards else moving * ART_FACES
            self.a.set_facing(facing)
            self._walk_t = 0.0
        elif kind == "hop":
            self.a.end_walk()
            moving = 1 if step[1] > self._x else -1
            self.a.set_facing(-moving * ART_FACES)
            self.a.hop(26)
        elif kind == "face":
            self.a.end_walk()
            self.a.set_facing(step[1])
        elif kind == "express":
            self.a.end_walk()
            self.a.express(step[1], hold=step[2])
        elif kind == "antic":
            self.a.end_walk()
            took = antics.ANTICS[step[1]](self.a)
            self.current = ("pause", took)
        elif kind == "improv":
            self.a.end_walk()
            self.current = ("pause", improv.perform(self.a, step[1]))
        elif kind == "trip":
            self.a.end_walk()
            self.a.squish(1.6)
            self.a.express("dizzy", hold=1.5)
            self.current = ("pause", 1.9)
        elif kind == "pause":
            self.a.end_walk()
        elif kind == "call":
            self.a.end_walk()
            self.current = ("pause", 0.0)
            QTimer.singleShot(0, step[1])

    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(0.08, now - self._last)
        self._last = now
        if self._interrupted():
            self.stop(face_front=not self.a._dragging)
            return
        step = self.current
        if step is None:
            self._next_step()
            return
        kind, elapsed = step[0], now - self._step_start
        if kind == "walk" and self.frozen is not None and self.frozen():
            self.a.end_walk()
            return
        if kind == "walk":
            _, target, speed, _back = step
            px = SPEED * speed * self.app.pet.scale * dt
            d = target - self._x
            if abs(d) <= px:
                self._x = target
                self._move()
                self.a.end_walk()
                self._next_step()
                return
            self._x += math.copysign(px, d)
            self._move()
            self._walk_t += dt * min(1.6, max(0.8, speed))
            n = int(self._walk_t / STEP_TIME)
            phase = (self._walk_t % STEP_TIME) / STEP_TIME
            self.a.walk(CYCLE[n % len(CYCLE)], BOB * abs(math.sin(math.pi * (n + phase) / 2)),
                        math.copysign(3.0, d) * min(1.5, speed))       # leans into the step
        elif kind == "hop":
            u = min(1.0, elapsed / HOP_TIME)
            if u > 0.2:                                        # crouch first, then fly
                v = (u - 0.2) / 0.8
                self._x = self._from_x + (step[1] - self._from_x) * v
                self._move()
            if u >= 1.0:
                self._next_step()
        elif kind in ("pause", "face", "express"):
            if elapsed >= (step[1] if kind == "pause" else 0.0):
                self._next_step()

    def _move(self) -> None:
        pet = self.app.pet
        a = pet.anchor()
        x = round(self._x)
        if x != a.x():
            pet.move_anchor_to(QPoint(x, a.y()))

    # ----- for tests and the app -----------------------------------------------------------------
    def floor_x(self) -> float:
        return self._x
