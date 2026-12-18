"""v2: window awareness. Which app are you in, so he can react to it.

Every few seconds the app asks Windows for the foreground window: its
program name (e.g. "code.exe") and title. That's all, it stays on this PC,
and it's never sent anywhere (not even to the AI). `classify` turns it into
a kind of activity, and `WindowWatch` decides when that's worth a reaction:
only after you've stayed in it for a few seconds, and not again for a while.
"""
from __future__ import annotations

import ctypes
import os
import re
import sys
from ctypes import wintypes

DWELL = 8.0                     # s in the same kind of app before he reacts
KIND_COOLDOWN = 25 * 60.0       # s before he reacts to the same kind again
ANY_COOLDOWN = 4 * 60.0         # s between any two reactions

BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "opera_gx.exe", "vivaldi.exe",
            "arc.exe"}
CODE = {"code.exe", "code - insiders.exe", "cursor.exe", "pycharm64.exe", "idea64.exe", "devenv.exe",
        "sublime_text.exe", "notepad++.exe", "webstorm64.exe", "rider64.exe", "clion64.exe", "android studio.exe",
        "studio64.exe", "windsurf.exe", "zed.exe"}
TERMINALS = {"windowsterminal.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "wt.exe", "mintty.exe",
             "conhost.exe", "alacritty.exe", "wezterm-gui.exe"}
PDF = {"acrord32.exe", "acrobat.exe", "sumatrapdf.exe", "foxitpdfreader.exe", "foxitreader.exe"}
MUSIC = {"spotify.exe", "itunes.exe", "musicbee.exe", "foobar2000.exe", "aimp.exe"}
VIDEO = {"vlc.exe", "mpc-hc64.exe", "mpc-be64.exe", "potplayermini64.exe", "netflix.exe", "wmplayer.exe"}
OFFICE = {"winword.exe": "word", "excel.exe": "excel", "powerpnt.exe": "slides", "onenote.exe": "word"}
CHAT = {"whatsapp.exe", "discord.exe", "telegram.exe", "slack.exe", "signal.exe", "ms-teams.exe", "teams.exe",
        "zoom.exe"}
GAMES = {"steam.exe", "epicgameslauncher.exe", "riotclientservices.exe", "battle.net.exe", "minecraft.exe",
         "javaw.exe", "robloxplayerbeta.exe", "leagueclient.exe", "fortniteclient-win64-shipping.exe",
         "valorant.exe", "cs2.exe", "gta5.exe", "eldenring.exe", "fifa23.exe", "fc24.exe", "fc25.exe"}


def classify(exe: str, title: str, fullscreen: bool = False) -> str | None:
    """'code.exe', 'app.py - bofrot - Visual Studio Code' -> 'code'. None for nothing special."""
    exe = (exe or "").lower()
    t = (title or "").lower()
    if exe in CODE or re.search(r"visual studio code|pycharm|intellij", t):
        return "code"
    if exe in TERMINALS:
        return "terminal"
    if exe in BROWSERS:
        if "youtube" in t:
            return "youtube"
        if re.search(r"netflix|prime video|disney\+|twitch|showmax", t):
            return "video"
        if re.search(r"\.pdf\b", t):
            return "pdf"
        if re.search(r"spotify|soundcloud|apple music|youtube music|boomplay|audiomack", t):
            return "music"
        if re.search(r"whatsapp|discord|telegram|messenger", t):
            return "chat"
        if re.search(r"stack overflow|github|gitlab|leetcode", t):
            return "code"
        return None
    if exe in PDF or re.search(r"\.pdf\b", t):
        return "pdf"
    if exe in MUSIC:
        return "music"
    if exe in VIDEO:
        return "video"
    if exe in OFFICE:
        return OFFICE[exe]
    if exe in CHAT:
        return "chat"
    if exe in GAMES or fullscreen:
        return "game"
    return None


class WindowWatch:
    """Turns a stream of (time, kind) readings into occasional reactions."""

    def __init__(self) -> None:
        self.kind: str | None = None
        self.since = 0.0
        self.reacted: dict[str, float] = {}
        self.last_reaction = -1e9
        self._done_this_visit = False

    def update(self, now: float, kind: str | None) -> str | None:
        if kind != self.kind:
            self.kind, self.since, self._done_this_visit = kind, now, False
            return None
        if kind is None or self._done_this_visit or now - self.since < DWELL:
            return None
        if now - self.last_reaction < ANY_COOLDOWN or now - self.reacted.get(kind, -1e9) < KIND_COOLDOWN:
            return None
        self._done_this_visit = True
        self._undo = (kind, self.reacted.get(kind), self.last_reaction)
        self.reacted[kind] = self.last_reaction = now
        return kind

    def not_now(self) -> None:
        """He was busy: forget that reaction, so he tries again in a moment."""
        kind, before, last = getattr(self, "_undo", (None, None, self.last_reaction))
        if kind is None:
            return
        if before is None:
            self.reacted.pop(kind, None)
        else:
            self.reacted[kind] = before
        self.last_reaction = last
        self._done_this_visit = False
        self._undo = (None, None, last)


# ----- reading the foreground window (Windows) -------------------------------------------

def foreground() -> tuple[str, str, bool] | None:
    """(program file name, window title, fills the screen) of the window you're in,
    or None if it's Bofrot's own window, the desktop, or unknown."""
    if sys.platform != "win32":
        return None
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return None
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    title = buf.value
    exe = ""
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if h:
        try:
            size = wintypes.DWORD(520)
            path = ctypes.create_unicode_buffer(520)
            if kernel32.QueryFullProcessImageNameW(h, 0, path, ctypes.byref(size)):
                exe = os.path.basename(path.value)
        finally:
            kernel32.CloseHandle(h)
    if exe.lower() in ("explorer.exe", "searchhost.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe") \
            and not title:
        return None
    return exe, title, _fills_screen(hwnd)


def _fills_screen(hwnd) -> bool:
    """A real fullscreen app (a game, a fullscreen video, a slideshow), not just a
    maximised window. Uses the same signal Windows uses to hold back notifications."""
    state = ctypes.c_int(0)
    try:
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) != 0:
            return False
    except (AttributeError, OSError):
        return False
    # QUNS_BUSY (fullscreen app), QUNS_RUNNING_D3D_FULL_SCREEN, QUNS_PRESENTATION_MODE
    return state.value in (2, 3, 4)


# ----- perching (v2): the window he sits on ------------------------------------------------

def front_window() -> int | None:
    """Handle of the window you're in, unless it's Bofrot's own or the desktop."""
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return None
    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, cls, 256)
    if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        return None
    return hwnd


def window_ok(hwnd: int) -> bool:
    """Still there, visible and not minimised."""
    user32 = ctypes.windll.user32
    return bool(user32.IsWindow(hwnd) and user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd))


def is_maximised(hwnd: int) -> bool:
    return bool(ctypes.windll.user32.IsZoomed(hwnd))


def window_box(hwnd: int) -> tuple[int, int, int, int] | None:
    """(left, top, right, bottom) of what you actually see of the window, in physical
    pixels (without the invisible resize borders Windows 10/11 add)."""
    rect = wintypes.RECT()
    DWMWA_EXTENDED_FRAME_BOUNDS = 9
    try:
        ok = ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect),
                                                        ctypes.sizeof(rect)) == 0
    except (AttributeError, OSError):
        ok = False
    if not ok and not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return rect.left, rect.top, rect.right, rect.bottom


if sys.platform == "darwin":
    from mac.system import foreground, front_window, is_maximised, window_box, window_ok  # noqa: F811
