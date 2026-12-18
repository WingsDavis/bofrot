"""v2: meeting mode. When another app is using the microphone (Zoom, Teams, Meet in a
browser, Discord...) he goes quiet: a "shh", then no talking, no nudges, no wandering
and no chaos until the call ends.

Windows keeps track of which apps are using the mic (Settings > Privacy > Microphone
shows the same thing); this reads that, from the registry, every few seconds.
Bofrot's own listening (python.exe / Bofrot.exe, and the Windows speech engine he
uses for the wake word) doesn't count.
"""
from __future__ import annotations

import sys
from pathlib import PureWindowsPath

if sys.platform == "win32":
    import winreg

BASE = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
# SpeechRuntime is Windows' speech engine: it holds the mic while he listens for "hey Bofrot".
OURSELVES = ("python.exe", "pythonw.exe", "bofrot.exe", "speechruntime.exe", "speechruntime")
START_AFTER_S = 8.0          # mic in use this long: a call (not a quick voice note)
END_AFTER_S = 20.0           # released this long: the call's over (survives a brief re-join)
FRIENDLY = {"zoom": "Zoom", "teams": "Teams", "chrome": "your browser", "msedge": "your browser",
            "firefox": "your browser", "brave": "your browser", "opera": "your browser", "discord": "Discord",
            "slack": "Slack", "skype": "Skype", "webex": "Webex", "whatsapp": "WhatsApp", "telegram": "Telegram",
            "obs": "OBS", "facetime": "FaceTime"}


def _subkeys(key) -> list[str]:
    names, i = [], 0
    while True:
        try:
            names.append(winreg.EnumKey(key, i))
        except OSError:
            return names
        i += 1


def _in_use(key, name: str) -> bool:
    try:
        with winreg.OpenKey(key, name) as k:
            start = winreg.QueryValueEx(k, "LastUsedTimeStart")[0]
            stop = winreg.QueryValueEx(k, "LastUsedTimeStop")[0]
            return bool(start) and not stop
    except OSError:
        return False


def is_ourselves(app_id: str) -> bool:
    return PureWindowsPath(app_id.replace("#", "\\")).name.lower() in OURSELVES


def mic_users() -> list[str]:
    """Apps using the microphone right now (Store apps by name, others by exe path with '#')."""
    users: list[str] = []
    if sys.platform != "win32":
        return users
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, BASE) as root:
            for name in _subkeys(root):
                if name == "NonPackaged":
                    with winreg.OpenKey(root, name) as np_key:
                        users += [n for n in _subkeys(np_key) if _in_use(np_key, n)]
                elif _in_use(root, name):
                    users.append(name)
    except OSError:
        return []
    return [u for u in users if not is_ourselves(u)]


def friendly(app_id: str) -> str:
    low = app_id.lower()
    for key, name in FRIENDLY.items():
        if key in low:
            return name
    if "#" not in app_id and "\\" not in app_id and "." in app_id and not low.endswith(".exe"):
        return app_id.rsplit(".", 1)[-1] or "a call"           # a Mac bundle ID: com.example.CallApp
    return PureWindowsPath(app_id.replace("#", "\\")).stem.split("_")[0] or "a call"


class MeetingWatch:
    """Turns "is the mic in use?" readings into call started / call ended, with some patience."""

    def __init__(self) -> None:
        self.active = False
        self.app = ""
        self.started_at = 0.0
        self._on_since: float | None = None
        self._off_since: float | None = None

    def update(self, users: list[str], now: float) -> str | None:
        if users:
            self._off_since = None
            if self._on_since is None:
                self._on_since = now
            if not self.active and now - self._on_since >= START_AFTER_S:
                self.active, self.app, self.started_at = True, friendly(users[0]), now
                return "start"
        else:
            self._on_since = None
            if self.active:
                if self._off_since is None:
                    self._off_since = now
                if now - self._off_since >= END_AFTER_S:
                    self.active = False
                    return "end"
        return None

    def minutes(self, now: float) -> int:
        return int((now - self.started_at) / 60)


if sys.platform == "darwin":
    from mac.system import mic_users  # noqa: F811
