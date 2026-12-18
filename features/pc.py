"""Things he does on the PC because you asked: windows, volume, brightness, screenshots,
locking the screen, a new folder.

Nothing here deletes, moves or overwrites a file. Closing a window is the same as clicking
its X, so an app with unsaved work still asks you. `do` really does it and says how it went,
so he never claims something that didn't happen.
"""
from __future__ import annotations

import sys
import ctypes
import re
import subprocess
import time
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PureWindowsPath

if sys.platform == "win32":
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
WM_CLOSE, SW_MAXIMIZE, SW_MINIMIZE, SW_RESTORE = 0x10, 3, 6, 9
VK_ALT = 0x12
BROWSERS = ("chrome", "msedge", "firefox", "brave", "opera")
# What people call an app -> the name of its program.
PROGRAMS = {"word": ("winword",), "powerpoint": ("powerpnt",), "vs code": ("code",), "vscode": ("code",),
            "visual studio code": ("code",), "edge": ("msedge",), "microsoft edge": ("msedge",),
            "google chrome": ("chrome",), "browser": BROWSERS, "terminal": ("windowsterminal", "cmd", "powershell"),
            "file explorer": ("explorer",), "files": ("explorer",), "teams": ("ms-teams", "teams"),
            "settings": ("systemsettings",), "calculator": ("calculatorapp", "calc"), "paint": ("mspaint",)}
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = re.compile(r"^(?:con|prn|aux|nul|com\d|lpt\d)$", re.I)


@dataclass
class Window:
    hwnd: int
    title: str
    program: str                     # "chrome", without .exe


def _program(hwnd: int) -> tuple[int, str]:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    kernel32.OpenProcess.restype = wintypes.HANDLE
    h = kernel32.OpenProcess(0x1000, False, pid.value)
    if not h:
        return pid.value, ""
    buf, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
    kernel32.QueryFullProcessImageNameW(wintypes.HANDLE(h), 0, buf, ctypes.byref(size))
    kernel32.CloseHandle(wintypes.HANDLE(h))
    return pid.value, PureWindowsPath(buf.value).stem.lower()


def windows() -> list[Window]:
    """Your open windows, front to back (not Bofrot's own)."""
    found: list[Window] = []
    title, kind, cloaked = ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(64), wintypes.DWORD()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        h = wintypes.HWND(hwnd)
        if not user32.IsWindowVisible(h) or not user32.GetWindowTextW(h, title, 300):
            return True
        user32.GetClassNameW(h, kind, 64)
        ctypes.windll.dwmapi.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), 4)
        tool = user32.GetWindowLongW(h, -20) & 0x80
        if cloaked.value or tool or kind.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
            return True
        pid, program = _program(hwnd)
        if pid != kernel32.GetCurrentProcessId():
            found.append(Window(hwnd, title.value, program))
        return True
    user32.EnumWindows(each, 0)
    return found


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", " ", text.lower()).strip()


def pick(name: str, open_: list[Window]) -> list[Window]:
    """The windows you mean: every window of an app, or the front one whose title says it."""
    want = re.sub(r"^(?:the|my) | (?:app|window|windows|program)$", "", _norm(name)).strip()
    if want in ("", "window", "everything", "all", "it", "that"):
        return []
    if want == "this":
        front = _front()
        return [w for w in open_ if w.hwnd == front]
    programs = PROGRAMS.get(want, (want.replace(" ", ""),))
    hits = [w for w in open_ if w.program in programs]
    return hits or [w for w in open_ if f" {want} " in f" {_norm(w.title)} "][:1]


class Speakers:
    """Windows' own volume control for whatever you're listening on."""

    def __init__(self) -> None:
        from features.desktop_icons import GUID, _Com, ole32
        ole32.CoInitialize(None)
        ptr = ctypes.c_void_p
        def new(call) -> _Com:
            out = ptr()
            if call(ctypes.byref(out)) < 0 or not out.value:
                raise OSError("no speakers")
            return _Com(out.value)
        devices = new(lambda out: ole32.CoCreateInstance(
            ctypes.byref(GUID.of("BCDE0395-E52F-467C-8E3D-C4579291692E")), None, 0x17,
            ctypes.byref(GUID.of("A95664D2-9614-4F35-A746-DE8DB63617E6")), out))
        device = new(lambda out: devices.call(4, 0, 1, out, types=(ctypes.c_int, ctypes.c_int, ptr)))
        self._v = new(lambda out: device.call(3, ctypes.byref(GUID.of("5CDF2C82-841E-4546-9722-0CF74078229A")), 0x17, None, out,
                                              types=(ptr, wintypes.DWORD, ptr, ptr)))

    @property
    def level(self) -> int:
        f = ctypes.c_float()
        self._v.call(9, ctypes.byref(f), types=(ctypes.c_void_p,))
        return round(f.value * 100)

    @level.setter
    def level(self, percent: int) -> None:
        self._v.call(7, ctypes.c_float(min(100, max(0, percent)) / 100), None, types=(ctypes.c_float, ctypes.c_void_p))

    @property
    def muted(self) -> bool:
        b = wintypes.BOOL()
        self._v.call(15, ctypes.byref(b), types=(ctypes.c_void_p,))
        return bool(b.value)

    @muted.setter
    def muted(self, on: bool) -> None:
        self._v.call(14, int(on), None, types=(wintypes.BOOL, ctypes.c_void_p))


def _front() -> int | None:
    return user32.GetForegroundWindow()


def _to_front(hwnd: int) -> bool:
    h = wintypes.HWND(hwnd)
    if user32.IsIconic(h):
        user32.ShowWindow(h, SW_RESTORE)
    user32.keybd_event(VK_ALT, 0, 0, 0)              # Windows only lets the app you're using hand over the front
    user32.SetForegroundWindow(h)
    user32.keybd_event(VK_ALT, 0, 2, 0)
    time.sleep(.05)
    return user32.GetForegroundWindow() == hwnd


def _brightness(value: str) -> bool:
    """"40", "+20" or "-20". Laptop screens only."""
    start = "$b+" if value[0] in "+-" else ""
    script = ("$ErrorActionPreference='Stop';"
              "$m=Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods|Select-Object -First 1;"
              "$b=(Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness|Select-Object -First 1).CurrentBrightness;"
              f"$v=[Math]::Max(5,[Math]::Min(100,{start}({int(value)})));"
              "Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness "
              "-Arguments @{Timeout=[uint32]0;Brightness=[byte]$v}|Out-Null")
    try:
        return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], timeout=8,
                              creationflags=0x08000000, capture_output=True).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def folder_name(name: str) -> str:
    name = re.sub(r"\s+", " ", _BAD_NAME.sub(" ", name)).strip(" .")[:80].strip(" .")
    return "" if _RESERVED.match(name) else name


def _screenshot() -> tuple[bool, str, dict]:
    from PySide6.QtGui import QGuiApplication
    from features.launcher import FOLDERS, known_folder
    folder = Path(known_folder(FOLDERS["pictures"]) or Path.home()) / "Screenshots"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"Bofrot {datetime.now():%Y-%m-%d %H.%M.%S}.png"
    shot = QGuiApplication.primaryScreen().grabWindow(0)
    ok = not shot.isNull() and shot.save(str(path))
    return ok, "pc_shot" if ok else "pc_failed", {}


def do(action: str) -> tuple[bool, str, dict[str, str]]:
    """Carry out "volume:40", "close:chrome"... Returns (worked, line, words for the line)."""
    what, _, arg = action.partition(":")
    said = {"what": re.sub(r"[{}]", "", arg) if arg != "this" else "that window"}
    try:
        if what == "volume":
            out = Speakers()
            if arg in ("mute", "unmute"):
                out.muted = arg == "mute"
                return out.muted == (arg == "mute"), f"pc_{arg}", {}
            out.muted = False
            out.level = out.level + int(arg) if arg[0] in "+-" else int(arg)
            return True, {"+": "pc_louder", "-": "pc_quieter"}.get(arg[0], "pc_volume"), {"level": str(out.level)}
        if what == "brightness":
            ok = _brightness(arg)
            return ok, "pc_bright" if ok else "pc_no_bright", {}
        if what in ("desktop", "undesktop"):
            import comtypes.client
            shell = comtypes.client.CreateObject("Shell.Application")
            if what == "desktop":
                shell.MinimizeAll()
            else:
                shell.UndoMinimizeALL()
            return True, f"pc_{what}", {}
        if what == "lock":
            ok = bool(user32.LockWorkStation())
            return ok, "pc_lock" if ok else "pc_failed", {}
        if what == "shot":
            return _screenshot()
        if what == "folder":
            from features.launcher import FOLDERS, known_folder
            name, desk = folder_name(arg), known_folder(FOLDERS["desktop"])
            if not name or not desk:
                return False, "pc_failed", {}
            try:
                (Path(desk) / name).mkdir()
            except FileExistsError:
                return False, "pc_folder_exists", {"what": re.sub(r"[{}]", "", name)}
            return True, "pc_folder", {"what": re.sub(r"[{}]", "", name)}
        hits = pick(arg, windows())                   # the rest is about a window
        if not hits:
            return False, "pc_no_window", said
        if what == "close":
            for w in hits:
                user32.PostMessageW(wintypes.HWND(w.hwnd), WM_CLOSE, 0, 0)
            return True, "pc_close", said
        if what == "front":
            return (True, "pc_front", said) if _to_front(hits[0].hwnd) else (False, "pc_failed", {})
        how = {"min": SW_MINIMIZE, "max": SW_MAXIMIZE}[what]
        for w in hits if what == "min" else hits[:1]:
            user32.ShowWindow(wintypes.HWND(w.hwnd), how)
        return True, f"pc_{what}", said
    except Exception as e:                            # a COM hiccup or a full disk: he says it didn't work
        print(f"Bofrot: couldn't do {what}: {type(e).__name__}")
        return False, "pc_failed", {}


if sys.platform == "darwin":
    from mac.pc import do, front as _front, windows  # noqa: F811
