"""What a command hands back to the app: what to say and what to do."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Card:
    """A little list Bofrot shows beside him (tasks, notes, reminders, help)."""
    title: str
    items: list[tuple[str, bool]] = field(default_factory=list)   # (text, crossed out)
    footer: str = ""


@dataclass
class Reply:
    text: str
    expression: str | None = None     # shown after the talking animation
    action: str | None = None         # "quit", "mode:sass", "mode:chill"
    hop: bool = False
    url: str | None = None            # open this in the browser
    launch: str | None = None         # v2: start this folder / app shortcut / Windows tool
    card: Card | None = None          # show this list beside him
    reminders_changed: bool = False   # reschedule the reminder timer
    pomodoro_changed: bool = False    # refresh the timer badge and his focus pose
    line: str | None = None           # the app picks this line once it has done `action`
    ai_query: str | None = None       # ask the AI brain this, and say its answer
    mood: str | None = None           # a mood event this causes ("compliment", "task", ...)
    fallback: "Reply | None" = None   # with ai_query: said instead if the AI can't answer
