"""Turns what you type (or later, say) into Bofrot's reply.

The handler is plain logic with no Qt, so it can be tested on its own: it
returns a Reply (text, the expression to show after talking, and an optional
action for the app to carry out). The app decides how to animate it.

Commands are tried in order; anything unrecognised gets a confused reply
(stage 9 sends those to the AI brain instead, when it's enabled).
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from brain.lines import FACTS, JOKES, pick
from data.memory import Memory


@dataclass
class Reply:
    text: str
    expression: str | None = None     # shown after the talking animation
    action: str | None = None         # "quit", "mode:sass", "mode:chill"
    hop: bool = False


_GREETING = re.compile(
    r"^(?:hi+|hello+|hey+|heya|hiya|yo+|howdy|sup|wassup|what'?s up|good (?:morning|afternoon|evening|day)"
    r"|chale|charley|akwaaba|ete sen|agoo)\b[\s,!.]*(?:there|bofrot|buddy|friend|chale)?[\s,!.]*",
    re.I)
_NAME_SET = re.compile(r"^(?:my name is|my name'?s|call me|name'?s)\s+(.+)$", re.I)
_NAME_ASK = re.compile(r"\b(?:what'?s|what is|do you know|say|tell me) my name\b|^who am i\b", re.I)
_DICE = re.compile(r"\b(\d{1,2})?\s*d(\d{1,3})\b", re.I)
_COUNT = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "2": 2, "3": 3, "4": 4, "5": 5}


def _norm(text: str) -> str:
    """Tidy spacing, quotes and trailing punctuation (case kept)."""
    text = text.strip().replace("\u2019", "'")
    text = re.sub(r"\s+", " ", text)
    return text.strip(" .!?,")


def _tidy_name(raw: str) -> str | None:
    # "Ama, nice to meet you" -> "Ama"; keep at most three words.
    raw = re.split(r"[,.!?;]| and | but ", raw.strip())[0]
    words = [w for w in re.findall(r"[^\W\d_][\w'-]*", raw)][:3]
    if not words:
        return None
    name = " ".join(w[:1].upper() + w[1:] for w in words)
    return name[:30]


class CommandHandler:
    def __init__(self, memory: Memory, mode: Callable[[], str],
                 rng: random.Random | None = None, clock: Callable[[], datetime] = datetime.now) -> None:
        self.memory = memory
        self._mode = mode
        self.rng = rng or random.Random()
        self._clock = clock
        self._commands: list[tuple[Callable[[str], bool], Callable[[str, str], Reply]]] = [
            (lambda t: bool(_NAME_SET.match(t)), self._name_set),
            (lambda t: bool(_NAME_ASK.search(t)), self._name_ask),
            (lambda t: re.fullmatch(r"(?:switch to |go |turn on |enable )?(?:sass|sassy)(?: mode)?", t) is not None,
             lambda t, raw: self._mode_switch("sass")),
            (lambda t: re.fullmatch(r"(?:switch to |go |turn on |enable )?chill(?: mode)?", t) is not None,
             lambda t, raw: self._mode_switch("chill")),
            (lambda t: re.fullmatch(r"help|what can you do|commands|what do you do|\?", t) is not None,
             lambda t, raw: self._reply("help", "happy")),
            (lambda t: re.match(r"(?:bye|goodbye|good bye|bye bye|quit|exit|see (?:you|ya)|later|good ?night)\b", t)
             is not None, self._bye),
            (lambda t: re.search(r"\b(?:what time|the time|time is it|current time)\b|^time$", t) is not None,
             lambda t, raw: self._reply("time", None, time=self._now().strftime("%I:%M %p").lstrip("0"))),
            (lambda t: re.search(r"\bwhat day\b|\bwhich day\b|^day$|\bday is it\b|\bday of the week\b", t) is not None,
             lambda t, raw: self._reply("day", None, day=self._now().strftime("%A"))),
            (lambda t: re.search(r"\bdate\b|\bwhat'?s today\b|\bwhat is today\b", t) is not None,
             lambda t, raw: self._reply("date", None, date=self._date_text())),
            (lambda t: re.search(r"\bjoke\b|make me laugh|something funny", t) is not None, self._joke),
            (lambda t: re.search(r"\bfacts?\b|tell me something", t) is not None, self._fact),
            (lambda t: re.search(r"\bcoin\b|heads or tails", t) is not None, self._coin),
            (lambda t: re.search(r"\broll\b|\bdice\b|\bdie\b", t) is not None, self._dice),
            (lambda t: re.search(r"\b(?:thanks|thank you|thank u|thx|ty|medaase|medase)\b", t) is not None,
             lambda t, raw: self._reply("thanks", "love")),
            (lambda t: re.search(r"how are you|how'?s it going|how you dey|how far|how do you do|you good", t)
             is not None, lambda t, raw: self._reply("how_are_you", "happy")),
            (lambda t: re.search(r"who are you|what are you|what'?s your name|what is your name", t) is not None,
             lambda t, raw: self._reply("who_are_you", "happy")),
        ]

    # ----- entry point ------------------------------------------------------
    def handle(self, text: str) -> Reply:
        raw = _norm(text)
        t = raw.lower()
        if not t:
            return Reply("")
        # "hey bofrot, what time is it" -> handle the question; a bare "hey" -> greet.
        m = _GREETING.match(t)
        if m:
            raw = raw[m.end():].strip(" ,.!?")
            t = raw.lower()
            if not t:
                return self._greet()
        for test, run in self._commands:
            if test(t):
                return run(t, raw)
        return self._reply("unknown", "confused")

    # ----- helpers ---------------------------------------------------------
    @property
    def mode(self) -> str:
        return self._mode() if self._mode() in ("chill", "sass") else "chill"

    def _now(self) -> datetime:
        return self._clock()

    def _date_text(self) -> str:
        d = self._now()
        return f"{d.strftime('%A')}, {d.day} {d.strftime('%B %Y')}"

    def _name(self) -> str:
        return self.memory.name or ("chale" if self.mode == "sass" else "friend")

    def _reply(self, key: str, expression: str | None, **fields: str) -> Reply:
        fields.setdefault("name", self._name())
        return Reply(pick(key, self.mode, self.rng, **fields), expression)

    # ----- commands ----------------------------------------------------------
    def _greet(self) -> Reply:
        hour = self._now().hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
        reply = self._reply("greet", "happy", greeting=greeting)
        reply.hop = True
        return reply

    def _name_set(self, t: str, raw: str) -> Reply:
        m = _NAME_SET.match(raw) or _NAME_SET.match(t)
        name = _tidy_name(m.group(1)) if m else None
        if not name:
            return self._reply("unknown", "confused")
        self.memory.set("name", name)
        return self._reply("name_set", "love", name=name)

    def _name_ask(self, t: str, raw: str) -> Reply:
        if self.memory.name:
            return self._reply("name_known", "happy")
        return self._reply("name_unknown", "confused")

    def _mode_switch(self, mode: str) -> Reply:
        reply = self._reply(f"mode_{mode}", "smug" if mode == "sass" else "chill")
        reply.action = f"mode:{mode}"
        return reply

    def _bye(self, t: str, raw: str) -> Reply:
        reply = self._reply("bye", "happy")          # the waving pose
        reply.action = "quit"
        return reply

    def _joke(self, t: str, raw: str) -> Reply:
        intro = pick("joke_intro", self.mode, self.rng)
        return Reply(intro + self.rng.choice(JOKES), "excited")

    def _fact(self, t: str, raw: str) -> Reply:
        intro = pick("fact_intro", self.mode, self.rng)
        return Reply(intro + self.rng.choice(FACTS), "smug" if self.mode == "sass" else "happy")

    def _coin(self, t: str, raw: str) -> Reply:
        side = self.rng.choice(["Heads", "Tails"])
        return self._reply("coin", "surprised", side=side)

    def _dice(self, t: str, raw: str) -> Reply:
        count, sides = 1, 6
        m = _DICE.search(t)
        if m:
            count, sides = int(m.group(1) or 1), int(m.group(2))
        else:
            w = re.search(r"\b(a|one|two|three|four|five|[2-5])\s+(?:dice|die)\b", t)
            if w:
                count = _COUNT[w.group(1)]
        count, sides = max(1, min(count, 10)), max(2, min(sides, 1000))
        rolls = [self.rng.randint(1, sides) for _ in range(count)]
        roll = str(rolls[0]) if count == 1 else f"{' + '.join(map(str, rolls))} = {sum(rolls)}"
        reply = self._reply("dice", "excited", roll=roll)
        reply.hop = True
        return reply
