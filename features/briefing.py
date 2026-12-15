"""v2: morning briefing. What's on today: reminders, tasks, countdowns coming up soon,
your birthday if it's close, and the weather if he knows your city."""
from __future__ import annotations

from datetime import date, datetime

from brain.reply import Card

SOON_DAYS = 14


def _clock(dt: datetime) -> str:
    return dt.strftime("%I:%M %p").lstrip("0").lower().replace(":00", "")


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def build(features, now: datetime, birthday: str | None = None, weather: dict | None = None) -> tuple[list[str], Card | None]:
    """-> (spoken parts, card). Empty parts means nothing's planned."""
    today = now.date()
    parts: list[str] = []
    items: list[tuple[str, bool]] = []

    todays = [r for r in features.reminders.pending()
              if features.reminders.due_of(r).date() == today and features.reminders.due_of(r) >= now]
    if todays:
        first = todays[0]
        when = _clock(features.reminders.due_of(first))
        parts.append(f"{_plural(len(todays), 'reminder')} today, " + ("at " if len(todays) == 1 else "the first at ") + when)
        for r in todays[:4]:
            items.append((f"{_clock(features.reminders.due_of(r))}: {r['text']}", False))

    open_tasks = features.todos.open_items()
    if open_tasks:
        parts.append(f"{_plural(len(open_tasks), 'task')} on your list")
        for t in open_tasks[:4]:
            items.append((f"To do: {t['text']}", False))
        if len(open_tasks) > 4:
            items.append((f"   and {len(open_tasks) - 4} more", False))

    soon = []
    for c in features.countdowns.items:
        days = (date.fromisoformat(c["date"]) - today).days
        if 0 <= days <= SOON_DAYS:
            soon.append((days, c["name"]))
    soon.sort()
    for days, name in soon[:2]:
        parts.append(f"{name} is today" if days == 0 else f"{name} is tomorrow" if days == 1
                     else f"{name} is in {days} days")
    for days, name in soon[:4]:
        items.append((f"{name}: " + ("today!" if days == 0 else "tomorrow" if days == 1 else f"{days} days"), False))

    if birthday:
        from features import birthday as B
        d = B.days_until(birthday, today)
        if d is not None and 0 < d <= 7:
            parts.append(f"your birthday's in {_plural(d, 'day')}")

    if weather and weather.get("temp") is not None:
        from features.weather import describe
        sky = describe(weather.get("code"))
        items.append((f"Weather: {round(weather['temp'])}°C{', ' + sky if sky else ''}", False))

    card = Card("Today", items) if items else None
    return parts, card


def sentence(parts: list[str]) -> str:
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]
