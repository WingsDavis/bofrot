"""v2 mini game: catch Bofrot. He darts around the screen for 20 seconds; click him as
many times as you can. He gets quicker as you catch him. Your best score is kept."""
from __future__ import annotations

import random
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QLabel

from brain.lines import pick
from character.tween import ease_in_out_sine

if TYPE_CHECKING:
    from app import BofrotApp

ROUND = 20.0          # seconds
COUNTDOWN = 3
DASH = 0.22           # seconds per dash


def stay_time(caught: int) -> float:
    """How long he sits still before darting off: shorter the more you've caught."""
    return max(0.55, 1.4 - caught * 0.07)


class Hud(QLabel):
    """A little scoreboard at the top of the screen (clicks go straight through it)."""

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        f = QFont("Segoe UI", 15)
        f.setWeight(QFont.Weight.Bold)
        self.setFont(f)
        self.setStyleSheet("QLabel { background: rgba(26,26,26,225); color: #FFF4E8; border-radius: 16px;"
                           " padding: 10px 22px; }")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def show_text(self, text: str, screen) -> None:
        self.setText(text)
        self.adjustSize()
        g = screen.availableGeometry()
        self.move(g.center().x() - self.width() // 2, g.top() + 24)
        self.show()
        self.raise_()


class CatchGame:
    def __init__(self, app: "BofrotApp") -> None:
        self.app = app
        self.a = app.animator
        self.rng = random.Random()
        self.active = False
        self.caught = 0
        self.hud: Hud | None = None
        self._home = QPoint()
        self._ends_at = 0.0
        self._count = 0
        self._dash_from = self._dash_to = QPoint()
        self._dash_t0 = 0.0
        self._dashing = False
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._next_dash = 0.0
        self._phase = "idle"          # countdown, play, home

    # ----- start / stop --------------------------------------------------------------------
    def start(self) -> None:
        if self.active:
            return
        app = self.app
        self.active = True
        self.caught = 0
        self._home = app.pet.anchor()
        self.hud = Hud()
        self._phase = "countdown"
        self._count = COUNTDOWN
        self._screen = app.pet.screen()
        self.hud.show_text("Catch Bofrot! Click him as many times as you can", self._screen)
        app.say(self._line("catch_start"), "smug", hold=2.4)
        QTimer.singleShot(2200, self._countdown)

    def _countdown(self) -> None:
        if not self.active:
            return
        if self._count > 0:
            self.hud.show_text(str(self._count), self._screen)
            self.a.hop(14)
            self._count -= 1
            QTimer.singleShot(750, self._countdown)
            return
        self.app.bubble.hide_now()
        self._phase = "play"
        self._ends_at = time.monotonic() + ROUND
        self.a.express("smug", hold=ROUND + 2)
        self._dash()
        self._timer.start(16)

    def stop(self, finished: bool = False) -> None:
        if not self.active:
            return
        self._timer.stop()
        self.active = False
        self._dashing = False
        self._phase = "idle"
        if self.hud is not None:
            hud, self.hud = self.hud, None
            if finished:
                QTimer.singleShot(3500, hud.close)
            else:
                hud.close()
        self.a.set_facing(1)
        self.app.pet.move_anchor_to(self.app.pet.clamp_anchor(self._home))
        self.a.express(self.a.base_expression)

    # ----- playing -------------------------------------------------------------------------
    def _area(self):
        s = self.app.pet.scale
        g = self._screen.availableGeometry()
        return (g.left() + int(110 * s), g.right() - int(110 * s), g.top() + int(320 * s), g.bottom() - 2)

    def _dash(self) -> None:
        left, right, top, bottom = self._area()
        here = self.app.pet.anchor()
        for _ in range(8):                                   # somewhere a good way off
            to = QPoint(self.rng.randint(left, right), self.rng.randint(top, bottom))
            if (to - here).manhattanLength() > 300:
                break
        self._dash_from, self._dash_to = here, to
        self._dash_t0 = time.monotonic()
        self._dashing = True
        self.a.set_facing(1 if to.x() >= here.x() else -1)

    def _tick(self) -> None:
        now = time.monotonic()
        left = self._ends_at - now
        if left <= 0:
            self._finish()
            return
        if self.hud is not None:
            self.hud.show_text(f"Caught: {self.caught}     Time: {int(left) + 1}", self._screen)
        if self._dashing:
            u = min(1.0, (now - self._dash_t0) / DASH)
            k = ease_in_out_sine(u)
            f, t = self._dash_from, self._dash_to
            self.app.pet.move_anchor_to(QPoint(round(f.x() + (t.x() - f.x()) * k),
                                               round(f.y() + (t.y() - f.y()) * k)))
            if u >= 1.0:
                self._dashing = False
                self.a.squish(0.6)
                self._next_dash = now + stay_time(self.caught) * self.rng.uniform(0.8, 1.2)
        elif now >= self._next_dash:
            self._dash()

    def pressed(self) -> bool:
        """A click on him: True if the game took it."""
        if not self.active:
            return False
        if self._phase != "play":
            return True
        self.caught += 1
        self.a.squish(1.3)
        self.a.effects.add("exclaim", self.a.now())
        self.a.express("surprised", hold=0.35, then="smug")
        QTimer.singleShot(120, self._dash)
        return True

    def _finish(self) -> None:
        app = self.app
        best = int(app.settings.get("catch_best") or 0)
        record = self.caught > best
        if record:
            app.settings.set("catch_best", self.caught)
        if self.hud is not None:
            self.hud.show_text(f"Time's up! You caught him {self.caught} time{'s' if self.caught != 1 else ''}"
                               + ("  ★ New best!" if record else f"  (best: {best})"), self._screen)
        self.stop(finished=True)
        app.diary.note("games")
        if record and self.caught:
            app.party()
        key = "catch_record" if record and self.caught else "catch_none" if not self.caught else "catch_done"
        app.say(self._line(key, score=str(self.caught), best=str(max(best, self.caught))),
                "celebrating" if self.caught else "smug", hold=3.5)

    def _line(self, key: str, **kw) -> str:
        return pick(key, self.app.settings.get("mode"), name=self.app.memory.name or "friend", **kw)
