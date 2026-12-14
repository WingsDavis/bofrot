"""Bofrot's frame loop: turns time, the cursor and his movement into a Pose.

Each frame layers, in order:
  breathing (never stops) -> scripted timelines (hop, ...) -> springs
  (squash overshoot, head follow-through, antenna wobble) -> eye tracking
  -> blinking -> drag lean.

Springs are driven by how fast Bofrot's head actually moves on screen, so
dragging him, hopping, or tilting all make the antenna wobble for free.

Frame rate adapts to keep idle CPU low:
  active  60 fps   hop, drag, springs still wobbling
  light   30 fps   only eye tracking or a blink
  calm    ~9 fps   only breathing
In light and calm, breathing snaps to CALM_PHASES poses per breath and
`cache_key` names the pose, so the window reuses a cached image of the
body and draws only the eyes live.
"""
from __future__ import annotations

import math
import random
from typing import Callable

from PySide6.QtCore import QElapsedTimer, QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCursor

from character import rig as R
from character.physics import Spring
from character.rig import Pose
from character.tween import (Player, Timeline, ease_in_out_sine, ease_out_back,
                             ease_out_quad)

ACTIVE_MS = 16          # hops, drags, springs settling
LIGHT_MS = 33           # only the eyes or a blink are moving
CALM_MS = 50            # only breathing: poll, repaint on phase steps

# When calm, breathing snaps to this many poses per breath. Each pose is
# rendered once and reused from the window's frame cache (cache_key).
CALM_PHASES = 32

BREATH_PERIOD = 3.4      # seconds per breath
BREATH_SQUASH = 0.022    # +-2.2% height

BLINK_CLOSE, BLINK_HOLD, BLINK_OPEN = 0.055, 0.035, 0.08
CURSOR_IDLE_LOOK_BACK = 6.0  # s of a still cursor before he looks at you


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


class Animator(QObject):
    frame = Signal()

    def __init__(self, get_anchor: Callable[[], QPoint], get_scale: Callable[[], float]) -> None:
        super().__init__()
        self.pose = Pose()
        self._get_anchor = get_anchor
        self._get_scale = get_scale

        self._clock = QElapsedTimer()
        self._clock.start()
        self._last = 0.0
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)

        self.player = Player()
        self.squash = Spring(stiffness=320, damping=12, limit=0.35)
        self.head = Spring(stiffness=240, damping=13, limit=14)
        self.antenna = Spring(stiffness=170, damping=6.5, limit=48)

        self._prev_head: tuple[float, float] | None = None
        self._prev_vel = (0.0, 0.0)
        self._prev_angle = 0.0
        self._prev_ang_vel = 0.0

        self._look = [0.0, 0.0]
        self._look_target = (0.0, 0.0)
        self._cursor = QCursor.pos()
        self._cursor_moved_at = 0.0

        self._blink_start = -1.0
        self._next_blink = random.uniform(1.0, 3.0)
        self._double_blink = False

        self._dragging = False
        self._drag_lean = 0.0
        self._drag_arms = 0.0

        # Breathing step when the body is a repeatable pose (calm/light), so
        # the window can reuse a cached image of everything but the eyes.
        # None while active. Anything else that changes the body drawing
        # (expressions, accessories) must join this key in later stages.
        self.cache_key: int | None = None
        self._last_eyes: tuple = ()
        self._level = "active"

    # ----- control --------------------------------------------------------
    def now(self) -> float:
        return self._clock.elapsed() / 1000.0

    def start(self) -> None:
        self._last = self.now()
        self._prev_head = None         # don't treat time away as a jolt
        self._prev_vel = (0.0, 0.0)
        self._timer.start(ACTIVE_MS)

    def stop(self) -> None:
        self._timer.stop()

    def play(self, tl: Timeline) -> None:
        self.player.play(tl, self.now())
        self._wake()

    def _wake(self) -> None:
        self._level = "active"
        self.cache_key = None
        self._timer.setInterval(ACTIVE_MS)

    # ----- actions ---------------------------------------------------------
    def squish(self, strength: float = 1.0) -> None:
        """A quick squash with a wobbly rebound (clicks, pokes)."""
        self.squash.kick(-3.2 * strength)
        self.head.kick(40 * strength)
        self.antenna.kick(140 * strength * random.choice((-1, 1)))
        self._wake()

    def hop(self, height: float = 38.0) -> None:
        """Crouch (anticipation), jump (stretch), land (squash + wobble)."""
        a, launch, air = 0.13, 0.07, 0.42
        land = a + air
        tl = Timeline()
        # Anticipation: crouch, arms back, head sinks.
        tl.to("squash", 0, a, 0, -0.16, ease_out_quad)
        tl.to("head_dy", 0, a, 0, 4, ease_out_quad)
        tl.to("arm_l", 0, a, 0, -12, ease_out_quad)
        tl.to("arm_r", 0, a, 0, -12, ease_out_quad)
        # Launch: snap into a stretch, arms fling up.
        tl.to("squash", a, a + launch, -0.16, 0.14, ease_out_quad)
        tl.to("squash", a + launch, land, 0.14, 0.0, ease_in_out_sine)
        tl.to("head_dy", a, a + launch, 4, -3, ease_out_quad)
        tl.to("head_dy", a + launch, land, -3, 0, ease_in_out_sine)
        for arm in ("arm_l", "arm_r"):
            tl.to(arm, a, a + 0.14, -12, 40, ease_out_back)
            tl.to(arm, a + 0.14, land, 40, 0, ease_in_out_sine)
        # Constant-gravity arc.
        tl.curve("lift", a, land, lambda u: height * 4 * u * (1 - u))
        tl.at(land, lambda: self.squish(1.3))
        self.play(tl)

    def set_dragging(self, dragging: bool) -> None:
        if dragging == self._dragging:
            return
        self._dragging = dragging
        if dragging:
            self.squash.kick(2.0)          # stretch as he's picked up
        else:
            self.squish(1.2)               # thump when dropped
        self._wake()

    # ----- frame -----------------------------------------------------------
    def _tick(self) -> None:
        now = self.now()
        dt = _clamp(now - self._last, 0.001, 0.05)
        self._last = now
        ch = self.player.update(now)
        scale = max(0.05, self._get_scale())
        anchor = self._get_anchor()
        lift = ch.get("lift", 0.0)

        self._drive_springs(anchor, scale, lift, ch, dt)
        self._track_cursor(anchor, scale, lift, now, dt)
        blink = self._blink(now)
        target_lean = _clamp(-self._prev_vel[0] * 0.012, -14, 14) if self._dragging else 0.0
        self._drag_lean += (target_lean - self._drag_lean) * (1 - math.exp(-dt * 10))
        arms_target = 28.0 if self._dragging else 0.0
        self._drag_arms += (arms_target - self._drag_arms) * (1 - math.exp(-dt * 12))

        self._level = self._activity()
        if self._level == "active":
            phase = 2 * math.pi * now / BREATH_PERIOD
            self.cache_key = None
        else:
            # Body is a repeatable breathing pose (cacheable); eyes are live.
            step = int(now / BREATH_PERIOD * CALM_PHASES) % CALM_PHASES
            phase = 2 * math.pi * step / CALM_PHASES
            for spring in (self.squash, self.head, self.antenna):
                spring.x = spring.v = 0.0
            self._drag_lean = self._drag_arms = 0.0
            if self._level == "calm":
                self._look = [round(v / 0.02) * 0.02 for v in self._look_target]
            eyes = (round(self._look[0], 3), round(self._look[1], 3), round(blink, 3))
            if step == self.cache_key and eyes == self._last_eyes:
                self._timer.setInterval(CALM_MS)
                return                                   # nothing visible changed
            self.cache_key = step
            self._last_eyes = eyes
        breathe = math.sin(phase)

        p = self.pose
        p.squash = _clamp(1 + BREATH_SQUASH * breathe + self.squash.x + ch.get("squash", 0.0), 0.6, 1.4)
        p.lift = lift
        p.lean = self._drag_lean + ch.get("lean", 0.0)
        p.head_tilt = ch.get("head_tilt", 0.0)
        p.head_dy = 1.1 * math.sin(phase - 0.7) + self.head.x + ch.get("head_dy", 0.0)
        sway = 3.0 * math.sin(phase - 1.2)
        p.arm_l = sway + self._drag_arms + ch.get("arm_l", 0.0)
        p.arm_r = sway + self._drag_arms + ch.get("arm_r", 0.0)
        p.antenna = self.antenna.x + 1.5 * math.sin(phase - 1.6) + ch.get("antenna", 0.0)
        p.look_x, p.look_y = self._look
        p.blink = blink

        self._timer.setInterval({"active": ACTIVE_MS, "light": LIGHT_MS}.get(self._level, CALM_MS))
        self.frame.emit()

    def _drive_springs(self, anchor: QPoint, scale: float, lift: float,
                       ch: dict[str, float], dt: float) -> None:
        # Head position in design units, including window movement.
        hx = anchor.x() / scale
        hy = anchor.y() / scale - lift
        if self._prev_head is None:
            self._prev_head = (hx, hy)
        vx = (hx - self._prev_head[0]) / dt
        vy = (hy - self._prev_head[1]) / dt
        self._prev_head = (hx, hy)
        dvx = _clamp(vx - self._prev_vel[0], -2500, 2500)
        dvy = _clamp(vy - self._prev_vel[1], -2500, 2500)
        self._prev_vel = (vx, vy)

        # Rotation of the head (lean + tilt) also swings the antenna.
        angle = self._drag_lean + ch.get("lean", 0.0) + ch.get("head_tilt", 0.0)
        ang_vel = (angle - self._prev_angle) / dt
        self._prev_angle = angle
        d_ang = _clamp(ang_vel - self._prev_ang_vel, -600, 600)
        self._prev_ang_vel = ang_vel

        # The antenna tip lags behind acceleration: sideways jolts swing it,
        # upward jolts (take-off, landing) make the tilted antenna droop.
        self.antenna.kick(-dvx * 0.22 - dvy * 0.6 - d_ang * 0.6)
        self.head.kick(dvy * 0.05)
        for s in (self.squash, self.head, self.antenna):
            s.step(dt)

    def _track_cursor(self, anchor: QPoint, scale: float, lift: float,
                      now: float, dt: float) -> None:
        cur = QCursor.pos()
        if cur != self._cursor:
            self._cursor = cur
            self._cursor_moved_at = now
        if now - self._cursor_moved_at > CURSOR_IDLE_LOOK_BACK and not self._dragging:
            tx, ty = 0.0, 0.15                       # look back at you
        else:
            eye_y = anchor.y() + (R.EYE_CY * self.pose.squash - lift) * scale
            dx = cur.x() - anchor.x()
            dy = cur.y() - eye_y
            dist = math.hypot(dx, dy)
            if dist < 1:
                tx, ty = 0.0, 0.0
            else:
                reach = min(1.0, dist / (140 * scale + 40))
                tx, ty = dx / dist * reach, dy / dist * reach
        tx *= self.pose.facing
        k = 1 - math.exp(-dt * 14)
        self._look[0] += (tx - self._look[0]) * k
        self._look[1] += (ty - self._look[1]) * k
        self._look_target = (tx, ty)

    def _blink(self, now: float) -> float:
        if self._blink_start < 0 and now >= self._next_blink:
            self._blink_start = now
        if self._blink_start < 0:
            return 0.0
        t = now - self._blink_start
        if t < 0:
            return 0.0                               # gap before a double blink
        if t < BLINK_CLOSE:
            return ease_out_quad(t / BLINK_CLOSE)
        t -= BLINK_CLOSE
        if t < BLINK_HOLD:
            return 1.0
        t -= BLINK_HOLD
        if t < BLINK_OPEN:
            return 1.0 - ease_in_out_sine(t / BLINK_OPEN)
        # Blink finished: sometimes do a quick second one.
        if not self._double_blink and random.random() < 0.18:
            self._double_blink = True
            self._blink_start = now + 0.08
            self._next_blink = self._blink_start
        else:
            self._double_blink = False
            self._blink_start = -1.0
            self._next_blink = now + random.uniform(2.0, 6.0)
        return 0.0

    def _activity(self) -> str:
        if self.player.busy or self._dragging:
            return "active"
        if not (self.squash.settled() and self.head.settled(0.05) and self.antenna.settled(0.2)):
            return "active"
        if abs(self._drag_lean) > 0.05 or self._drag_arms > 0.1:
            return "active"
        tx, ty = self._look_target
        if self._blink_start >= 0 or abs(tx - self._look[0]) + abs(ty - self._look[1]) > 0.01:
            return "light"
        return "calm"
