"""v2: quick launcher. "open VS Code", "open Downloads", "open calculator".

Folders are your known folders; apps are found from the Start menu's shortcuts
(yours and everyone's), so anything you installed normally can be opened by
name. Nothing is run that isn't a Start menu shortcut, a known folder or a
built-in Windows tool.
"""
from __future__ import annotations

import sys
import os
import re
import time
from pathlib import Path

# Built-in Windows tools: name -> what to start.
BUILT_IN = {
    "calculator": "calc.exe", "calc": "calc.exe", "notepad": "notepad.exe", "paint": "mspaint.exe",
    "task manager": "taskmgr.exe", "file explorer": "explorer.exe", "explorer": "explorer.exe",
    "files": "explorer.exe", "command prompt": "cmd.exe", "cmd": "cmd.exe", "powershell": "powershell.exe",
    "terminal": "wt.exe", "windows terminal": "wt.exe", "settings": "ms-settings:", "control panel": "control.exe",
    "snipping tool": "ms-screenclip:", "camera": "microsoft.windows.camera:", "clock": "ms-clock:",
    "alarms": "ms-clock:", "store": "ms-windows-store:", "microsoft store": "ms-windows-store:",
}
# Other names people use for apps.
ALIASES = {
    "vs code": "visual studio code", "vscode": "visual studio code", "code": "visual studio code",
    "chrome": "google chrome", "word": "word", "excel": "excel", "powerpoint": "powerpoint",
    "edge": "microsoft edge", "teams": "microsoft teams", "obs": "obs studio", "vlc": "vlc media player",
}
# Known folders: name -> Windows known-folder GUID (or a special path).
FOLDERS = {
    "downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
    "documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}", "my documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",
    "desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
    "pictures": "{33E28130-4E1E-4676-835A-98395C3BC3BB}", "photos folder": "{33E28130-4E1E-4676-835A-98395C3BC3BB}",
    "music": "{4BD8D571-6D19-48D3-BE97-422220080E43}", "videos": "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}",
    "recycle bin": "shell:RecycleBinFolder", "bin": "shell:RecycleBinFolder",
    "home": "~", "my files": "~",
}
_CACHE: tuple[float, dict[str, str]] | None = None
CACHE_S = 600


def norm(text: str) -> str:
    text = re.sub(r"[^a-z0-9+#]+", " ", text.lower())
    text = re.sub(r"\b(?:the|app|application|program|folder|my)\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def known_folder(guid: str) -> str | None:
    if guid.startswith("shell:"):
        return guid
    if guid == "~":
        return str(Path.home())
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(guid), ctypes.byref(g))
        out = ctypes.c_wchar_p()
        ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(out))
        path = out.value
        ctypes.windll.ole32.CoTaskMemFree(out)
        return path
    except Exception:
        return None


def start_menu_dirs() -> list[Path]:
    dirs = []
    for env in ("ProgramData", "APPDATA"):
        base = os.environ.get(env)
        if base:
            dirs.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    return dirs


def shortcuts() -> dict[str, str]:
    """Start menu apps: normalised name -> .lnk path (cached for a few minutes)."""
    global _CACHE
    now = time.monotonic()
    if _CACHE and now - _CACHE[0] < CACHE_S:
        return _CACHE[1]
    found: dict[str, str] = start_menu() if sys.platform == "darwin" else {}
    for d in start_menu_dirs():
        if not d.is_dir():
            continue
        for lnk in d.rglob("*.lnk"):
            name = norm(lnk.stem)
            if not name or any(w in name for w in ("uninstall", "readme", "help", "documentation", "release notes")):
                continue
            found.setdefault(name, str(lnk))
    _CACHE = (now, found)
    return found


def is_web_app(path: str) -> bool:
    """A browser "install this site" shortcut (Chrome Apps, Edge Apps): it just opens the site."""
    parts = {part.lower() for part in Path(path).parts}
    return bool(parts & {"chrome apps", "edge apps", "brave apps"})


def find_app(query: str, apps: dict[str, str]) -> tuple[str, str] | None:
    """Best Start menu match for `query`: (name, path)."""
    q = norm(query)
    q = ALIASES.get(q, q)
    if not q:
        return None
    if q in apps:
        return q, apps[q]
    words = q.split()
    # Every word of the query appears in the name: prefer the shortest such name.
    hits = [n for n in apps if all(re.search(rf"\b{re.escape(w)}", n) for w in words)]
    if hits:
        best = min(hits, key=len)
        return best, apps[best]
    return None


RUNS = {".exe", ".bat", ".cmd", ".com", ".ps1", ".msi", ".vbs", ".js", ".jse", ".wsf", ".scr", ".reg", ".hta", ".jar",
        ".py", ".pyw"}


def on_desktop(query: str, folders: list[Path] | None = None) -> tuple[str, str] | None:
    """A folder, document or shortcut on your desktop: (name, path). Never a bare program or script."""
    q = norm(query)
    if folders is None:
        folders = [Path(p) for p in (known_folder(FOLDERS["desktop"]), os.path.expandvars("%PUBLIC%/Desktop")) if p]
    items = []
    for folder in folders:
        try:
            items += [p for p in folder.iterdir() if (p.suffix.lower() not in RUNS or p.is_dir()) and not p.name.startswith((".", "~"))
                      and p.name.lower() != "desktop.ini"]
        except OSError:
            continue
    names = [(norm(re.sub(r"\s*-\s*shortcut$", "", p.name if p.is_dir() else p.stem, flags=re.I)), p) for p in items]
    for test in (lambda n: n == q, lambda n: n.startswith(q + " "), lambda n: f" {q} " in f" {n} "):
        hits = [p for n, p in names if q and test(n)]
        if hits:
            best = min(hits, key=lambda p: len(p.name))
            return (best.name if best.is_dir() else best.stem), str(best)
    return None


def resolve(query: str, apps: dict[str, str] | None = None) -> tuple[str, str, str] | None:
    """What "open <query>" should start: (kind, display name, target), or None.
    kind is "folder", "tool" or "app"."""
    q = norm(query)
    raw = query.strip().lower()
    for key in (raw, q):
        if key in FOLDERS:
            path = known_folder(FOLDERS[key])
            if path:
                return "folder", key.title() if key != "bin" else "Recycle Bin", path
    for key in (raw, q):
        if key in BUILT_IN:
            return "tool", key.title(), BUILT_IN[key]
    hit = find_app(query, shortcuts() if apps is None else apps)
    if hit:
        name, path = hit
        return "app", Path(path).stem, path
    return None


def launch(target: str) -> None:
    os.startfile(target)          # a folder, a Start menu shortcut, a built-in tool or a ms- URI


if sys.platform == "darwin":
    from mac.system import FOLDERS, applications as start_menu, known_folder, launch  # noqa: F811
    BUILT_IN = {}
    RUNS |= {".command", ".sh", ".scpt", ".tool", ".workflow", ".pkg", ".dmg", ""}
