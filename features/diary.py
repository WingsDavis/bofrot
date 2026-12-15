"""v2: the nightly diary.

During the day he keeps a little log: which programs you switched to (by
program name only, never window titles), how long you were at the PC, the
focus sessions, finished tasks, pats, snacks, falls off windows and so on.
In the evening he writes a short, funny entry about it ("You opened Chrome
47 times. Worrying.") and shows it to you. Entries are kept in diary.json
and, readable, in "Bofrot diary.txt" next to his other files. Nothing leaves
the PC; the AI isn't involved.

A "day" runs from 6am to 6am, so 1am still counts as the evening before.
If the PC was off when he'd have written, he writes it the next time he
starts (quietly), as long as something happened that day.
"""
from __future__ import annotations

import random
from datetime import date, datetime, time
from pathlib import Path
from typing import Callable

from features.daytime import night_of

WRITE_FROM = time(21, 0)          # he writes his entry from 9pm
KEEP = 120                        # entries kept
MIN_ACTIVE_S = 20 * 60            # a day with less than this isn't worth an entry (when written late)

NICE = {
    "chrome.exe": "Chrome", "msedge.exe": "Edge", "firefox.exe": "Firefox", "brave.exe": "Brave",
    "opera.exe": "Opera", "opera_gx.exe": "Opera GX", "code.exe": "VS Code", "cursor.exe": "Cursor",
    "pycharm64.exe": "PyCharm", "explorer.exe": "File Explorer", "windowsterminal.exe": "the terminal",
    "cmd.exe": "the command prompt", "powershell.exe": "PowerShell", "winword.exe": "Word", "excel.exe": "Excel",
    "powerpnt.exe": "PowerPoint", "spotify.exe": "Spotify", "whatsapp.exe": "WhatsApp", "discord.exe": "Discord",
    "telegram.exe": "Telegram", "steam.exe": "Steam", "notepad.exe": "Notepad", "vlc.exe": "VLC",
    "acrord32.exe": "Acrobat", "slack.exe": "Slack", "teams.exe": "Teams", "ms-teams.exe": "Teams",
    "zoom.exe": "Zoom", "obsidian.exe": "Obsidian", "notion.exe": "Notion", "figma.exe": "Figma",
    "applicationframehost.exe": "", "python.exe": "Python", "devenv.exe": "Visual Studio",
}
KIND_WORDS = {"code": "coding", "youtube": "on YouTube", "video": "watching videos", "game": "gaming",
              "music": "listening to music", "pdf": "reading PDFs", "chat": "chatting", "word": "writing",
              "excel": "in spreadsheets", "slides": "making slides", "terminal": "in the terminal"}
COUNTERS = ("task", "pomodoro", "pat", "annoyed", "angry", "chat", "fed", "fell", "found", "reminder", "hungry",
            "walks", "dizzy", "thrown", "games", "friend", "danced", "calls")


def nice_name(exe: str) -> str:
    exe = (exe or "").lower()
    if exe in NICE:
        return NICE[exe]
    name = exe[:-4] if exe.endswith(".exe") else exe
    return name[:1].upper() + name[1:] if name else ""


def _fmt_clock(minutes: int) -> str:
    h, m = divmod(minutes % (24 * 60), 60)
    suffix = "am" if h < 12 else "pm"
    h12 = h % 12 or 12
    return f"{h12}:{m:02d}{suffix}" if m else f"{h12}{suffix}"


def _fmt_dur(seconds: float) -> str:
    m = int(seconds // 60)
    if m < 60:
        return f"{m} minute{'s' if m != 1 else ''}"
    h, m = divmod(m, 60)
    hs = f"{h} hour{'s' if h != 1 else ''}"
    return f"{hs} and {m} minutes" if m >= 5 else hs


def _mins(now: datetime) -> int:
    return now.hour * 60 + now.minute


def new_log(day: date) -> dict:
    return {"day": day.isoformat(), "opens": {}, "kind_s": {}, "active_s": 0.0, "first": None, "last": None,
            "counts": {}, "_front": ""}


def compose(log: dict, mode: str = "chill", name: str = "friend", rng: random.Random | None = None) -> list[str]:
    """The diary entry for a day's log, as a few short lines."""
    rng = rng or random.Random()
    sass = mode == "sass"
    c = log.get("counts", {})
    facts: list[tuple[float, str]] = []          # (how interesting, line)

    opens = {k: v for k, v in log.get("opens", {}).items() if nice_name(k)}
    if opens:
        exe, n = max(opens.items(), key=lambda kv: kv[1])
        app = nice_name(exe)
        if n >= 25:
            facts.append((3.0, rng.choice([f"{name} opened {app} {n} times today. Worrying.",
                                           f"{app}: {n} times. I've started a support group."])
                          if sass else rng.choice([f"{name} went back to {app} {n} times today! Busy busy.",
                                                   f"{app} got visited {n} times. It must be a good one."])))
        elif n >= 5:
            facts.append((1.5, f"Favourite app today: {app} ({n} visits)." if not sass else
                          f"Most visited: {app}, {n} times. Predictable."))
        if len(opens) >= 12:
            facts.append((1.2, f"{len(opens)} different apps today. My eyes are spinning." if not sass else
                          f"{len(opens)} different apps. Focus is a myth, apparently."))

    kinds = {k: v for k, v in log.get("kind_s", {}).items() if v >= 10 * 60}
    if kinds:
        kind, secs = max(kinds.items(), key=lambda kv: kv[1])
        what = KIND_WORDS.get(kind, kind)
        if kind in ("youtube", "video", "game") and secs >= 60 * 60:
            facts.append((2.6, f"{_fmt_dur(secs)} {what}. Research, I'm told." if sass else
                          f"{_fmt_dur(secs)} {what}. Well deserved, I hope!"))
        else:
            facts.append((1.8, f"Spent {_fmt_dur(secs)} {what}." + (" Very productive. Allegedly." if sass else
                                                                     " Proud of you!")))

    tasks, pomos = c.get("task", 0), c.get("pomodoro", 0)
    if tasks:
        facts.append((2.4 + tasks * 0.2, f"Ticked off {tasks} task{'s' if tasks != 1 else ''}! " +
                      ("Shocking, honestly." if sass else "What a hero.")))
    if pomos:
        facts.append((2.3 + pomos * 0.2, f"{pomos} focus session{'s' if pomos != 1 else ''}. " +
                      ("I sat still for all of them. You're welcome." if sass else "I was very quiet for those.")))
    pats = c.get("pat", 0)
    pokes = c.get("annoyed", 0) + c.get("angry", 0)
    if pokes >= 3:
        facts.append((2.2, f"Got poked {pokes + pats} times. I am filing a complaint." if sass else
                      f"Got poked a LOT ({pokes + pats} times). My head is still spinning."))
    elif pats >= 3:
        facts.append((1.6, f"{pats} pats today. " + ("Acceptable." if sass else "Best day ever.")))
    fed = c.get("fed", 0)
    if fed:
        facts.append((1.9, f"Ate {fed} bofrot{'s' if fed != 1 else ''}. " +
                      ("Could have been more." if sass else "Yum!")))
    elif c.get("hungry", 0):
        facts.append((2.5, "Nobody fed me today. I'm wasting away." if sass else
                      "I didn't get a single bofrot today... maybe tomorrow?"))
    if c.get("fell", 0):
        n = c["fell"]
        facts.append((2.7, f"Fell off a window {'once' if n == 1 else f'{n} times'}. " +
                      ("Someone keeps moving them ON PURPOSE." if sass else "Ouch. Still worth it for the view.")))
    if c.get("calls", 0):
        n = c["calls"]
        facts.append((2.2, f"You were on {'a call' if n == 1 else f'{n} calls'}. I was SO quiet. " +
                      ("Nobody noticed me. Rude." if sass else "Like a little mouse.")))
    if c.get("danced", 0):
        n = c["danced"]
        facts.append((2.3, f"Danced to your music {'once' if n == 1 else f'{n} times'}. " +
                      ("Your taste is... a choice." if sass else "Great tunes today!")))
    if c.get("friend", 0):
        facts.append((2.7, "Pip came to visit! " + ("They talked my ear off." if sass else "We had a lovely chat.")))
    if c.get("games", 0):
        n = c["games"]
        facts.append((2.4, f"We played {'a game' if n == 1 else f'{n} games'} together. " +
                      ("I was robbed." if sass else "Best part of the day!")))
    if c.get("thrown", 0):
        n = c["thrown"]
        facts.append((2.6, f"Got thrown across the screen {'once' if n == 1 else f'{n} times'}. " +
                      ("I'm calling a lawyer." if sass else "Wheee! Okay, it was a bit fun.")))
    if c.get("found", 0):
        facts.append((1.7, "Played hide and seek. " + ("Got found. Rigged." if sass else "You found me! So fun.")))
    chats = c.get("chat", 0)
    if chats >= 5:
        facts.append((1.4, f"We talked {chats} times. " + ("I'm basically your therapist now." if sass else
                                                           "Love our chats!")))
    if c.get("walks", 0) >= 3:
        facts.append((0.9, f"Went for {c['walks']} walks along the taskbar." + (" Cardio." if sass else "")))

    first, last = log.get("first"), log.get("last")
    if last is not None and (last >= 24 * 60 + 60 or last < 6 * 60):
        facts.append((2.8, f"Still up at {_fmt_clock(last)}. Go to SLEEP." if sass else
                      f"We were still up at {_fmt_clock(last)}. Sleep is nice, you know."))
    elif first is not None and first < 7 * 60:
        facts.append((2.0, f"Up at {_fmt_clock(first)}! Early bird." + (" Show-off." if sass else "")))
    active = log.get("active_s", 0)
    if active >= 9 * 3600:
        facts.append((2.1, f"{_fmt_dur(active)} at the PC. " + ("Touch grass." if sass else "Remember to stretch!")))

    facts.sort(key=lambda f: f[0] + rng.random() * 0.6, reverse=True)
    picked = [line for _, line in facts[:4]]
    if not picked:
        picked = ["A quiet day. Nothing happened. I stared at the wall." if sass else
                  "A quiet day today. I just enjoyed hanging out."]
    opener = "Dear diary," if not sass else rng.choice(["Dear diary. Ugh.", "Dear diary,"])
    closer = rng.choice(["Tomorrow: more chaos.", "Anyway. Goodnight.", "Rating: 6/10."] if sass else
                        ["Goodnight!", "Today was nice.", "Can't wait for tomorrow!"])
    return [opener, *picked, closer]


class Diary:
    """Keeps today's log, writes entries, and saves both."""

    def __init__(self, data: dict | None = None, save: Callable[[dict], None] | None = None,
                 clock: Callable[[], datetime] = datetime.now, txt_path: Path | None = None) -> None:
        data = data if isinstance(data, dict) else {}
        self.entries: list[dict] = [e for e in data.get("entries", []) if isinstance(e, dict)]
        log = data.get("log")
        self._clock = clock
        self._save = save
        self.txt_path = txt_path
        self.log: dict = log if isinstance(log, dict) and "day" in log else new_log(night_of(clock()))
        for k, v in new_log(night_of(clock())).items():
            self.log.setdefault(k, v)
        self._dirty = False

    # ----- logging ------------------------------------------------------------------------
    def today(self) -> date:
        return night_of(self._clock())

    def note(self, kind: str, n: int = 1) -> None:
        if kind in COUNTERS:
            c = self.log["counts"]
            c[kind] = c.get(kind, 0) + n
            self._dirty = True

    def saw(self, exe: str, kind: str | None, seconds: float, active: bool) -> None:
        """A poll of the front window (every few seconds). Counts a visit when the program changes."""
        exe = (exe or "").lower()
        if exe and exe != self.log.get("_front"):
            self.log["_front"] = exe
            opens = self.log["opens"]
            opens[exe] = opens.get(exe, 0) + 1
        if active:
            self.active(seconds)
            if kind:
                ks = self.log["kind_s"]
                ks[kind] = ks.get(kind, 0) + seconds
        self._dirty = True

    def active(self, seconds: float) -> None:
        now = self._clock()
        m = _mins(now)
        if now.hour < 6:
            m += 24 * 60                    # 1am counts as late on the same "day"
        self.log["active_s"] = self.log.get("active_s", 0) + seconds
        if self.log.get("first") is None:
            self.log["first"] = m
        self.log["last"] = m
        self._dirty = True

    # ----- writing -------------------------------------------------------------------------
    def written_today(self) -> bool:
        return bool(self.entries) and self.entries[-1].get("day") == self.log["day"]

    def due(self) -> bool:
        """Evening, and today's entry isn't written yet."""
        now = self._clock()
        evening = now.time() >= WRITE_FROM or now.hour < 6
        return evening and not self.written_today() and self.log.get("active_s", 0) >= 5 * 60

    def write(self, mode: str, name: str, rng: random.Random | None = None) -> dict:
        entry = {"day": self.log["day"], "lines": compose(self.log, mode, name, rng)}
        self.entries = [e for e in self.entries if e.get("day") != entry["day"]] + [entry]
        self.entries = self.entries[-KEEP:]
        self.flush(force=True)
        return entry

    def roll_over(self, mode: str, name: str) -> dict | None:
        """A new day started: write the old day's entry if it was missed, then start fresh.
        Returns the entry written late, if any."""
        today = self.today().isoformat()
        if self.log["day"] == today:
            return None
        late = None
        if not self.written_today() and self.log.get("active_s", 0) >= MIN_ACTIVE_S:
            late = self.write(mode, name)
        self.log = new_log(self.today())
        self.flush(force=True)
        return late

    def latest(self) -> dict | None:
        return self.entries[-1] if self.entries else None

    # ----- saving ----------------------------------------------------------------------------
    def data(self) -> dict:
        return {"log": self.log, "entries": self.entries}

    def flush(self, force: bool = False) -> None:
        if not (self._dirty or force):
            return
        self._dirty = False
        if self._save:
            self._save(self.data())
        if force and self.txt_path is not None:
            self._write_txt()

    def _write_txt(self) -> None:
        parts = ["Bofrot's diary", "=" * 14, ""]
        for e in reversed(self.entries):
            try:
                d = date.fromisoformat(e["day"])
                head = f"{d.strftime('%A')} {d.day} {d.strftime('%B %Y')}"
            except (KeyError, ValueError):
                continue
            parts += [head, "-" * len(head), *e.get("lines", []), ""]
        try:
            self.txt_path.write_text("\n".join(parts), encoding="utf-8")
        except OSError:
            pass
