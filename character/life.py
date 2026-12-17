"""Bofrot's inner life: mood, idle antics, sleeping, sulking, getting dizzy.

A slow timer (every 2 s, so idle CPU stays low) checks what you're up to:
  - no mouse or keyboard for 10 minutes: he falls asleep (fewer frames)
    and wakes up startled when you come back
  - nothing happening: an idle antic every 2-5 minutes
  - you're at the PC but ignoring him for a long time: he sulks, sat with
    his back half-turned, until you pay him some attention
  - now and then, a random line that fits his mood
Pokes, chats, finished tasks and Pomodoros move his mood (features/mood.py),
which picks his resting face, his random lines and how bouncy he is.
"""
from __future__ import annotations

import random
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QCursor

from brain.lines import pick
from character import antics, improv
from features.idle import user_idle_seconds
from features.mood import Mood

if TYPE_CHECKING:
    from app import BofrotApp

TICK_MS = 2000
SLEEP_AFTER = 10 * 60          # s of no input before he dozes off (spec)
ACTIVE_WITHIN = 60             # s since input that counts as "you're at the PC"
LINE_GAP = (20 * 60, 40 * 60)  # s between random mood lines
DIZZY_SPEED = 4000             # design units/s (smoothed) while dragged
HOVER_WAVE_MS = 1200
HOVER_WAVE_GAP = 30.0          # s between hover waves
SAVE_EVERY = 5 * 60
MAKE_IT_UP = 0.75              # how often a fidget is improvised instead of one of the set pieces

RESTING_FACE = {"great": "content", "good": "neutral", "okay": "neutral", "low": "glum", "grumpy": "grumpy"}
LINE_FACE = {"great": "happy", "good": "content", "okay": None, "low": "glum", "grumpy": "grumpy"}


class Life(QObject):
    def __init__(self, app: "BofrotApp") -> None:
        super().__init__()
        self.app = app
        self.a = app.animator
        saved = app.settings.get("mood")
        self.mood = Mood(saved if isinstance(saved, (int, float)) else 15.0)
        self.state = "awake"                      # awake, asleep, sulking
        self.rng = random.Random()
        now = time.monotonic()
        self._next_antic = now + self.rng.uniform(60, 150)      # the first one comes sooner
        self._next_line = now + self.rng.uniform(*LINE_GAP)
        self._last_antic: str | None = None
        self._last_wave = 0.0
        self._saved_value = self.mood.value
        self._saved_at = now
        self._level = ""

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.tick)
        self._timer.start(TICK_MS)
        self._hover = QTimer(self)
        self._hover.setSingleShot(True)
        self._hover.timeout.connect(self._hover_wave)
        self._apply_mood()

    # ----- the slow tick ----------------------------------------------------------------
    def tick(self) -> None:
        idle = user_idle_seconds()
        self.mood.tick(idle < ACTIVE_WITHIN)
        self._apply_mood()
        self._maybe_save()
        if not self.app.pet.isVisible():
            return
        now = time.monotonic()
        if self.state == "asleep":
            if idle < 3:
                self.wake(startled=True)
            return
        if self.busy():
            self._next_antic = max(self._next_antic, now + 20)  # not straight after
            return
        focusing = self.app.quiet                           # focusing, or on a call (v2)
        if idle >= SLEEP_AFTER and not focusing:
            self.sleep()
            return
        if self.state == "sulking" or focusing:
            return
        if self.app._snack is not None and self.app._snack.on_floor:
            self.app._go_for_snack()                      # a bofrot on the floor? Mine.
            return
        if idle < ACTIVE_WITHIN and self.app.check_hunger():
            return
        if idle < ACTIVE_WITHIN and self.mood.should_sulk():
            self.sulk()
            return
        walker, chaos, percher, peeker = self.app.walker, self.app.chaos, self.app.percher, self.app.peeker
        if chaos.enabled and now >= chaos.next_at and not self.app.power_saving and not percher.active:
            chaos.start()
        elif (peeker.enabled and now >= peeker.next_at and not percher.active and not self.app.power_saving
              and peeker.start()):
            pass                                              # peekaboo behind a window
        elif (self.app.climber.enabled and now >= self.app.climber.next_at and not percher.active
              and not self.app.power_saving and self.app.climber.start()):
            pass                                              # up the wall he goes
        elif (percher.enabled and not percher.active and now >= percher.next_at and not self.app.power_saving
              and percher.start()):
            pass                                              # up he goes
        elif walker.enabled and now >= walker.next_at:
            walker.start()
        elif now >= self._next_antic:
            feel = self.app.weather.state if self.app.settings.get("weather_mood") else "nice"
            if feel in ("hot", "cold") and self.rng.random() < 0.35:
                self.a.express(feel, hold=4.0)                # v2: sweating or shivering
                lo, hi = self.mood.antic_gap
                self._next_antic = now + 4.0 + self.rng.uniform(lo, hi)
            else:
                self.do_antic()
        elif idle < ACTIVE_WITHIN and now >= self._next_line:
            self._next_line = now + self.rng.uniform(*LINE_GAP)
            level = self.mood.level
            key = f"idle_{level}"
            if self.app.veteran and level in ("great", "good", "okay") and self.rng.random() < 0.3:
                key = "veteran_story"                        # v2: "back in my day..."
            self.app.say(pick(key, self.app.settings.get("mode"),
                              name=self.app.memory.name or "friend"), LINE_FACE[level], hold=3.5)

    def busy(self) -> bool:
        app, a = self.app, self.a
        return (app.bubble.isVisible() or app.chat.isVisible() or app.card.isVisible()
                or app.ai_pending or app._alerting or app.voice.in_conversation
                or app.voice.busy or app.voice.speaking_sid is not None or a.player.busy or a._dragging or app.walker.walking
                or app.chaos.active or app.percher.moving or app.peeker.active or app.climber.active
                or app.thrower.active or app.thief.active or app.playing or app.text.offer.isVisible() or app.friend.active
                or a.expression.name != a.base_expression)

    # ----- mood ------------------------------------------------------------------------
    def _apply_mood(self) -> None:
        self.a.bounce = self.mood.bounce
        if self.mood.level != self._level:
            self._level = self.mood.level
            self.refresh_base()

    def base(self) -> str:
        if self.state == "asleep":
            return "sleeping"
        if self.state == "sulking":
            return "sulk"
        power = self.app.power_state()
        if power in ("low", "critical"):
            return "tired"                                   # battery low: he looks drained
        if power == "hot":
            return "hot"                                     # fanning himself, sweating
        if self.app.features.pomodoro.focusing or getattr(getattr(self.app, "meeting", None), "active", False):
            return "chill"                                   # sits quietly while you focus or are on a call
        percher = getattr(self.app, "percher", None)        # made after Life
        if percher is not None and percher.perched:
            return "chill"                                   # sitting on your window's title bar
        return RESTING_FACE[self.mood.level]

    def refresh_base(self) -> None:
        self.a.set_base_expression(self.base())

    def mood_event(self, kind: str) -> None:
        """Something that moves his mood: "task", "pomodoro", "compliment", ..."""
        self.mood.event(kind)
        self.app.mind.event(kind)                            # how you treat him shapes who he becomes
        self._apply_mood()
        diary = getattr(self.app, "diary", None)
        if diary is not None:
            diary.note("task" if kind == "all_tasks" else kind)
            self.app.earned("task" if kind == "all_tasks" else kind)

    def attention(self) -> None:
        """You did something with him: chatting, dragging, opening the chat box."""
        self.mood.attention()
        if self.state == "asleep":
            self.wake(startled=False)
        elif self.state == "sulking":
            self.unsulk(speak=False)

    def _maybe_save(self) -> None:
        now = time.monotonic()
        if now - self._saved_at >= SAVE_EVERY and abs(self.mood.value - self._saved_value) >= 1:
            self.save()

    def save(self) -> None:
        self._saved_at = time.monotonic()
        self._saved_value = self.mood.value
        self.app.settings.set("mood", round(self.mood.value, 1))

    # ----- sleep -------------------------------------------------------------------------
    def sleep(self) -> None:
        self.state = "asleep"
        self.a.sleepy = True
        self.app.voice.end_conversation()
        self.refresh_base()

    def wake(self, startled: bool) -> None:
        if self.state != "asleep":
            return
        self.state = "awake"
        self.a.sleepy = False
        self.refresh_base()
        self._next_antic = time.monotonic() + self.rng.uniform(*self.mood.antic_gap)
        if startled:
            self.mood.attention()                             # he's seen you: a fresh start
            self.a.express("surprised", hold=1.2)
            self.a.hop(40)
            QTimer.singleShot(650, lambda: self.app.say(
                pick("wake_startled", self.app.settings.get("mode"), name=self.app.memory.name or "friend"),
                RESTING_FACE[self.mood.level] if self.mood.level != "okay" else None, hold=2.0))

    def before_talking(self) -> None:
        """He's about to say something (a reminder, an answer): wake up first."""
        if self.state == "asleep":
            self.wake(startled=False)

    # ----- sulking -----------------------------------------------------------------------------
    def sulk(self) -> None:
        self.state = "sulking"
        cursor, me = QCursor.pos().x(), self.app.pet.anchor().x()
        self.a.set_facing(1 if cursor < me else -1)          # turn away from you
        self.refresh_base()
        self.app.say(pick("sulk_start", self.app.settings.get("mode"),
                          name=self.app.memory.name or "friend"), hold=2.0)

    def unsulk(self, speak: bool = True) -> None:
        if self.state != "sulking":
            return
        self.state = "awake"
        self.a.set_facing(1)
        self.mood_event("unsulk")
        self.refresh_base()
        self._next_antic = time.monotonic() + self.rng.uniform(*self.mood.antic_gap)
        if speak:
            self.app.say(pick("sulk_end", self.app.settings.get("mode"),
                              name=self.app.memory.name or "friend"), "content", hold=2.5)

    # ----- antics ------------------------------------------------------------------------------
    def do_antic(self, name: str | None = None) -> str:
        if name is None and self.rng.random() < MAKE_IT_UP:
            took = improv.perform(self.a, improv.improvise(self.app.mind.traits, self.mood.level, self.rng))
            self._plan_antic(took)
            return "improv"
        name = name or antics.pick(self.mood.level, self.rng, self._last_antic, veteran=self.app.veteran)
        self._last_antic = name
        if name == "sneeze":
            took = antics.sneeze(self.a)
        else:
            took = antics.ANTICS[name](self.a)
        self._plan_antic(took)
        return name

    def _plan_antic(self, took: float) -> None:
        lo, hi = self.mood.antic_gap
        if self.app.power_saving:
            lo, hi = lo * 2, hi * 2                          # on battery: fewer antics
        else:
            scale = 1.1 - .7 * self.app.mind["energy"]       # a livelier Bofrot fidgets more
            lo, hi = lo * scale, hi * scale
        self._next_antic = time.monotonic() + took + self.rng.uniform(lo, hi) * self.rng.lognormvariate(0, .5)

    # ----- pokes, drags, hovering --------------------------------------------------------------------
    def clicked(self) -> bool:
        """Returns True if the click was handled here (woken, unsulked, annoyed, angry)."""
        if self.state == "asleep":
            self.mood_event("woken")
            self.wake(startled=True)
            return True
        if self.state == "sulking":
            self.mood.attention()
            self.unsulk()
            return True
        kind = self.mood.click()
        self.app.mind.event("click")
        self._apply_mood()
        mode = self.app.settings.get("mode")
        if kind == "annoyed":
            self.app.say(pick("click_annoyed", mode, name=self.app.memory.name or "friend"),
                         "grumpy", hold=2.5, lead="surprised")
            return True
        if kind == "angry":
            self.app.say(pick("click_angry", mode, name=self.app.memory.name or "friend"),
                         "angry", hold=3.0, lead="angry")
            return True
        return False

    def drag_started(self) -> None:
        if self.state == "asleep":
            self.state = "awake"                              # picked up: no time to be startled
            self.a.sleepy = False
            self.refresh_base()
        self.attention()

    def dropped(self) -> None:
        if self.a.drag_peak < DIZZY_SPEED:
            return
        self.mood_event("dizzy")
        self.a.express("dizzy", hold=2.6)
        mode = self.app.settings.get("mode")
        QTimer.singleShot(2500, lambda: self.app.say(
            pick("dizzy", mode, name=self.app.memory.name or "friend"), hold=2.0))

    def walked(self) -> None:
        """Back from a walk: no antic straight away."""
        self.app.diary.note("walks")
        self._next_antic = max(self._next_antic, time.monotonic() + 15)

    def hovered(self, inside: bool) -> None:
        if self.app.walker.walking:
            return            # he walked into the pointer: not you hovering (a click still stops him)
        if inside:
            self._hover.start(HOVER_WAVE_MS)
        else:
            self._hover.stop()

    def _hover_wave(self) -> None:
        now = time.monotonic()
        if (self.state != "awake" or self.busy() or now - self._last_wave < HOVER_WAVE_GAP
                or self.app.quiet):
            return
        self._last_wave = now
        self.a.express("happy", hold=1.8)                     # the waving pose
