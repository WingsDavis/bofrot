"""The Pomodoro timer: 25 minutes of focus, a 5-minute break, and a long
break after every 4 focus sessions.

Pure logic with no Qt: the app calls `tick(now)` and reacts to the event it
returns. The state is saved to pomodoro.json so a running session survives a
restart.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from data.storage import load_json, save_json

FILE = "pomodoro.json"
FOCUS_MIN = 25
BREAK_MIN = 5
LONG_BREAK_MIN = 15
ROUNDS = 4                     # focus sessions before the long break
HISTORY_DAYS = 60              # v2: days of focus history kept (for the weekly score)

IDLE, FOCUS, BREAK, LONG_BREAK = "idle", "focus", "break", "long_break"

# Events returned by tick() and skip():
FOCUS_DONE = "focus_done"      # a short break starts
FOCUS_DONE_LONG = "focus_done_long"   # the long break starts
BREAK_DONE = "break_done"      # the next focus session starts
CYCLE_DONE = "cycle_done"      # long break over: the timer stops


class Pomodoro:
    def __init__(self, autosave: bool = True) -> None:
        self._autosave = autosave
        self.phase = IDLE
        self.ends: datetime | None = None
        self.paused_left: float | None = None      # seconds left while paused
        self.length = 0.0                          # seconds in the current phase
        self.round = 0                             # focus sessions done this cycle
        self.focus_min = FOCUS_MIN
        self.total = 0
        self._today = date.today().isoformat()
        self._done_today = 0
        self.history: dict[str, list[float]] = {}  # v2: "YYYY-MM-DD" -> [sessions, focus minutes], 60 days
        if autosave:
            self._load()

    # ----- state ----------------------------------------------------------------------
    @property
    def running(self) -> bool:
        return self.phase != IDLE

    @property
    def paused(self) -> bool:
        return self.running and self.paused_left is not None

    @property
    def focusing(self) -> bool:
        return self.phase == FOCUS and not self.paused

    def done_today(self, today: date | None = None) -> int:
        today = (today or date.today()).isoformat()
        return self._done_today if self._today == today else 0

    def remaining(self, now: datetime) -> float:
        if not self.running:
            return 0.0
        if self.paused_left is not None:
            return self.paused_left
        return max(0.0, (self.ends - now).total_seconds())

    def progress(self, now: datetime) -> float:
        """How much of the current phase is over, 0..1."""
        if not self.running or self.length <= 0:
            return 0.0
        return min(1.0, max(0.0, 1.0 - self.remaining(now) / self.length))

    # ----- controls -------------------------------------------------------------------
    def start(self, now: datetime, minutes: float | None = None) -> None:
        self.focus_min = minutes or FOCUS_MIN
        self.round = 0
        self._begin(FOCUS, self.focus_min, now)

    def pause(self, now: datetime) -> bool:
        if not self.running or self.paused:
            return False
        self.paused_left = self.remaining(now)
        self._save()
        return True

    def resume(self, now: datetime) -> bool:
        if not self.paused:
            return False
        self.ends = now + timedelta(seconds=self.paused_left)
        self.paused_left = None
        self._save()
        return True

    def stop(self) -> None:
        self.phase, self.ends, self.paused_left, self.round, self.length = IDLE, None, None, 0, 0.0
        self._save()

    def skip(self, now: datetime) -> str | None:
        """End the current phase now (it counts as finished)."""
        if not self.running:
            return None
        self.paused_left = None
        return self._advance(now)

    def tick(self, now: datetime) -> str | None:
        """Call regularly. Returns an event when a phase ends."""
        if not self.running or self.paused or now < self.ends:
            return None
        return self._advance(now)

    # ----- internals ------------------------------------------------------------------
    def _begin(self, phase: str, minutes: float, now: datetime) -> None:
        self.phase = phase
        self.length = minutes * 60.0
        self.ends = now + timedelta(minutes=minutes)
        self.paused_left = None
        self._save()

    def _advance(self, now: datetime) -> str:
        if self.phase == FOCUS:
            self.round += 1
            self.total += 1
            today = now.date().isoformat()
            if self._today != today:
                self._today, self._done_today = today, 0
            self._done_today += 1
            self._log(today, self.length / 60)
            if self.round >= ROUNDS:
                self._begin(LONG_BREAK, LONG_BREAK_MIN, now)
                return FOCUS_DONE_LONG
            self._begin(BREAK, BREAK_MIN, now)
            return FOCUS_DONE
        if self.phase == BREAK:
            self._begin(FOCUS, self.focus_min, now)
            return BREAK_DONE
        self.stop()                                   # the long break is over
        return CYCLE_DONE

    def _log(self, day: str, minutes: float) -> None:
        sessions, total = self.history.get(day, [0, 0.0])
        self.history[day] = [int(sessions) + 1, round(float(total) + minutes, 1)]
        for old in sorted(self.history)[:-HISTORY_DAYS]:
            del self.history[old]

    def _load(self) -> None:
        d = load_json(FILE, {})
        if not isinstance(d, dict):
            return
        hist = d.get("history")
        if isinstance(hist, dict):
            self.history = {k: [int(v[0]), float(v[1])] for k, v in hist.items()
                            if isinstance(v, list) and len(v) == 2}
        try:
            self.total = int(d.get("total", 0))
            self._today = str(d.get("today", self._today))
            self._done_today = int(d.get("done_today", 0))
            phase = d.get("phase", IDLE)
            if phase not in (FOCUS, BREAK, LONG_BREAK):
                return
            self.round = int(d.get("round", 0))
            self.focus_min = float(d.get("focus_min", FOCUS_MIN))
            self.length = float(d.get("length", 0))
            if d.get("paused_left") is not None:
                self.phase, self.paused_left = phase, float(d["paused_left"])
                self.ends = datetime.now()
            else:
                ends = datetime.fromisoformat(d["ends"])
                if ends > datetime.now():                 # still running: carry on
                    self.phase, self.ends = phase, ends
        except (KeyError, TypeError, ValueError):
            self.phase, self.ends, self.paused_left = IDLE, None, None

    def _save(self) -> None:
        if not self._autosave:
            return
        save_json(FILE, {
            "phase": self.phase,
            "ends": self.ends.isoformat(timespec="seconds") if self.ends else None,
            "paused_left": self.paused_left, "length": self.length, "round": self.round,
            "focus_min": self.focus_min, "total": self.total,
            "today": self._today, "done_today": self._done_today, "history": self.history,
        })


def clock(seconds: float) -> str:
    """12:05 style, for the timer badge."""
    s = max(0, int(round(seconds)))
    return f"{s // 60}:{s % 60:02d}"


def minutes_text(seconds: float) -> str:
    m = max(1, round(seconds / 60))
    if seconds < 60:
        return "less than a minute"
    return f"{m} minute{'s' * (m != 1)}"
