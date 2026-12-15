"""v2: the desktop cleaner.

Sorts the loose files on your desktop into folders by type (Images,
Documents, ...). Nothing moves until you've seen the plan and said yes; it
only ever moves files, never deletes; shortcuts and folders stay put; and
every move is written down so "undo tidy" can put everything back.
"""
from __future__ import annotations

import os
import shutil
from datetime import datetime
from pathlib import Path

MESSY = 12                         # loose files on the desktop before he offers to tidy

CATEGORIES: dict[str, tuple[str, ...]] = {
    "Images": (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".heic", ".ico", ".tif", ".tiff",
               ".psd", ".ai", ".raw", ".avif"),
    "Documents": (".doc", ".docx", ".txt", ".rtf", ".odt", ".md", ".pages", ".xls", ".xlsx", ".csv", ".ods",
                  ".ppt", ".pptx", ".odp", ".key", ".epub"),
    "PDFs": (".pdf",),
    "Videos": (".mp4", ".mkv", ".mov", ".avi", ".wmv", ".webm", ".flv", ".m4v", ".3gp"),
    "Music": (".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".wma", ".opus"),
    "Archives": (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"),
    "Installers": (".exe", ".msi", ".msix", ".appx", ".apk"),
    "Code": (".py", ".js", ".ts", ".html", ".css", ".json", ".java", ".c", ".cpp", ".h", ".cs", ".php", ".rb",
             ".go", ".rs", ".ipynb", ".sql", ".sh", ".bat", ".ps1", ".xml", ".yml", ".yaml"),
}
LEAVE = (".lnk", ".url", ".ini", ".appref-ms")   # shortcuts and system files stay where they are


def desktop_folder() -> Path | None:
    """The user's desktop (wherever it lives, e.g. in OneDrive)."""
    import ctypes
    from ctypes import wintypes

    class _GUID(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
    fid = _GUID(0xB4BFCC3A, 0xDB2C, 0x424C, (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41))
    path = ctypes.c_wchar_p()
    try:
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(path)) == 0:
            try:
                return Path(path.value)
            finally:
                ctypes.windll.ole32.CoTaskMemFree(path)
    except (AttributeError, OSError):
        pass
    fallback = Path.home() / "Desktop"
    return fallback if fallback.is_dir() else None


def category_of(name: str) -> str | None:
    ext = os.path.splitext(name)[1].lower()
    if not ext or ext in LEAVE or name.lower() == "desktop.ini" or name.startswith("~$"):
        return None
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return "Other"


def loose_files(folder: Path) -> list[str]:
    """Names of the files sitting loose in `folder` that could be tidied (no folders, shortcuts or
    hidden/system files)."""
    out = []
    try:
        with os.scandir(folder) as it:
            for e in it:
                try:
                    if not e.is_file(follow_symlinks=False):
                        continue
                    attrs = getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0)
                except OSError:
                    continue
                if attrs & 0x6:                          # FILE_ATTRIBUTE_HIDDEN | SYSTEM
                    continue
                if category_of(e.name):
                    out.append(e.name)
    except OSError:
        return []
    return sorted(out, key=str.lower)


def plan(folder: Path) -> dict[str, list[str]]:
    """{"Images": ["a.png", ...], ...} for the loose files in `folder`. Nothing is touched."""
    groups: dict[str, list[str]] = {}
    for name in loose_files(folder):
        groups.setdefault(category_of(name), []).append(name)
    order = list(CATEGORIES) + ["Other"]
    return {cat: groups[cat] for cat in order if cat in groups}


def _free_name(target_dir: Path, name: str) -> Path:
    dest = target_dir / name
    stem, ext = os.path.splitext(name)
    n = 2
    while dest.exists():
        dest = target_dir / f"{stem} ({n}){ext}"
        n += 1
    return dest


def apply(folder: Path, groups: dict[str, list[str]]) -> list[dict]:
    """Move the files in `groups` into folders on `folder` (only the ones you agreed to).
    Returns the moves made, for undo. Files that vanished or are in use are skipped."""
    moves = []
    for cat, names in groups.items():
        target = folder / cat
        made = not target.exists()                        # only folders we create may be removed on undo
        for name in names:
            src = folder / name
            if not src.is_file():
                continue
            try:
                target.mkdir(exist_ok=True)
                dest = _free_name(target, name)
                shutil.move(str(src), str(dest))
            except OSError:
                continue
            moves.append({"from": str(src), "to": str(dest), "new_dir": made})
    return moves


def undo(moves: list[dict]) -> tuple[int, int]:
    """Put tidied files back. Returns (moved back, skipped). A file is skipped if it's no longer
    where it was put, or something new now has its old name."""
    back = skipped = 0
    emptied: set[Path] = set()
    for m in reversed(moves):
        src, dest = Path(m["from"]), Path(m["to"])
        if not dest.is_file() or src.exists():
            skipped += 1
            continue
        try:
            shutil.move(str(dest), str(src))
            back += 1
            if m.get("new_dir"):
                emptied.add(dest.parent)
        except OSError:
            skipped += 1
    for d in emptied:                                     # remove folders tidying made, only if now empty
        try:
            d.rmdir()
        except OSError:
            pass
    return back, skipped


def log_entry(moves: list[dict]) -> dict:
    return {"at": datetime.now().isoformat(timespec="seconds"), "moves": moves}
