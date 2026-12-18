"""Asking macOS about the computer: idle time, windows, battery, folders, the keychain.

Nothing here needs a permission. Window titles do (Screen Recording), so he goes without them.
"""
from __future__ import annotations

import ctypes
import os
import plistlib
import re
import subprocess
import sys
import time
from pathlib import Path

import Quartz
from AppKit import NSWorkspace

# What an app is called on a Mac -> its name in the (Windows) lists in features/windows.py.
NAMES = {"google chrome": "chrome", "safari": "chrome", "microsoft edge": "msedge", "brave browser": "brave",
         "visual studio code": "code", "xcode": "devenv", "pycharm": "pycharm64", "intellij idea": "idea64",
         "sublime text": "sublime_text", "terminal": "cmd", "iterm2": "cmd", "warp": "cmd", "ghostty": "cmd",
         "preview": "acrobat", "adobe acrobat": "acrobat", "adobe acrobat reader": "acrobat", "music": "itunes",
         "microsoft word": "winword", "pages": "winword", "microsoft excel": "excel", "numbers": "excel",
         "microsoft powerpoint": "powerpnt", "keynote": "powerpnt", "quicktime player": "vlc",
         "microsoft teams": "teams", "zoom.us": "zoom"}


def run(*args: str, text: str | None = None, timeout: float = 6) -> str | None:
    """What a built-in command printed, or None if it failed."""
    try:
        out = subprocess.run(args, input=text, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def script(source: str, timeout: float = 6) -> str | None:
    """Run some AppleScript."""
    out = run("/usr/bin/osascript", "-", text=source, timeout=timeout)
    return None if out is None else out.strip()


def quoted(text: str) -> str:
    return '"' + re.sub(r"[\x00-\x1f]", " ", text).replace("\\", "\\\\").replace('"', '\\"') + '"'


# ----- you -------------------------------------------------------------------------------------
def user_idle_seconds() -> float:
    any_input = 0xFFFFFFFF
    return float(Quartz.CGEventSourceSecondsSinceLastEventType(Quartz.kCGEventSourceStateHIDSystemState, any_input))


def key_down(code: int) -> bool:
    return bool(Quartz.CGEventSourceKeyState(Quartz.kCGEventSourceStateCombinedSessionState, code))


# ----- windows ---------------------------------------------------------------------------------
_last_app = None


def front_app():
    """The app you're using (None when it's Bofrot himself)."""
    global _last_app
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    if app is None or app.processIdentifier() == os.getpid():
        return None
    _last_app = app
    return app


def last_app():
    """The app you were using before you clicked him."""
    return _last_app if _last_app is not None and not _last_app.isTerminated() else None


def program(app) -> str:
    name = str(app.localizedName() or "").lower()
    return NAMES.get(name, name)


def _scale() -> float:
    from PySide6.QtGui import QGuiApplication
    screen = QGuiApplication.primaryScreen()
    return screen.devicePixelRatio() if screen else 1.0


def on_screen() -> list[dict]:
    """Ordinary windows you can see, front to back (number, owner and box; never titles)."""
    found = Quartz.CGWindowListCopyWindowInfo(
        Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements, Quartz.kCGNullWindowID) or []
    return [w for w in found if w.get("kCGWindowLayer") == 0 and w.get("kCGWindowAlpha", 1) > 0
            and w.get("kCGWindowOwnerPID") != os.getpid()]


def box_of(window: dict) -> tuple[float, float, float, float]:
    b = window["kCGWindowBounds"]
    return b["X"], b["Y"], b["X"] + b["Width"], b["Y"] + b["Height"]


def _screen() -> tuple[float, float, float, float]:
    b, k = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID()), _scale()
    return b.origin.x * k, b.origin.y * k, (b.origin.x + b.size.width) * k, (b.origin.y + b.size.height) * k


def foreground() -> tuple[str, str, bool] | None:
    app = front_app()
    if app is None or app.bundleIdentifier() == "com.apple.finder":
        return None
    number = front_window()
    box = window_box(number) if number is not None else None
    title = ""
    if number is not None:
        from mac import access
        if access.can_see_titles():
            title = str((_window(number) or {}).get("kCGWindowName") or "")
    return program(app) + ".exe", title, bool(box and all(abs(a - b) < 2 for a, b in zip(box, _screen())))


def front_window() -> int | None:
    app = front_app()
    if app is None:
        return None
    pid = app.processIdentifier()
    return next((int(w["kCGWindowNumber"]) for w in on_screen() if w["kCGWindowOwnerPID"] == pid
                 and w["kCGWindowBounds"]["Height"] > 80), None)


def _window(number: int) -> dict | None:
    found = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionIncludingWindow, number)
    return found[0] if found else None


def window_ok(number: int) -> bool:
    w = _window(number)
    return bool(w and w.get("kCGWindowIsOnscreen"))


def window_box(number: int) -> tuple[int, int, int, int] | None:
    """In physical pixels, like on Windows."""
    w, k = _window(number), _scale()
    return tuple(round(v * k) for v in box_of(w)) if w else None


def is_maximised(number: int) -> bool:
    box, s = window_box(number), _screen()
    return bool(box and box[2] - box[0] >= (s[2] - s[0]) - 4 and box[3] - box[1] >= (s[3] - s[1]) * .85)


# ----- how the Mac is doing ----------------------------------------------------------------------
_libc = ctypes.CDLL("/usr/lib/libSystem.dylib")
_libc.mach_host_self.restype = ctypes.c_uint
_host = _libc.mach_host_self()


def cpu_times() -> tuple[int, int]:
    ticks, n = (ctypes.c_uint * 4)(), ctypes.c_uint(4)                 # user, system, idle, nice
    if _libc.host_statistics(_host, 3, ticks, ctypes.byref(n)) != 0:
        return 0, 0
    return sum(ticks) - ticks[2], sum(ticks)


class _VM(ctypes.Structure):
    _fields_ = ([(n, ctypes.c_uint) for n in ("free", "active", "inactive", "wired")]
                + [(f"a{i}", ctypes.c_uint64) for i in range(9)]
                + [("purgeable", ctypes.c_uint), ("speculative", ctypes.c_uint)]
                + [(f"b{i}", ctypes.c_uint64) for i in range(4)]
                + [(n, ctypes.c_uint) for n in ("compressed", "throttled", "external", "internal")]
                + [("c", ctypes.c_uint64)])


def memory() -> tuple[float, float, float]:
    vm, n = _VM(), ctypes.c_uint(ctypes.sizeof(_VM) // 4)
    page, total = os.sysconf("SC_PAGE_SIZE"), os.sysconf("SC_PHYS_PAGES")
    if _libc.host_statistics64(_host, 4, ctypes.byref(vm), ctypes.byref(n)) != 0 or not total:
        return 0.0, 0.0, 0.0
    used = max(0, vm.internal - vm.purgeable) + vm.wired + vm.compressed      # what Activity Monitor calls used
    return used / total * 100, used * page / 2**30, total * page / 2**30


_battery: tuple[float, object] = (-1e9, None)


def parse_battery(text: str):
    from features.stats import Battery
    m = re.search(r"(\d+)%;\s*([^;]+);(?:\s*(\d+):(\d+) remaining)?", text)
    if not m:
        return None
    plugged = "AC Power" in text
    left = None if plugged or not m.group(3) else int(m.group(3)) * 3600 + int(m.group(4)) * 60
    return Battery(int(m.group(1)), plugged, left or None)


def battery():
    global _battery
    if time.monotonic() - _battery[0] > 20:
        _battery = time.monotonic(), parse_battery(run("/usr/bin/pmset", "-g", "batt", timeout=2) or "")
    return _battery[1]


def system_disk() -> tuple[float, float] | None:
    import shutil
    u = shutil.disk_usage(Path.home())
    return u.free / 1024 ** 3, u.free / u.total if u.total else 1.0


def removable_drives() -> dict[str, str]:
    """Drives in /Volumes that aren't the Mac's own disk (a disk image counts too)."""
    try:
        return {str(p): p.name for p in Path("/Volumes").iterdir() if not p.is_symlink() and p.is_mount()}
    except OSError:
        return {}


def ding() -> None:
    try:
        subprocess.Popen(["/usr/bin/afplay", "/System/Library/Sounds/Glass.aiff"])
    except OSError:
        pass


# ----- starting when you sign in ------------------------------------------------------------------
AGENT = Path.home() / "Library" / "LaunchAgents" / "com.ramzyq.bofrot.plist"


def startup_enabled() -> bool:
    return AGENT.exists()


def startup_set(on: bool) -> bool:
    try:
        if not on:
            AGENT.unlink(missing_ok=True)
            return True
        if getattr(sys, "frozen", False):
            if "/AppTranslocation/" in sys.executable or sys.executable.startswith("/Volumes/"):
                return False                             # still in the download: he has to be in Applications first
            command = [sys.executable]
        else:
            command = [sys.executable, str(Path(__file__).resolve().parent.parent / "main.py")]
        AGENT.parent.mkdir(parents=True, exist_ok=True)
        AGENT.write_bytes(plistlib.dumps({"Label": AGENT.stem, "ProgramArguments": command, "RunAtLoad": True}))
        return True
    except OSError:
        return False


# ----- the AI key lives in your keychain ------------------------------------------------------------
SERVICE = "Bofrot AI key"
_key: str | None = None


def protect(secret: str) -> str:
    """Put it in the login keychain; settings.json only says it's there."""
    global _key
    if not secret:
        return ""
    if not re.fullmatch(r"[\w.\-]+", secret, re.A):
        raise OSError("that doesn't look like a key")
    # (through stdin, so the key never shows up in the list of running programs)
    run("/usr/bin/security", "-i", text=f'add-generic-password -U -a bofrot -s "{SERVICE}" -w "{secret}"\n')
    _key = None
    if unprotect("keychain:") != secret:
        raise OSError("the keychain refused")
    return "keychain:"


def unprotect(stored: str) -> str:
    global _key
    if not stored or not stored.startswith("keychain:"):
        return ""
    if _key is None:
        found = run("/usr/bin/security", "find-generic-password", "-a", "bofrot", "-s", SERVICE, "-w")
        if found is None:
            return ""
        _key = found.strip()
    return _key


# ----- opening things --------------------------------------------------------------------------------
FOLDERS = {"downloads": "Downloads", "documents": "Documents", "my documents": "Documents", "desktop": "Desktop",
           "pictures": "Pictures", "photos folder": "Pictures", "music": "Music", "videos": "Movies", "movies": "Movies",
           "recycle bin": ".Trash", "bin": ".Trash", "trash": ".Trash", "home": "~", "my files": "~"}
OTHER_NAMES = {"calc": "Calculator", "task manager": "Activity Monitor", "notepad": "TextEdit", "files": "Finder",
               "file explorer": "Finder", "explorer": "Finder", "command prompt": "Terminal", "settings": "System Settings",
               "control panel": "System Settings", "store": "App Store", "snipping tool": "Screenshot", "alarms": "Clock"}


def known_folder(name: str) -> str | None:
    if name == "~":
        return str(Path.home())
    path = Path.home() / name
    return str(path) if path.is_dir() else None


def applications() -> dict[str, str]:
    """Apps by name, from the places Macs keep them."""
    from features.launcher import norm
    found: dict[str, str] = {}
    for base in ("/Applications", str(Path.home() / "Applications"), "/System/Applications",
                 "/System/Library/CoreServices/Applications"):
        for pattern in ("*.app", "*/*.app"):
            for app in Path(base).glob(pattern):
                if ".app/" not in str(app) and norm(app.stem):
                    found.setdefault(norm(app.stem), str(app))
    found.setdefault("finder", "/System/Library/CoreServices/Finder.app")
    for alias, name in OTHER_NAMES.items():
        if norm(name) in found:
            found.setdefault(alias, found[norm(name)])
    return found


def launch(target: str) -> None:
    subprocess.Popen(["/usr/bin/open", target])


# ----- other apps using the microphone (a call) ---------------------------------------------------------
_audio = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")


class _Address(ctypes.Structure):
    _fields_ = [("selector", ctypes.c_uint32), ("scope", ctypes.c_uint32), ("element", ctypes.c_uint32)]


def _code(text: str) -> int:
    return int.from_bytes(text.encode("ascii"), "big")


def _number(obj: int, what: str, kind=ctypes.c_uint32):
    value, size = kind(), ctypes.c_uint32(ctypes.sizeof(kind))
    address = _Address(_code(what), _code("glob"), 0)
    if _audio.AudioObjectGetPropertyData(obj, ctypes.byref(address), 0, None, ctypes.byref(size), ctypes.byref(value)):
        return None
    return value.value


def mic_users() -> list[str]:
    """Apps recording from a microphone right now, by bundle ID (not Bofrot). macOS 14.4 or newer."""
    from AppKit import NSRunningApplication
    address, size = _Address(_code("prs#"), _code("glob"), 0), ctypes.c_uint32(0)
    if _audio.AudioObjectGetPropertyDataSize(1, ctypes.byref(address), 0, None, ctypes.byref(size)) or not size.value:
        return []
    objects = (ctypes.c_uint32 * (size.value // 4))()
    if _audio.AudioObjectGetPropertyData(1, ctypes.byref(address), 0, None, ctypes.byref(size), objects):
        return []
    users = []
    for obj in objects:
        if not _number(obj, "piri"):                       # kAudioProcessPropertyIsRunningInput
            continue
        pid = _number(obj, "ppid", ctypes.c_int32)
        app = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid) if pid and pid != os.getpid() else None
        if app is not None and app.bundleIdentifier():      # apps only: not the Mac's own background helpers
            users.append(str(app.bundleIdentifier()))
    return users


# ----- screen brightness (built-in screens; there's no official way, so this may stop working) ---------------
def brightness(value: str) -> bool:
    try:
        ds = ctypes.CDLL("/System/Library/PrivateFrameworks/DisplayServices.framework/DisplayServices")
        get, put = ds.DisplayServicesGetBrightness, ds.DisplayServicesSetBrightness
    except (OSError, AttributeError):
        return False
    get.argtypes, put.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_float)], [ctypes.c_uint32, ctypes.c_float]
    screen, now = Quartz.CGMainDisplayID(), ctypes.c_float()
    if get(screen, ctypes.byref(now)) != 0:
        return False
    target = now.value * 100 + int(value) if value[0] in "+-" else int(value)
    return put(screen, max(5.0, min(100.0, target)) / 100) == 0
