"""v2: chaos mode. An optional switch (off by default) for random silliness.

Every few minutes, when he's free, he does one of:

  dance         dances to music only he can hear (music notes)
  doze          starts saying something, falls asleep mid-sentence, wakes up confused
  fake_error    a fake "Bofrot.exe has stopped working" box pops up... "Just kidding!"
  sneeze        a big sneeze, then a full-body shake
  hide          hide and seek: he shrinks, hides somewhere on screen, and you click
                him to find him (he gives up and comes back after a while)

Nothing here touches your files or other windows: the error box is his own
little window and closes by itself. Hide and seek can also be started any
time by asking ("let's play hide and seek"), even with chaos mode off.
"""
from __future__ import annotations

import math
import random
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from brain.lines import pick
from character import antics
from character.tween import Timeline, ease_in_out_sine

if TYPE_CHECKING:
    from app import BofrotApp

GAP = (3 * 60, 7 * 60)            # s between chaos events
EVENTS = {"dance": 3, "doze": 2, "fake_error": 2, "sneeze": 2, "hide": 2}
HIDE_GROW = 0.55                  # how small he gets while hiding
HIDE_GIVE_UP = 75.0               # s before he gives up and comes back
ERROR_FOR_MS = 3200               # how long the fake error box stays up


class FakeError(QWidget):
    """A small, harmless look-alike of a Windows error box. It's his own window,
    never takes the keyboard focus, and closes itself."""

    W, H = 340, 168

    def __init__(self, on_close) -> None:
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(self.W, self.H)
        self._on_close = on_close
        self._button = QRectF(self.W - 118, self.H - 42, 100, 28)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1, 1, self.W - 2, self.H - 2)
        p.setPen(QPen(QColor(120, 120, 120), 1))
        p.setBrush(QColor(250, 250, 250))
        p.drawRoundedRect(r, 6, 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(238, 238, 238))
        p.drawRoundedRect(QRectF(1, 1, self.W - 2, 30), 6, 6)
        p.drawRect(QRectF(1, 20, self.W - 2, 11))
        p.setPen(QColor(40, 40, 40))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(QRectF(12, 1, 300, 30), Qt.AlignmentFlag.AlignVCenter, "Bofrot.exe")
        # Red circle with a white cross.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(214, 48, 49))
        p.drawEllipse(QPointF(34, 68), 15, 15)
        p.setPen(QPen(QColor(255, 255, 255), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(28, 62), QPointF(40, 74))
        p.drawLine(QPointF(40, 62), QPointF(28, 74))
        p.setPen(QColor(30, 30, 30))
        p.setFont(QFont("Segoe UI", 10))
        p.drawText(QRectF(62, 42, self.W - 74, 72), Qt.TextFlag.TextWordWrap,
                   "Bofrot.exe has stopped working.\nA problem caused the program to stop being cute.")
        p.setPen(QPen(QColor(0, 103, 192), 1))
        p.setBrush(QColor(229, 241, 251))
        p.drawRoundedRect(self._button, 3, 3)
        p.setPen(QColor(20, 20, 20))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(self._button, Qt.AlignmentFlag.AlignCenter, "Close program")
        p.end()

    def mousePressEvent(self, e) -> None:
        self._on_close()


class Chaos:
    def __init__(self, app: "BofrotApp") -> None:
        self.app = app
        self.a = app.animator
        self.rng = random.Random()
        self.next_at = time.monotonic() + self.rng.uniform(*GAP)
        self.busy_until = 0.0
        self.hiding = False
        self._home: QPoint | None = None
        self._hide_serial = 0
        self._error: FakeError | None = None
        self._last: str | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.app.settings.get("chaos_mode"))

    @property
    def active(self) -> bool:
        return self.hiding or time.monotonic() < self.busy_until or self._error is not None

    def _mode(self) -> str:
        return self.app.settings.get("mode")

    def _name(self) -> str:
        return self.app.memory.name or "friend"

    def _line(self, key: str) -> str:
        return pick(key, self._mode(), name=self._name())

    # ----- starting ----------------------------------------------------------------------
    def start(self, event: str | None = None) -> str:
        if event is None:
            weights = dict(EVENTS)
            if self._last in weights:
                weights[self._last] = 0
            names = [n for n, w in weights.items() if w]
            event = self.rng.choices(names, [weights[n] for n in names])[0]
        self._last = event
        self.next_at = time.monotonic() + self.rng.uniform(*GAP)
        getattr(self, f"_{event}")()
        return event

    def _hold(self, seconds: float) -> None:
        self.busy_until = time.monotonic() + seconds

    # ----- the events ---------------------------------------------------------------------
    def _dance(self) -> None:
        a, dur = self.a, 5.0
        tl = Timeline()
        tl.curve("lean", 0.0, dur, lambda u: 9 * math.sin(u * dur * 2 * math.pi * 1.1) * min(1, 4 * (1 - u)))
        tl.curve("head_tilt", 0.0, dur, lambda u: 7 * math.sin(u * dur * 2 * math.pi * 1.1 + 1.2))
        tl.curve("squash", 0.0, dur, lambda u: 0.05 * math.sin(u * dur * 2 * math.pi * 2.2) * (1 - u))
        tl.curve("lift", 0.0, dur, lambda u: 6 * abs(math.sin(u * dur * math.pi * 2.2)) * (1 - u))
        a.play(tl)
        a.express("excited", hold=dur)
        a.effects.add("notes", a.now())
        QTimer.singleShot(int(dur * 1000) + 200, lambda: self._release("notes"))
        self._hold(dur + 1.0)

    def _release(self, name: str) -> None:
        for e in self.a.effects._effects:
            if type(e).__name__.lower() == name:
                e.release(self.a.now())

    def _doze(self) -> None:
        self._hold(9.0)
        self.app.say(self._line("chaos_doze_start"), None, hold=0.6, then=self._doze_off, then_ms=200)

    def _doze_off(self) -> None:
        self.a.express("sleeping", hold=2.6)
        QTimer.singleShot(2700, lambda: self.app.say(self._line("chaos_doze_wake"), "surprised", hold=2.5,
                                                     lead="surprised"))

    def _fake_error(self) -> None:
        if self._error is not None:
            return
        self._hold(7.0)
        self.a.express("loading", hold=1.0)
        self.a.squish(0.8)
        box = FakeError(self._error_done)
        anchor = self.app.pet.anchor()
        area = (QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()).availableGeometry()
        x = min(max(area.left() + 10, anchor.x() - box.W // 2), area.right() - box.W - 10)
        y = max(area.top() + 10, anchor.y() - round(330 * self.app.pet.scale) - box.H)
        box.move(x, y)
        box.show()
        self._error = box
        QTimer.singleShot(ERROR_FOR_MS, self._error_done)

    def _error_done(self) -> None:
        if self._error is None:
            return
        self._error.close()
        self._error.deleteLater()
        self._error = None
        self.app.say(self._line("chaos_just_kidding"), "celebrating", hold=2.5, lead="smug")
        self.a.hop(30)

    def _sneeze(self) -> None:
        a = self.a
        took = antics.sneeze(a)
        tl = Timeline()
        start = took - 0.3
        tl.curve("lean", start, start + 0.9, lambda u: 10 * math.sin(u * 9 * math.pi) * (1 - u))
        tl.curve("head_tilt", start, start + 0.9, lambda u: -8 * math.sin(u * 9 * math.pi + 0.6) * (1 - u))
        QTimer.singleShot(0, lambda: a.play(tl))
        self._hold(took + 1.2)

    # ----- hide and seek -------------------------------------------------------------------------
    def _hide(self) -> None:
        if self.hiding:
            return
        self.hiding = True
        self._hide_serial += 1
        serial = self._hide_serial
        self._home = self.app.pet.anchor()
        self.app.say(self._line("chaos_hide_start"), "excited", hold=1.5, then=lambda: self._vanish(serial),
                     then_ms=900)

    def _vanish(self, serial: int) -> None:
        if not self.hiding or serial != self._hide_serial:
            return
        self.app.bubble.hide_now()
        pet = self.app.pet
        pet.hide()
        QTimer.singleShot(1500, lambda: self._reappear(serial))

    def _reappear(self, serial: int) -> None:
        if not self.hiding or serial != self._hide_serial:
            return
        pet = self.app.pet
        area = (QGuiApplication.screenAt(self._home) or QGuiApplication.primaryScreen()).availableGeometry()
        size = 225 * pet.scale * HIDE_GROW
        spot = QPoint(round(self.rng.uniform(area.left() + size, area.right() - size)),
                      round(self.rng.uniform(area.top() + size * 1.3, area.bottom() - 2)))
        self.a.set_grow(HIDE_GROW)
        self.a.grow.x = self.a.grow.v = 0.0               # small at once, no wobble
        pet.move_anchor_to(spot)
        pet.show()
        self.a.start()
        self.a.express("smug", hold=HIDE_GIVE_UP)
        QTimer.singleShot(int(HIDE_GIVE_UP * 1000), lambda: self._give_up(serial))

    def found(self) -> None:
        """You clicked him while he was hiding."""
        if not self.hiding:
            return
        self.app.diary.note("found")
        self._come_back("chaos_found", "celebrating")
        self.app.animator.hop(34)

    def _give_up(self, serial: int) -> None:
        if self.hiding and serial == self._hide_serial:
            self._come_back("chaos_hide_give_up", "smug")

    def _come_back(self, line: str, expression: str) -> None:
        self.hiding = False
        self._hide_serial += 1
        pet = self.app.pet
        self.a.set_grow(1.0)
        if not pet.isVisible():
            pet.show()
            self.a.start()
        self.app.say(self._line(line), expression, hold=2.5, then=self._go_home, then_ms=600)

    def _go_home(self) -> None:
        if self._home is not None and not self.hiding:
            self.app.bubble.hide_now()
            self.app.pet.move_anchor_to(self.app.pet.clamp_anchor(self._home))
            self.a.squish(1.0)
            self._home = None
            self.app._follow()

    def cancel(self) -> None:
        """Bofrot is being hidden or closed: put everything back."""
        if self._error is not None:
            self._error.close()
            self._error = None
        if self.hiding:
            self.hiding = False
            self._hide_serial += 1
            self.a.set_grow(1.0)
            if self._home is not None:
                self.app.pet.move_anchor_to(self.app.pet.clamp_anchor(self._home))
                self._home = None
