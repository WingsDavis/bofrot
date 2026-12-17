"""His own words: new versions of the built-in lines, written in his personality.

The lines in brain/lines.py are the safety net. With an AI key, whenever he uses
one, that key joins a queue, and now and then one background request writes a
handful of new versions for everything queued. Next time he says those, once
each. So replies stay instant but stop repeating, and they sound like whoever
you've asked him to be.

Only the line templates and his personality are sent, with the {placeholders}
unfilled: never what you typed, your tasks or your name.
"""
from __future__ import annotations

import hashlib
import json
import re
import string
from typing import Callable

from brain.lines import LINES
from brain.mind import CHARACTER_SHORT

PER_KEY = 6                  # new lines asked for at a time
LOW = 2                      # refill when fewer than this are left
BATCH = 6                    # keys per request
MAX_CHARS = 170
# Wording that has to stay exact: set-up, privacy, errors, help and anything about moving your files.
_FIXED = re.compile(r"^(?:ai_|voice|wake_(?:on|off)|convo|robot_|tidy|help|unknown_ai_hint|launch_failed|heard_nothing"
                    r"|weather_need|mind_|persona_)")
# Said a lot, so worth having ready from the start.
STARTERS = ["click", "greet", "idle_good", "idle_okay", "idle_great", "wake_startled", "click_annoyed", "dizzy",
            "tod_morning", "thanks", "prank_boo", "prank_knock"]


def fields(line: str) -> set[str] | None:
    """The {placeholders} in a line, or None if its braces are broken or fancy."""
    try:
        parts = list(string.Formatter().parse(line))
    except ValueError:
        return None
    if any(spec or conv for _t, f, spec, conv in parts if f is not None):
        return None
    return {f for _t, f, _s, _c in parts if f is not None}


def originals(key: str, mode: str) -> list[str]:
    return LINES[key].get(mode) or LINES[key]["chill"]


def can_rewrite(key: str) -> bool:
    if key not in LINES or _FIXED.match(key):
        return False
    # A quoted phrase is something for you to say or click: leave it alone.
    return not any('"' in v or "“" in v for lines in LINES[key].values() for v in lines)


def valid(key: str, mode: str, line: str) -> bool:
    line = line.strip()
    if not 2 <= len(line) <= MAX_CHARS or re.search(r"[*_`#\[\]<>\n]", re.sub(r"\{\w+\}", "", line)):
        return False
    used, known = fields(line), [fields(v) or set() for v in originals(key, mode)]
    if used is None:
        return False
    must = set.intersection(*known) - {"name"}            # facts every version gives (the time, the task...)
    return must <= used <= set.union(*known)


class FreshLines:
    def __init__(self, stored: dict | None, save: Callable[[dict], None]) -> None:
        stored = stored if isinstance(stored, dict) else {}
        self._save = save
        self.who = stored.get("who") if isinstance(stored.get("who"), str) else ""
        lines = stored.get("lines")
        self.stock: dict[str, list[str]] = {}
        if isinstance(lines, dict):
            for slot, pool in lines.items():
                key, _, mode = str(slot).partition("|")
                if isinstance(pool, list) and can_rewrite(key):
                    good = [v for v in pool if isinstance(v, str) and valid(key, mode, v)]
                    if good:
                        self.stock[slot] = good
        self.queue: list[tuple[str, str]] = []

    def _store(self) -> None:
        self._save({"who": self.who, "lines": self.stock})

    def set_who(self, persona: str) -> None:
        """A new personality: the old one's lines don't fit any more."""
        who = hashlib.sha1(persona.encode("utf-8")).hexdigest()[:12]
        if who != self.who:
            self.who, self.stock, self.queue = who, {}, []
            self._store()

    def want(self, key: str, mode: str) -> None:
        if can_rewrite(key) and len(self.stock.get(f"{key}|{mode}", [])) < LOW and (key, mode) not in self.queue:
            self.queue.append((key, mode))

    def take(self, key: str, mode: str) -> str | None:
        """A line he hasn't used, or None (the caller falls back to the built-in ones)."""
        slot = f"{key}|{mode}"
        pool = self.stock.get(slot)
        line = pool.pop(0) if pool else None
        if line is not None:
            if not pool:
                del self.stock[slot]
            self._store()
        self.want(key, mode)
        return line

    # ----- writing more -----------------------------------------------------------------------
    def request(self, style: str) -> tuple[list[tuple[str, str]], str, str] | None:
        """(slots, instruction, text) for the next batch, or None if nothing is needed."""
        if not self.queue:
            return None
        mode = self.queue[0][1]
        slots = [q for q in self.queue if q[1] == mode][:BATCH]
        self.queue = [q for q in self.queue if q not in slots]
        tone = "sarcastic and teasing, never cruel" if mode == "sass" else "warm and relaxed"
        instruction = (
            "You write lines for Bofrot, a small robot with a mind of his own who lives on someone's PC desktop. "
            f"{CHARACTER_SHORT} {style} Unless that says otherwise he is {tone}.\n"
            "Below is JSON: each key is a moment, with lines he has used for it. For every key write "
            f"{PER_KEY} NEW lines for the same moment that tell the user the same thing. Make them surprising and "
            "different from each other and from the originals: different openings, lengths, ideas and jokes, like a "
            "real little person talking. Rules: one or two short sentences, under 120 characters. Plain everyday "
            "English, no regional slang, no emoji, no markdown. Keep every {placeholder} that all the original "
            "lines for that key share, spelled exactly the same, and never invent a new one. "
            'Reply with JSON only, in the form {"key": ["line", ...]}.')
        return slots, instruction, json.dumps({k: originals(k, mode)[:5] for k, _m in slots}, ensure_ascii=False)

    def add(self, slots: list[tuple[str, str]], raw: str) -> int:
        """File what came back, dropping anything that doesn't fit. Returns how many were kept."""
        start, end = raw.find("{"), raw.rfind("}")
        try:
            data = json.loads(raw[start:end + 1])
        except ValueError:
            return 0
        kept = 0
        for key, mode in slots:
            lines = data.get(key) if isinstance(data, dict) else None
            for line in lines if isinstance(lines, list) else []:
                if isinstance(line, str) and valid(key, mode, line) and line.strip() not in originals(key, mode):
                    self.stock.setdefault(f"{key}|{mode}", []).append(line.strip())
                    kept += 1
        if kept:
            self._store()
        return kept
