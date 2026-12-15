"""v2: he gets older. Counts the days since his first day with you; at 30 days he's a
veteran and picks up some old-timer habits (a creaky back, a proper salute, stories from
the old days). Birthdays-of-sorts (1 week, 30 days, 100 days, a year...) get a party.
"""
from __future__ import annotations

from datetime import date

MILESTONES = (7, 30, 100, 200, 365, 500, 730, 1000, 1095)
VETERAN_DAYS = 30
ELDER_DAYS = 365


class Age:
    def __init__(self, born: date, celebrated: list | None = None) -> None:
        self.born = born
        self.celebrated = [int(x) for x in (celebrated or []) if str(x).isdigit()]

    def days(self, today: date) -> int:
        return max(0, (today - self.born).days)

    def stage(self, today: date) -> str:
        d = self.days(today)
        if d >= ELDER_DAYS:
            return "elder"
        if d >= VETERAN_DAYS:
            return "veteran"
        if d >= 7:
            return "settled"
        return "new"

    def veteran(self, today: date) -> bool:
        return self.days(today) >= VETERAN_DAYS

    def milestone_due(self, today: date) -> int | None:
        """The latest milestone reached and not yet celebrated (missed ones aren't stacked up)."""
        d = self.days(today)
        reached = [m for m in MILESTONES if m <= d]
        if not reached or reached[-1] in self.celebrated:
            return None
        return reached[-1]

    def celebrate(self, milestone: int) -> list[int]:
        self.celebrated = sorted(set(self.celebrated) | {m for m in MILESTONES if m <= milestone})
        return self.celebrated


def describe(days: int) -> str:
    if days == 0:
        return "brand new (today's my first day!)"
    if days < 60:
        return f"{days} day{'s' if days != 1 else ''} old"
    if days < 730:
        months = days // 30
        return f"{months} months old ({days} days)"
    return f"{days // 365} years old ({days} days)"
