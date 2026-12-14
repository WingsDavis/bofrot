"""Understands the times and dates people type: "in 20 minutes", "at 5:30pm",
"tomorrow at 9", "on Jan 20", "next friday", "20/01/2027".

Plain functions with an injectable `now`, so everything is testable. Returns
the spans it used so callers can cut them out of the sentence ("remind me in
20 minutes to drink water" -> "drink water").
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
WEEKDAYS = {"monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1, "wednesday": 2, "wed": 2,
            "thursday": 3, "thu": 3, "thur": 3, "thurs": 3, "friday": 4, "fri": 4,
            "saturday": 5, "sat": 5, "sunday": 6, "sun": 6}
_WORD_NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
             "thirty": 30, "forty": 40, "forty five": 45, "fifty": 50, "sixty": 60, "ninety": 90,
             "a couple of": 2, "a couple": 2, "couple of": 2, "a few": 3, "few": 3}
_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}

_NUM_WORD = "|".join(sorted(map(re.escape, _WORD_NUM), key=len, reverse=True))
_NUM = rf"(?:\d+(?:\.\d+)?|{_NUM_WORD})"
_UNIT = r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|wks?|s|m|h|d|w)"
# Digits may touch their unit ("20m"); number words need a space ("an hour"),
# so "and" is never read as "an" + "d"(ay).
_AMOUNT = rf"(?:(?<![\w.])\d+(?:\.\d+)?\s*{_UNIT}\b|\b(?:{_NUM_WORD})\s+{_UNIT}\b)"
_DUR_PART = rf"(?:{_AMOUNT}|half an? hour|an hour and a half)"
DURATION = rf"(?:{_DUR_PART}(?:\s*(?:,|and)?\s*{_DUR_PART})*)"

_MONTH = r"(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
_DAY = r"(?:[12]\d|3[01]|0?[1-9])(?:st|nd|rd|th)?"
_WEEKDAY = r"(?:" + "|".join(sorted(WEEKDAYS, key=len, reverse=True)) + r")"
_AMPM = r"(?:a\.?m\.?|p\.?m\.?)"
CLOCK = rf"(?:(?:[01]?\d|2[0-3])(?::[0-5]\d)?\s*{_AMPM}|(?:[01]?\d|2[0-3]):[0-5]\d|noon|midday|midnight)"


@dataclass
class Found:
    value: object
    start: int
    end: int


# ----- durations ----------------------------------------------------------------

def parse_duration(text: str) -> timedelta | None:
    t = text.lower()
    seconds = 0.0
    if re.search(r"an hour and a half", t):
        seconds += 5400
        t = t.replace("an hour and a half", "")
    if re.search(r"half an? hour", t):
        seconds += 1800
        t = re.sub(r"half an? hour", "", t)
    pattern = rf"(?:(?<![\w.])(\d+(?:\.\d+)?)\s*|\b({_NUM_WORD})\s+)({_UNIT})\b"
    for digits, word, unit in re.findall(pattern, t):
        n = float(digits) if digits else _WORD_NUM[word]
        seconds += n * _UNIT_SECONDS[unit[0]]          # s, m, h, d, w by first letter
    return timedelta(seconds=seconds) if seconds > 0 else None


def find_in_duration(text: str) -> Found | None:
    """ "in 20 minutes", "after an hour", "20 mins from now"."""
    m = re.search(rf"\b(?:in|after|within)\s+({DURATION})(?:\s+from now)?\b", text, re.I) \
        or re.search(rf"\b({DURATION})\s+from now\b", text, re.I)
    if not m:
        return None
    d = parse_duration(m.group(1))
    return Found(d, m.start(), m.end()) if d else None


# ----- clock times --------------------------------------------------------------------

def parse_clock(text: str) -> tuple[int, int, bool] | None:
    """-> (hour, minute, explicit) where explicit means am/pm or 24h was given."""
    t = text.lower().replace(".", "").strip()
    if t in ("noon", "midday"):
        return 12, 0, True
    if t == "midnight":
        return 0, 0, True
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", t)
    if not m:
        return None
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if h > 23 or mi > 59 or (ap and not 1 <= h <= 12):
        return None
    if ap == "pm" and h != 12:
        h += 12
    elif ap == "am" and h == 12:
        h = 0
    explicit = bool(ap) or h >= 13 or h == 0       # am/pm given, or clearly 24-hour
    return h, mi, explicit


def find_clock(text: str) -> Found | None:
    """ "at 5pm", "at 17:30", "by noon", or a bare "5:30pm"."""
    m = re.search(rf"\b(?:at|by|@)\s*({CLOCK}|(?:[01]?\d|2[0-3]))\b", text, re.I) \
        or re.search(rf"\b({CLOCK})(?!\w)", text, re.I)
    if not m:
        return None
    c = parse_clock(m.group(1))
    return Found(c, m.start(), m.end()) if c else None


# ----- dates -------------------------------------------------------------------------

def _day_first() -> bool:
    """Read 20/01 as 20 January unless Windows is set to a month-first locale."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(80)
        # LOCALE_NAME_USER_DEFAULT = None, LOCALE_SSHORTDATE = 0x1F
        if ctypes.windll.kernel32.GetLocaleInfoEx(None, 0x1F, buf, 80):
            fmt = buf.value.lower()
            return fmt.find("d") < fmt.find("m")
    except Exception:
        pass
    return True


DAY_FIRST = _day_first()


def _future(d_month: int, d_day: int, year: int | None, today: date) -> date | None:
    try:
        if year:
            return date(year if year > 100 else 2000 + year, d_month, d_day)
        d = date(today.year, d_month, d_day)
        return d if d >= today else date(today.year + 1, d_month, d_day)
    except ValueError:
        return None


def find_date(text: str, today: date) -> Found | None:
    t = text.lower()
    checks = [
        (r"\bday after tomorrow\b", lambda m: today + timedelta(days=2)),
        (r"\b(?:today|tonight|this (?:morning|afternoon|evening))\b", lambda m: today),
        (r"\btomorrow\b|\btmrw?\b", lambda m: today + timedelta(days=1)),
        (rf"\b(?:on\s+)?(?:(next|this)\s+)?({_WEEKDAY})\b", lambda m: _weekday(m, today)),
        (r"\b(?:on\s+)?(\d{4})-(\d{1,2})-(\d{1,2})\b",
         lambda m: _future(int(m.group(2)), int(m.group(3)), int(m.group(1)), today)),
        (rf"\b(?:on\s+)?(?:the\s+)?({_DAY})\s+(?:of\s+)?({_MONTH})(?:,?\s+(\d{{4}}))?\b",
         lambda m: _future(MONTHS[m.group(2).rstrip(".")], int(re.match(r"\d+", m.group(1)).group()),
                           int(m.group(3)) if m.group(3) else None, today)),
        (rf"\b(?:on\s+)?({_MONTH})\s+(?:the\s+)?({_DAY})(?:,?\s+(\d{{4}}))?\b",
         lambda m: _future(MONTHS[m.group(1).rstrip(".")], int(re.match(r"\d+", m.group(2)).group()),
                           int(m.group(3)) if m.group(3) else None, today)),
        (r"\b(?:on\s+)?(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?\b", lambda m: _numeric(m, today)),
        (rf"\bin\s+({_NUM})\s+(days?|weeks?)\b",
         lambda m: today + timedelta(days=_count(m.group(1)) * (7 if m.group(2).startswith("week") else 1))),
    ]
    for pattern, make in checks:
        m = re.search(pattern, t)
        if m:
            d = make(m)
            if d:
                return Found(d, m.start(), m.end())
    return None


def _count(s: str) -> int:
    return int(float(s)) if s[0].isdigit() else _WORD_NUM[s]


def _weekday(m: re.Match, today: date) -> date:
    which, name = m.group(1), m.group(2)
    ahead = (WEEKDAYS[name] - today.weekday()) % 7
    if which == "next" and ahead == 0:
        ahead = 7
    return today + timedelta(days=ahead)


def _numeric(m: re.Match, today: date) -> date | None:
    a, b = int(m.group(1)), int(m.group(2))
    year = int(m.group(3)) if m.group(3) else None
    day, month = (a, b) if DAY_FIRST else (b, a)
    if month > 12 and day <= 12:
        day, month = month, day
    return _future(month, day, year, today)


# ----- combined: a moment in time -------------------------------------------------------

_PART_OF_DAY = {"tonight": (20, 0), "this evening": (18, 0), "this afternoon": (15, 0), "this morning": (9, 0),
                "in the morning": (9, 0), "in the afternoon": (15, 0), "in the evening": (18, 0)}


def find_moment(text: str, now: datetime) -> tuple[datetime, list[tuple[int, int]]] | None:
    """The moment a sentence refers to, and the spans that described it."""
    rel = find_in_duration(text)
    if rel:
        return now + rel.value, [(rel.start, rel.end)]
    spans: list[tuple[int, int]] = []
    d = find_date(text, now.date())
    if d:
        spans.append((d.start, d.end))
    c = find_clock(text)
    if c and d and c.start < d.end and c.end > d.start:
        c = None                                    # "20/01" read as a date, not a time
    if c:
        spans.append((c.start, c.end))
    pod = None
    for phrase, hm in _PART_OF_DAY.items():
        m = re.search(rf"\b{phrase}\b", text, re.I)
        if m:
            pod = hm
            spans.append((m.start(), m.end()))
            break
    if not d and not c and not pod:
        return None
    day = d.value if d else now.date()
    if c:
        h, mi, explicit = c.value
        if not explicit and pod and pod[0] >= 12 and h < 12:
            h += 12                                  # "tonight at 8"
        moment = datetime.combine(day, time(h, mi))
        if not d and moment <= now:
            if not explicit and h < 12 and moment + timedelta(hours=12) > now:
                moment += timedelta(hours=12)       # "at 5" in the afternoon means 5pm
            else:
                moment += timedelta(days=1)
    else:
        h, mi = pod or (9, 0)
        moment = datetime.combine(day, time(h, mi))
        if moment <= now and not d:
            moment += timedelta(days=1)
    return moment, spans


def cut(text: str, spans: list[tuple[int, int]]) -> str:
    for a, b in sorted(spans, reverse=True):
        text = text[:a] + " " + text[b:]
    return re.sub(r"\s+", " ", text).strip()


# ----- describing times back -------------------------------------------------------------

def clock_text(t: datetime) -> str:
    return t.strftime("%I:%M %p").lstrip("0")


def when_text(moment: datetime, now: datetime) -> str:
    """ "in 20 minutes", "at 5:30 PM", "tomorrow at 9:00 AM", "on Tue 20 Jan at 9:00 AM"."""
    delta = moment - now
    if delta < timedelta(hours=1):
        mins = max(1, round(delta.total_seconds() / 60))
        if delta.total_seconds() < 90:
            secs = max(1, round(delta.total_seconds()))
            return f"in {secs} second{'s' * (secs != 1)}" if secs < 60 else "in a minute"
        return f"in {mins} minute{'s' * (mins != 1)}"
    days = (moment.date() - now.date()).days
    if days == 0:
        return f"at {clock_text(moment)}"
    if days == 1:
        return f"tomorrow at {clock_text(moment)}"
    return f"on {date_text(moment.date())} at {clock_text(moment)}"


def date_text(d: date) -> str:
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')}" + ("" if d.year == date.today().year else f" {d.year}")
