"""v2: weekly focus score. Every Monday (the first time you're around) he sums up last
week's focus sessions: time, sessions, days, best day, the change from the week before,
and a score out of 100. Chill mode cheers; sass mode roasts."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from brain.reply import Card

TARGET_MIN = 600          # 10 hours of focus in a week scores full marks for time
TARGET_DAYS = 5


@dataclass
class Week:
    start: date
    end: date
    minutes: float
    sessions: int
    days: int
    best_day: date | None
    best_min: float
    prev_minutes: float

    @property
    def score(self) -> int:
        time_part = min(1.0, self.minutes / TARGET_MIN) * 70
        day_part = min(1.0, self.days / TARGET_DAYS) * 30
        return round(time_part + day_part)

    @property
    def grade(self) -> str:
        s = self.score
        return "A" if s >= 85 else "B" if s >= 70 else "C" if s >= 50 else "D" if s >= 30 else "F"


def week(history: dict[str, list], end: date) -> Week:
    """The 7 days ending on `end`, and the 7 before for comparison."""
    def span(last: date) -> list[tuple[date, int, float]]:
        out = []
        for i in range(7):
            d = last - timedelta(days=i)
            s, m = history.get(d.isoformat(), [0, 0.0])
            out.append((d, int(s), float(m)))
        return out
    this, prev = span(end), span(end - timedelta(days=7))
    best = max(this, key=lambda x: x[2])
    return Week(start=end - timedelta(days=6), end=end, minutes=sum(m for _, _, m in this),
                sessions=sum(s for _, s, _ in this), days=sum(1 for _, s, _ in this if s),
                best_day=best[0] if best[2] > 0 else None, best_min=best[2],
                prev_minutes=sum(m for _, _, m in prev))


def hm(minutes: float) -> str:
    m = int(round(minutes))
    if m < 60:
        return f"{m} min"
    return f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "")


def card(w: Week) -> Card:
    items = [(f"Focus time: {hm(w.minutes)}", False),
             (f"Sessions: {w.sessions}", False),
             (f"Days you focused: {w.days} of 7", False)]
    if w.best_day:
        items.append((f"Best day: {w.best_day.strftime('%A')} ({hm(w.best_min)})", False))
    diff = w.minutes - w.prev_minutes
    if w.prev_minutes or w.minutes:
        sign = "+" if diff >= 0 else "-"
        items.append((f"vs the week before: {sign}{hm(abs(diff))}", False))
    return Card("Your focus week", items, f"Score: {w.score}/100 ({w.grade})")


def worth_reporting(history: dict[str, list], end: date) -> bool:
    """Only for people who use focus sessions: any in the last two weeks."""
    w = week(history, end)
    return w.sessions > 0 or w.prev_minutes > 0
