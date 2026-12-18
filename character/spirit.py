"""Bofrot's initiative: what he gets up to when nobody asked him to.

  thoughts  with an AI key, now and then he thinks for himself: says something
            that has just occurred to him, or goes and does something
  pranks    small, harmless mischief: creeping up on your pointer (he freezes
            when you move it), knocking on the glass, a fake nap, a staring match,
            pretending to steal a desktop icon
  lines     keeps his stock of freshly written lines topped up (brain/fresh.py)

None of it happens while you're focusing, on a call, away or talking to him, and
background AI use is capped per day.
"""
from __future__ import annotations

import random
import time
from collections import deque
from datetime import datetime
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QCursor

import brain.lines as L
from brain.fresh import STARTERS, FreshLines
from brain.lines import pick
from brain.mind import CHARACTER_SHORT
from character import improv
from features.idle import user_idle_seconds

if TYPE_CHECKING:
    from app import BofrotApp

TICK_MS = 15_000
FIRST_LINES_S = 25
REFILL_GAP_S = 90            # between background line requests
DAILY_CALLS = 60             # background AI requests a day, at most
SHARED_DAILY_CALLS = 15      # ...on the free shared brain, which everyone shares
BACK_OFF_S = 30 * 60         # after the AI says no (rate limit, offline)
THOUGHT_GAP = (9 * 60, 28 * 60)
PRANK_GAP = (12 * 60, 35 * 60)
CREEP_SPEED = 0.45
CREEP_MAX_S = 40

# What he may do by himself when a thought comes to him. Nothing that opens, changes or deletes.
OWN_IDEAS = ("dance", "go for a walk", "do a trick", "climb the wall", "hang from the top", "sit on the window",
             "play peekaboo")
APP_WORDS = {"code": "writing code", "terminal": "in a terminal", "youtube": "on YouTube", "video": "watching a video",
             "pdf": "reading a PDF", "music": "in a music app", "word": "writing a document",
             "excel": "in a spreadsheet", "slides": "making slides", "chat": "chatting to someone", "game": "gaming"}
PROMPTS = (
    "share a small strange thought that just occurred to you",
    "wonder out loud about something in the user's world",
    "have an opinion about something trivial and defend it",
    "ask the user one short, genuinely curious question",
    "notice something about the time or day and react to it",
    "announce a tiny plan or ambition of yours",
    "tease the user gently",
    "pick up something you remember about the user or talked about earlier",
    "don't speak at all: only use [act: ...] to do something odd or funny",
    "brag about, or confess to, something you did while nobody was looking",
)


class Spirit(QObject):
    def __init__(self, app: "BofrotApp") -> None:
        super().__init__()
        from data.storage import load_json, save_json
        self.app = app
        self.a = app.animator
        self.rng = random.Random()
        now = time.monotonic()
        self.next_thought = now + self.rng.uniform(4 * 60, 10 * 60)
        self.next_prank = now + self.rng.uniform(5 * 60, 15 * 60)
        self._next_refill = now + FIRST_LINES_S
        self._thoughts: deque[str] = deque(maxlen=12)
        self._last_prank = ""
        self._thought_rid: int | None = None
        self._lines_rid: int | None = None
        self._lines_who = ""
        self._slots: list[tuple[str, str]] = []
        self._creep_from = 0.0
        self._cursor = QCursor.pos()
        self._cursor_moved = 0.0

        self.fresh = FreshLines(load_json("fresh_lines.json", {}), lambda d: save_json("fresh_lines.json", d))
        self.persona_changed()
        L.fresh = self._fresh_line
        app.ai.task_done.connect(self._lines_written)
        app.ai.task_failed.connect(self._lines_failed)
        app.ai.thought.connect(self._thought)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.tick)
        self._timer.start(TICK_MS)

    # ----- allowed to? -----------------------------------------------------------------------
    @property
    def thinks(self) -> bool:
        return bool(self.app.settings.get("free_will")) and self.app.ai.ready

    def _spend(self) -> bool:
        """One background request from today's allowance."""
        today = datetime.now().date().isoformat()
        used = self.app.settings.get("free_will_used")
        n = used[1] if isinstance(used, list) and len(used) == 2 and used[0] == today else 0
        from brain import shared
        if n >= (SHARED_DAILY_CALLS if shared.using_shared(self.app.settings) else DAILY_CALLS):
            return False
        self.app.settings.set("free_will_used", [today, n + 1])
        return True

    def _free(self) -> bool:
        app = self.app
        return (app.pet.isVisible() and app.life.state == "awake" and not app.quiet and not app.life.busy()
                and not app.percher.active and user_idle_seconds() < 60)

    # ----- the slow tick ------------------------------------------------------------------------
    def tick(self) -> None:
        now = time.monotonic()
        if (now >= self._next_refill and self._lines_rid is None and self.fresh.queue and user_idle_seconds() < 300
                and self.thinks):
            self._refill(now)
        if now < min(self.next_prank, self.next_thought) or not self._free():
            return
        mind = self.app.mind
        if now >= self.next_prank:
            self.next_prank = now + self.rng.uniform(*PRANK_GAP) * (1.6 - mind["mischief"])
            if self.app.settings.get("mischief") and not self.app.power_saving:
                self.prank()
                return
        if now >= self.next_thought:
            self.next_thought = now + self.rng.uniform(*THOUGHT_GAP) * (1.5 - mind["energy"])
            if self.thinks and self._thought_rid is None:
                self.think()

    # ----- his own lines --------------------------------------------------------------------------
    def _fresh_line(self, key: str, mode: str) -> str | None:
        return self.fresh.take(key, mode) if self.thinks else None

    def persona_changed(self) -> None:
        self.fresh.set_who(self.app.mind.persona or CHARACTER_SHORT)     # someone new: new lines
        for key in STARTERS:
            self.fresh.want(key, self.app.settings.get("mode"))
        self._next_refill = min(self._next_refill, time.monotonic() + FIRST_LINES_S)

    def _refill(self, now: float) -> None:
        self._next_refill = now + REFILL_GAP_S
        if not self._spend():
            return
        job = self.fresh.request(self.app.mind.style())
        if job:
            self._slots, instruction, text = job
            self._lines_who = self.fresh.who
            self._lines_rid = self.app.ai.task(instruction, text)

    def _lines_written(self, rid: int, raw: str) -> None:
        if rid == self._lines_rid:
            self._lines_rid = None
            if self._lines_who == self.fresh.who:        # he might have become someone else meanwhile
                self.fresh.add(self._slots, raw)

    def _lines_failed(self, rid: int, kind: str) -> None:
        if rid == self._lines_rid:
            self._lines_rid = None
            self._next_refill = time.monotonic() + BACK_OFF_S

    # ----- thinking for himself ---------------------------------------------------------------------
    def situation(self) -> str:
        app, now = self.app, datetime.now()
        bits = [now.strftime("It's %A, %I:%M %p.").replace(" 0", " "), f"Your mood is {app.life.mood.level}."]
        if app.settings.get("hunger_on") and app.hunger.level != "full":
            bits.append(f"You're {app.hunger.level}.")
        tasks = len(app.features.todos.open_items())
        if tasks:
            bits.append(f"The user has {tasks} open task{'s' if tasks != 1 else ''}.")
        kind = app.window_watch.kind
        if app.settings.get("free_will_sees_app") and kind in APP_WORDS:
            bits.append(f"The user is {APP_WORDS[kind]}.")
        return " ".join(bits)

    def think(self) -> bool:
        if not self._spend():
            return False
        recent = "\n".join(f"- {t}" for t in self._thoughts)
        prompt = (f"(Nobody said anything to you. You're alone with your thoughts on the desktop and feel like doing "
                  f"something. {self.situation()} This time: {self.rng.choice(PROMPTS)}. "
                  f"One short sentence at most, plus an [act: ...] that suits it. Don't greet, don't offer help, don't "
                  f"ask what they want. You may also use one of these: "
                  + ", ".join(f"[do: {i}]" for i in OWN_IDEAS) + "."
                  + (f"\nYou already did these lately, so do something quite different:\n{recent}" if recent else "")
                  + ")")
        self.app.ai.brain.context = self.app.mind.context()
        self._thought_rid = self.app.ai.think(prompt, self.app.settings.get("mode"), self.app.memory.name)
        return True

    def _thought(self, rid: int, answer) -> None:
        if rid != self._thought_rid:
            return
        self._thought_rid = None
        if answer is None:
            self.next_thought = max(self.next_thought, time.monotonic() + BACK_OFF_S)
            return
        if not self._free():
            return                                         # you got busy while he was thinking: never mind
        idea = next((d.lower().strip(" .!") for d in answer.do if d.lower().strip(" .!") in OWN_IDEAS), None)
        self._thoughts.append(answer.text or answer.act or idea or "")
        if answer.text:
            self.app.ai.brain.remember("(you spoke up by yourself)", answer.text)
        reply = self.app.commands.run(idea) if idea else None
        if reply is not None:
            reply.text = answer.text or reply.text
            self.app.act(reply)
        else:
            self.app.express_answer(answer.text, answer.mood, answer.act)

    # ----- mischief ---------------------------------------------------------------------------------
    def prank(self, name: str | None = None) -> str:
        options = {"creep": 4, "knock": 2, "nap": 2, "stare": 2, "wordless": 3, "steal": 3}
        options.pop(self._last_prank, None)
        name = name or self.rng.choices(list(options), list(options.values()))[0]
        self._last_prank = name
        getattr(self, f"_{name}")()
        return name

    def _say(self, key: str, face: str, hold: float = 2.5) -> None:
        if self.app.life.state == "awake" and not self.app.quiet and not self.app.life.busy():
            self.app.say(pick(key, self.app.settings.get("mode"), name=self.app.memory.name or "friend"), face,
                         hold=hold)

    def _wordless(self) -> None:
        improv.perform(self.a, improv.improvise(self.app.mind.traits, self.app.life.mood.level, self.rng, style="sly"))

    def _creep(self) -> None:
        """Grandmother's footsteps with your mouse pointer: he only moves while it's still."""
        walker = self.app.walker
        pos, me = QCursor.pos(), self.app.pet.anchor()
        side = 1 if pos.x() < me.x() else -1
        target = pos.x() + side * 100 * self.app.pet.scale
        self._creep_from = time.monotonic()
        self._cursor, self._cursor_moved = pos, 0.0
        walker.go_to(target, then=self._boo, speed=CREEP_SPEED * self.rng.uniform(.8, 1.3))
        walker.frozen = self._seen

    def _seen(self) -> bool:
        """Is he standing still because the pointer just moved?"""
        now, pos = time.monotonic(), QCursor.pos()
        if (pos - self._cursor).manhattanLength() > 4:
            if now - self._cursor_moved > 2.5:
                self.a.express("content", hold=1.2)        # me? just standing here
            self._cursor, self._cursor_moved = pos, now
        if now - self._creep_from > CREEP_MAX_S:
            self.app.walker.stop()                         # you win
            QTimer.singleShot(200, self._wordless)
            return True
        return now - self._cursor_moved < .9

    def _boo(self) -> None:
        near = abs(QCursor.pos().x() - self.app.pet.anchor().x()) < 260 * self.app.pet.scale
        if not near or self.app.life.state != "awake" or self.app.quiet:
            self._wordless()
            return
        took = improv.perform(self.a, improv.parse("crouch fast, jump big"), faces=False)
        QTimer.singleShot(int(took * 1000) + 60, lambda: self._say("prank_boo", "smug"))

    def _knock(self) -> None:
        from character.antics import ANTICS
        ANTICS["tap_visor"](self.a)
        self.a.interrupt()                                 # only the tapping, not the reboot after it
        QTimer.singleShot(1600, lambda: self._say("prank_knock", "confused"))

    def _nap(self) -> None:
        self.a.express("sleeping", hold=self.rng.uniform(3, 5), then="smug")
        QTimer.singleShot(5600, self._nap_over)

    def _nap_over(self) -> None:
        if self.a.expression.name != "smug":
            return                                         # something else happened meanwhile
        self.a.express(self.a.base_expression)
        if self.rng.random() < .6:
            self._say("prank_nap", "smug")
        else:
            self.a.express("smug", hold=1.5)
            self.a.hop(22)

    def _steal(self) -> None:
        self.app.thief.start(asked=False)

    def _stare(self) -> None:
        """Closer... closer..."""
        self.a.set_grow(1.3)
        QTimer.singleShot(2600, lambda: self.app._alerting or self.a.set_grow(1.0))
        QTimer.singleShot(3000, lambda: self._say("prank_stare", "smug"))
