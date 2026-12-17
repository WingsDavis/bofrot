"""v2: focus guard. During a focus session he notices when you drift off to something
distracting, shakes his head, and nags a bit harder each time. He never closes or
blocks anything.

It uses the same two things window awareness already reads (the front window's program
and title), only while a focus session runs. Nothing is stored or sent.
"""
from __future__ import annotations

import re

from features.windows import BROWSERS, GAMES

GRACE = 10.0                                  # s on it before he says anything: a glance is fine
GAPS = (45.0, 75.0, 120.0, 180.0)             # s between one nag and the next
CALM = 180.0                                  # s of real work and he starts gently again

SITES = {"youtube": "YouTube", "netflix": "Netflix", "prime video": "Prime Video", "twitch": "Twitch",
         "tiktok": "TikTok", "instagram": "Instagram", "facebook": "Facebook", "reddit": "Reddit",
         "pinterest": "Pinterest", "snapchat": "Snapchat", "disney+": "Disney+", "showmax": "Showmax",
         "hulu": "Hulu", "9gag": "9GAG", "x": "X", "twitter": "X"}
APPS = {"netflix.exe": "Netflix", "tiktok.exe": "TikTok", "instagram.exe": "Instagram", "facebook.exe": "Facebook",
        "steam.exe": "Steam", "epicgameslauncher.exe": "Epic Games", "minecraft.exe": "Minecraft",
        "robloxplayerbeta.exe": "Roblox", "leagueclient.exe": "League of Legends", "valorant.exe": "Valorant",
        "cs2.exe": "Counter-Strike", "gta5.exe": "GTA", "eldenring.exe": "Elden Ring"}
_NOT_A_GAME = {"javaw.exe"}                   # could be any Java program
_SPLIT = re.compile(r"\s+[-–—•|:/]\s+")


def tidy_name(name: str) -> str:
    name = re.sub(r"^(?:the |my )|\.exe$|\.com$", "", name.strip().lower())
    return {"twitter": "x"}.get(name, name)


def _site(title: str) -> str | None:
    """The site a browser title belongs to: "Cats - YouTube - Google Chrome" is YouTube, but a page
    about YouTube isn't."""
    parts = _SPLIT.split(title.strip().lower())
    for i, part in enumerate(parts):
        part = re.sub(r"^\(\d+\+?\)\s*", "", part)
        part = re.sub(r" and \d+ more pages?$| photos and videos$", "", part)
        if re.fullmatch(r"r/\w+", part):
            return "reddit"
        if part == "x" and (i == 0 or " / x" in title.lower()):
            return "x"
        if part in SITES and part != "x":
            return tidy_name(part)
    return None


def distraction(exe: str, title: str, extra: list[str] = (), allowed: list[str] = ()) -> str | None:
    """The name of what's distracting you, or None if this looks like work."""
    exe = (exe or "").lower()
    browser = exe in BROWSERS
    for name in extra:                                       # your own list wins
        if name and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", title.lower() if browser else exe.rsplit(".", 1)[0]):
            return SITES.get(name, name[:1].upper() + name[1:])
    if browser:
        site = _site(title)
        return SITES[site] if site and site not in allowed else None
    if exe in APPS or (exe in GAMES and exe not in _NOT_A_GAME):
        name = APPS.get(exe, "that game")
        if name.lower() in allowed or ("games" in allowed and exe in GAMES):
            return None
        return name
    return None


class FocusGuard:
    """Feed it (time, what's distracting you) every few seconds while focusing."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.what: str | None = None
        self.since = 0.0
        self.level = 0                        # how many times he's had to say it
        self.drifts = 0                       # this session
        self._next = 0.0
        self._nagged = False                  # in this visit
        self._left_at: float | None = None

    def update(self, now: float, what: str | None) -> str | None:
        """None, "nag" (look at `level`: 1, 2, 3...) or "back"."""
        if what is None:
            if self.what is not None:
                self.what, self._left_at = None, now
                if self._nagged:
                    self._nagged = False
                    return "back"
            elif self._left_at is not None and now - self._left_at > CALM:
                self.level, self._left_at = 0, None
            return None
        if self.what is None:
            self.since, self._next = now, now + GRACE
        self.what = what
        if now < self._next or self.level >= 1 + len(GAPS) and self._nagged:
            return None                       # not yet, or he's given up on this one
        if not self._nagged:
            self.drifts += 1
        self._nagged = True
        self._next = now + GAPS[min(self.level, len(GAPS) - 1)]
        self.level += 1
        return "nag"
