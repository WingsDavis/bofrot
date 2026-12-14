"""Stage 7 commands: the Pomodoro timer and the water/stretch nudges."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from brain.reply import Card, Reply
from features import pomodoro as P
from features.nudges import KINDS, LABELS
from features.stores import Features

if TYPE_CHECKING:
    from brain.commands import CommandHandler

_POMO = r"(?:pomodoro|pomodoros|pomo|focus session|focus timer|focus time|focus|timer|session)"
_START = re.compile(
    rf"^(?:let'?s\s+)?(?:start|begin|run|do|set|start up)?\s*(?:a|an|the|my|another|one)?\s*"
    rf"(?:(?P<pre>\d+)[- ]?(?:minute|min)s?\s+)?(?:pomodoro|pomo|focus session|focus timer|focus mode|focus)"
    rf"(?:\s+(?:session|timer))?(?:\s+for\s+(?P<post>\d+)\s*(?:minutes?|mins?))?(?:\s+please)?$"
    rf"|^let'?s\s+(?:focus|get to work|get some work done)$|^(?:pomodoro|focus mode)\s+(?:on|start)$")
_PAUSE = re.compile(rf"^(?:pause|hold)(?:\s+(?:the|my))?(?:\s+{_POMO})?$")
_RESUME = re.compile(rf"^(?:resume|continue|unpause|carry on|keep going)(?:\s+(?:the|my))?(?:\s+{_POMO})?$")
_STOP = re.compile(rf"^(?:stop|cancel|end|quit|finish|kill)\s+(?:the\s+|my\s+|this\s+)?{_POMO}$"
                   rf"|^(?:pomodoro|focus mode)\s+off$")
_SKIP = re.compile(r"^skip(?:\s+(?:the|my|this))?(?:\s+(?:break|session|pomodoro|phase))?$")
_STATUS = re.compile(rf"^(?:how (?:much|long)(?: time)?(?: is)? (?:is )?left|time left|how long to go"
                     rf"|(?:pomodoro|timer|focus) (?:status|left)|how(?:'s| is) (?:the|my) {_POMO}(?: going)?"
                     rf"|when(?:'s| is) (?:my |the )?break)\??$")
_TODAY = re.compile(r"^how many (?:pomodoros|pomos|sessions|focus sessions)(?: have i done| did i do)?(?: today)?\??$"
                    r"|^(?:pomodoro|focus) (?:stats|count)$")

_KIND = {"water": "water", "drink water": "water", "drinking water": "water", "drink": "water",
         "hydration": "water", "hydrate": "water", "stretch": "stretch", "stretching": "stretch",
         "stretches": "stretch"}
_KIND_RX = r"(?P<kind>drink(?:ing)? water|water|hydrat(?:ion|e)|stretch(?:ing|es)?|drink)"
_NUDGE_WORD = r"(?:reminders?|nudges?|breaks?|alerts?)"
_EVERY = re.compile(rf"^(?:remind me to |nudge me to |tell me to |set (?:the |my )?)?{_KIND_RX}"
                    rf"(?:\s+{_NUDGE_WORD})?(?:\s+interval)?\s+(?:every|to|at)\s+(?:(?P<n>\d+|an?|one)\s*)?"
                    rf"(?P<unit>minutes?|mins?|hours?|hrs?|h|m)$")
_TOGGLES = [
    re.compile(rf"^(?:turn |switch )?(?P<on>on|off|enable|disable|stop|start|mute|unmute|pause|resume)\s+"
               rf"(?:the |my )?{_KIND_RX}(?:\s+{_NUDGE_WORD})?$"),
    re.compile(rf"^(?:turn |switch )?(?:the |my )?{_KIND_RX}(?:\s+{_NUDGE_WORD})?\s+(?P<on>on|off)$"),
]


def _toggle_match(t: str) -> re.Match | None:
    for rx in _TOGGLES:
        m = rx.match(t)
        if m:
            return m
    return None
_ALL = re.compile(r"^(?:(?:turn |switch )?(?P<on>on|off|enable|disable|stop|start|mute|unmute)\s+(?:all\s+)?(?:the\s+|my\s+)?"
                  r"(?:nudges|nudging|health reminders|break reminders)"
                  r"|(?:nudges|nudging)\s+(?P<on2>on|off)|(?P<stop>stop nudging me|stop nagging me|quit nagging))$")
_NUDGE_SHOW = re.compile(r"^(?:show |list )?(?:my\s+)?(?:nudges|nudge settings)$|^how often do you (?:nudge|nag) me\??$")


def _every(minutes: int) -> str:
    if minutes % 60 == 0:
        h = minutes // 60
        return "hour" if h == 1 else f"{h} hours"
    return f"{minutes} minutes"


class Focus:
    def __init__(self, h: "CommandHandler", features: Features) -> None:
        self.h = h
        self.f = features

    @property
    def pomo(self) -> P.Pomodoro:
        return self.f.pomodoro

    def _r(self, key: str, expression: str | None = None, **fields: str) -> Reply:
        reply = self.h._reply(key, expression, **fields)
        reply.text = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), reply.text)
        return reply

    def _changed(self, reply: Reply) -> Reply:
        reply.pomodoro_changed = True
        return reply

    def commands(self) -> list:
        return [
            (lambda t: _START.match(t) is not None, self.start),
            (lambda t: _PAUSE.match(t) is not None, self.pause),
            (lambda t: _RESUME.match(t) is not None, self.resume),
            (lambda t: _STOP.match(t) is not None, self.stop),
            (lambda t: _SKIP.match(t) is not None, self.skip),
            (lambda t: _STATUS.match(t) is not None, self.status),
            (lambda t: _TODAY.match(t) is not None, self.today),
            (lambda t: _EVERY.match(t) is not None, self.nudge_every),
            (lambda t: _toggle_match(t) is not None, self.nudge_toggle),
            (lambda t: _ALL.match(t) is not None, self.nudges_toggle),
            (lambda t: _NUDGE_SHOW.match(t) is not None, self.nudges_show),
        ]

    # ----- pomodoro -------------------------------------------------------------------
    def _left(self) -> str:
        return P.minutes_text(self.pomo.remaining(self.h._now()))

    def start(self, t: str, raw: str) -> Reply:
        if self.pomo.running and not self.pomo.paused and self.pomo.phase == P.FOCUS:
            return self._r("pomo_already", None, left=self._left())
        m = _START.match(t)
        n = m.group("pre") or m.group("post")
        minutes = max(1, min(180, int(n))) if n else P.FOCUS_MIN
        self.pomo.start(self.h._now(), minutes)
        return self._changed(self._r("pomo_start", "chill", minutes=P.minutes_text(minutes * 60)))

    def pause(self, t: str, raw: str) -> Reply:
        if not self.pomo.running:
            return self._r("pomo_none", None)
        if self.pomo.paused:
            return self.status(t, raw)
        self.pomo.pause(self.h._now())
        return self._changed(self._r("pomo_paused", None, left=self._left()))

    def resume(self, t: str, raw: str) -> Reply | None:
        if not self.pomo.paused:
            if self.pomo.running:
                return self.status(t, raw)
            return self._r("pomo_none", None) if re.search(_POMO, t) else None
        self.pomo.resume(self.h._now())
        return self._changed(self._r("pomo_resumed", "chill" if self.pomo.phase == P.FOCUS else None,
                                     left=self._left()))

    def stop(self, t: str, raw: str) -> Reply | None:
        if not self.pomo.running:
            return self._r("pomo_none", None)
        self.pomo.stop()
        count = self.pomo.done_today(self.h._now().date())
        key = "pomo_stopped" if count else "pomo_stopped_zero"
        return self._changed(self._r(key, None, count=str(count)))

    def skip(self, t: str, raw: str) -> Reply | None:
        if not self.pomo.running:
            return None
        if self.pomo.phase == P.FOCUS:
            # Skipping focus doesn't earn a tomato: it's the same as stopping.
            return self.stop(t, raw)
        self.pomo.skip(self.h._now())
        if not self.pomo.running:                      # skipped the long break
            return self._changed(self._r("pomo_cycle_done", None))
        return self._changed(self._r("pomo_skip_break", "chill"))

    def status(self, t: str, raw: str) -> Reply:
        p = self.pomo
        if not p.running:
            return self._r("pomo_none", None)
        if p.paused:
            return self._r("pomo_status_paused", None, left=self._left())
        if p.phase == P.FOCUS:
            return self._r("pomo_status_focus", None, left=self._left(), round=str(p.round + 1))
        return self._r("pomo_status_break", None, left=self._left())

    def today(self, t: str, raw: str) -> Reply:
        return self._r("pomo_today", "happy", count=str(self.pomo.done_today(self.h._now().date())),
                       total=str(self.pomo.total))

    def event_text(self, event: str) -> str:
        """What he says when a phase ends (called by the app)."""
        key, minutes = {
            P.FOCUS_DONE: ("pomo_focus_done", P.BREAK_MIN),
            P.FOCUS_DONE_LONG: ("pomo_long_break", P.LONG_BREAK_MIN),
            P.BREAK_DONE: ("pomo_break_done", self.pomo.focus_min),
            P.CYCLE_DONE: ("pomo_cycle_done", 0),
        }[event]
        # Break lines say "a 5-minute break"; the next-session line says "25 minutes".
        text = P.minutes_text(minutes * 60) if event == P.BREAK_DONE else f"{minutes:g}"
        return self._r(key, None, minutes=text).text

    def click_text(self) -> str:
        return self._r("pomo_click", None, left=self._left()).text

    # ----- nudges ---------------------------------------------------------------------
    def nudge_every(self, t: str, raw: str) -> Reply:
        m = _EVERY.match(t)
        kind = _KIND[m.group("kind")]
        n = m.group("n")
        n = 1 if n in (None, "a", "an", "one") else int(n)
        minutes = n * 60 if m.group("unit").startswith("h") else n
        used = self.f.nudges.set_interval(kind, minutes, self.h._now())
        return self._r("nudge_on", "happy", what=LABELS[kind], every=_every(used))

    def nudge_toggle(self, t: str, raw: str) -> Reply:
        m = _toggle_match(t)
        kind = _KIND[m.group("kind")]
        word = m.group("on")
        if word in ("on", "enable", "start", "unmute", "resume"):
            used = self.f.nudges.enable(kind, self.h._now())
            return self._r("nudge_on", "happy", what=LABELS[kind], every=_every(used))
        self.f.nudges.disable(kind)
        what = LABELS[kind]
        return self._r("nudge_off", None, what=what, what_cap=what[:1].upper() + what[1:])

    def nudges_toggle(self, t: str, raw: str) -> Reply:
        m = _ALL.match(t)
        word = m.group("on") or m.group("on2") or "off"
        now = self.h._now()
        if word in ("on", "enable", "start", "unmute"):
            for kind in KINDS:
                self.f.nudges.enable(kind, now)
            n = self.f.nudges
            return self._r("nudges_on", "happy", water=_every(n.interval("water")),
                           stretch=_every(n.interval("stretch")))
        for kind in KINDS:
            self.f.nudges.disable(kind)
        return self._r("nudges_off", None)

    def nudges_show(self, t: str, raw: str) -> Reply:
        n = self.f.nudges
        items = []
        for kind in KINDS:
            on = n.enabled(kind)
            label = LABELS[kind][:1].upper() + LABELS[kind][1:]
            items.append((f"{label}: every {_every(n.interval(kind))}" if on else f"{label}: off", not on))
        reply = self._r("nudges_status", "happy")
        reply.card = Card("Nudges", items, 'Try "stretch every 45 minutes" or "water off"')
        return reply
