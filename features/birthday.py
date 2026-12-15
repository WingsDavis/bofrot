"""v2: your birthday. Parsing "my birthday is 3 March" and knowing when it's today."""
from __future__ import annotations

import re
from datetime import date

MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"])}
MONTHS.update({m[:3]: i for m, i in list(MONTHS.items())})
MONTHS["sept"] = 9

_MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?" \
         r"|nov(?:ember)?|dec(?:ember)?)"
_DAY = r"(\d{1,2})(?:st|nd|rd|th)?"
_DAY_MONTH = re.compile(rf"\b(?:the\s+)?{_DAY}\s+(?:of\s+)?{_MONTH}\b")
_MONTH_DAY = re.compile(rf"\b{_MONTH}\s+(?:the\s+)?{_DAY}\b")
_NUMERIC = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})(?:[/.-]\d{2,4})?\b")


def _valid(month: int, day: int) -> bool:
    try:
        date(2024, month, day)                    # a leap year, so 29 February is fine
        return True
    except ValueError:
        return False


def parse(text: str) -> tuple[int, int] | None:
    """(month, day) from "3 March", "March 3rd", "the 3rd of March" or "03/03" (day first)."""
    t = text.lower()
    m = _DAY_MONTH.search(t)
    if m:
        month, day = MONTHS[m.group(2)[:4] if m.group(2).startswith("sept") else m.group(2)[:3]], int(m.group(1))
    else:
        m = _MONTH_DAY.search(t)
        if m:
            month, day = MONTHS[m.group(1)[:4] if m.group(1).startswith("sept") else m.group(1)[:3]], int(m.group(2))
        else:
            m = _NUMERIC.search(t)
            if not m:
                return None
            day, month = int(m.group(1)), int(m.group(2))
    return (month, day) if _valid(month, day) else None


def store(month: int, day: int) -> str:
    return f"{month:02d}-{day:02d}"


def load(value) -> tuple[int, int] | None:
    try:
        month, day = (int(x) for x in str(value).split("-"))
    except (TypeError, ValueError):
        return None
    return (month, day) if _valid(month, day) else None


def is_today(value, today: date) -> bool:
    md = load(value)
    if md is None:
        return False
    month, day = md
    if (month, day) == (2, 29) and not _is_leap(today.year):
        return (today.month, today.day) == (2, 28)   # leap-day birthdays party on the 28th
    return (today.month, today.day) == (month, day)


def _is_leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def pretty(value) -> str:
    md = load(value)
    if md is None:
        return ""
    month, day = md
    name = date(2024, month, 1).strftime("%B")
    return f"{day} {name}"


def days_until(value, today: date) -> int | None:
    md = load(value)
    if md is None:
        return None
    month, day = md
    for year in (today.year, today.year + 1):
        d = day
        if (month, day) == (2, 29) and not _is_leap(year):
            d = 28
        when = date(year, month, d)
        if when >= today:
            return (when - today).days
    return None
