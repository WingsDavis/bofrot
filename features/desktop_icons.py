"""v2: where your desktop icons are, and moving them about.

Uses the Windows shell's own interface to the desktop (IFolderView), the same thing
that happens when you drag an icon with the mouse. It only changes where an icon
*sits*: files and folders are never opened, renamed, moved or deleted.

Positions are in physical pixels on the desktop's own window. Call from the UI
thread (Qt has set up COM there). Everything returns None/False/[] on failure.
"""
from __future__ import annotations

import sys
import ctypes
import re
from ctypes import wintypes
from dataclasses import dataclass

if sys.platform == "win32":
    ole32, shell32, shlwapi, user32 = (ctypes.windll.ole32, ctypes.windll.shell32, ctypes.windll.shlwapi,
                                       ctypes.windll.user32)
SVGIO_ALLVIEW = 2
SVSI_POSITIONITEM = 0x80
FWF_AUTOARRANGE, FWF_SNAPTOGRID = 0x1, 0x4
SHGDN_NORMAL, SHGDN_FORPARSING = 0, 0x8000


class GUID(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    @classmethod
    def of(cls, text: str) -> "GUID":
        g = cls()
        ole32.CLSIDFromString(ctypes.c_wchar_p("{" + text + "}"), ctypes.byref(g))
        return g


class VARIANT(ctypes.Structure):
    _fields_ = [("vt", wintypes.WORD), ("r1", wintypes.WORD), ("r2", wintypes.WORD), ("r3", wintypes.WORD),
                ("val", ctypes.c_longlong), ("val2", ctypes.c_longlong)]


class _Com:
    """A COM interface pointer, called by method number."""

    def __init__(self, ptr: int) -> None:
        self.ptr = ptr

    def call(self, index: int, *args, types: tuple = ()) -> int:
        table = ctypes.cast(self.ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[index])
        hr = fn(self.ptr, *args)
        if hr < 0:
            raise OSError(f"shell call {index} failed: {hr & 0xffffffff:#x}")
        return hr

    def query(self, iid: str) -> "_Com":
        return self.get(0, iid)

    def get(self, index: int, iid: str) -> "_Com":
        """A method taking (REFIID, void**)."""
        out = ctypes.c_void_p()
        self.call(index, ctypes.byref(GUID.of(iid)), ctypes.byref(out), types=(ctypes.c_void_p, ctypes.c_void_p))
        return _Com(out.value)

    def __del__(self) -> None:
        if self.ptr:
            table = ctypes.cast(self.ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(self.ptr)
            self.ptr = None


@dataclass
class Icon:
    key: str            # its full path (or "::{...}" for things like the Recycle Bin)
    name: str           # as shown under it
    x: int              # top left of its cell, physical pixels on the desktop window
    y: int


class Desktop:
    """One look at the desktop. Make a new one each time you need it (Explorer can restart)."""
    snaps = True                # a moved icon jumps to the grid after 0.3 s

    def __init__(self) -> None:
        ole32.CoInitialize(None)
        out = ctypes.c_void_p()
        hr = ole32.CoCreateInstance(ctypes.byref(GUID.of("9BA05972-F6A8-11CF-A442-00A0C90A8F39")), None, 0x17,
                                    ctypes.byref(GUID.of("85CB6900-4D95-11CF-960C-0080C7F4EE85")), ctypes.byref(out))
        if hr < 0:
            raise OSError("no shell windows")
        windows = _Com(out.value)
        where, root, hwnd, found = VARIANT(vt=3, val=0), VARIANT(), ctypes.c_long(), ctypes.c_void_p()
        windows.call(15, ctypes.byref(where), ctypes.byref(root), 8, ctypes.byref(hwnd), 1, ctypes.byref(found),
                     types=(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
                            ctypes.c_void_p))
        if not found.value:
            raise OSError("no desktop window")
        provider = _Com(found.value).query("6D5140C1-7436-11CE-8034-00AA006009FA")
        out = ctypes.c_void_p()
        provider.call(3, ctypes.byref(GUID.of("4C96BE40-915C-11CF-99D3-00AA004AE837")),
                      ctypes.byref(GUID.of("000214E2-0000-0000-C000-000000000046")), ctypes.byref(out),
                      types=(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p))
        browser = _Com(out.value)
        out = ctypes.c_void_p()
        browser.call(15, ctypes.byref(out), types=(ctypes.c_void_p,))
        shell_view = _Com(out.value)
        self._view = shell_view.query("1AF3A467-214F-4298-908E-06B03E0B39F9")             # IFolderView2
        self._folder = self._view.get(5, "000214E6-0000-0000-C000-000000000046")           # IShellFolder
        hwnd = wintypes.HWND()
        shell_view.call(3, ctypes.byref(hwnd), types=(ctypes.c_void_p,))
        user32.FindWindowExW.restype = wintypes.HWND
        self.hwnd = user32.FindWindowExW(hwnd, None, "SysListView32", None) or hwnd.value

    # ----- looking ------------------------------------------------------------------------
    @property
    def auto_arranged(self) -> bool:
        """Windows is keeping the icons in order: one that's moved would jump straight back."""
        flags = wintypes.DWORD()
        self._view.call(25, ctypes.byref(flags), types=(ctypes.c_void_p,))
        return bool(flags.value & FWF_AUTOARRANGE)

    def icon_size(self) -> int:
        """Physical pixels."""
        mode, size = ctypes.c_int(), ctypes.c_int()
        self._view.call(36, ctypes.byref(mode), ctypes.byref(size), types=(ctypes.c_void_p, ctypes.c_void_p))
        return round((size.value or 48) * (user32.GetDpiForWindow(self.hwnd) or 96) / 96)

    def in_sight(self, x: int, y: int) -> bool:
        """Is the desktop itself showing at this point (physical screen pixels), not some window?
        Bofrot's own windows don't count."""
        hwnd, seen = user32.GetTopWindow(None), ctypes.create_unicode_buffer(64)
        rect, pid, cloaked = wintypes.RECT(), wintypes.DWORD(), wintypes.DWORD()
        while hwnd:
            if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
                user32.GetWindowRect(hwnd, ctypes.byref(rect))
                if rect.left <= x < rect.right and rect.top <= y < rect.bottom:
                    user32.GetClassNameW(hwnd, seen, 64)
                    if seen.value in ("Progman", "WorkerW"):
                        return True
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
                    through = user32.GetWindowLongW(hwnd, -20) & 0x20                 # WS_EX_TRANSPARENT
                    if pid.value != ctypes.windll.kernel32.GetCurrentProcessId() and not cloaked.value and not through:
                        return False
            hwnd = user32.GetWindow(hwnd, 2)
        return False

    def spacing(self) -> tuple[int, int]:
        p = wintypes.POINT()
        self._view.call(12, ctypes.byref(p), types=(ctypes.c_void_p,))
        return p.x, p.y

    def origin(self) -> tuple[int, int]:
        """Where the desktop window's top left is on the screen, in physical pixels."""
        p = wintypes.POINT(0, 0)
        user32.ClientToScreen(wintypes.HWND(self.hwnd), ctypes.byref(p))
        return p.x, p.y

    def _name(self, pidl: ctypes.c_void_p, flags: int) -> str:
        strret = (ctypes.c_ubyte * 272)()
        self._folder.call(11, pidl, flags, ctypes.byref(strret), types=(ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p))
        buf = ctypes.create_unicode_buffer(1024)
        shlwapi.StrRetToBufW(ctypes.byref(strret), pidl, buf, 1024)
        return buf.value

    def _each(self):
        n = ctypes.c_int()
        self._view.call(7, SVGIO_ALLVIEW, ctypes.byref(n), types=(wintypes.UINT, ctypes.c_void_p))
        for i in range(n.value):
            pidl = ctypes.c_void_p()
            self._view.call(6, i, ctypes.byref(pidl), types=(ctypes.c_int, ctypes.c_void_p))
            try:
                yield pidl
            finally:
                ole32.CoTaskMemFree(pidl)

    def _position(self, pidl: ctypes.c_void_p) -> tuple[int, int]:
        p = wintypes.POINT()
        self._view.call(11, pidl, ctypes.byref(p), types=(ctypes.c_void_p, ctypes.c_void_p))
        return p.x, p.y

    def icons(self) -> list[Icon]:
        return [Icon(self._name(pidl, SHGDN_FORPARSING), self._name(pidl, SHGDN_NORMAL), *self._position(pidl))
                for pidl in self._each()]

    # ----- moving ---------------------------------------------------------------------------
    def move(self, key: str, x: int, y: int) -> tuple[int, int] | None:
        """Put an icon somewhere else on the desktop. Returns where it ended up (Windows may
        snap it to the grid), or None if it isn't there any more."""
        for pidl in self._each():
            if self._name(pidl, SHGDN_FORPARSING) == key:
                items, point = (ctypes.c_void_p * 1)(pidl.value), wintypes.POINT(int(x), int(y))
                self._view.call(16, 1, ctypes.byref(items), ctypes.byref(point), SVSI_POSITIONITEM,
                                types=(wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD))
                return self._position(pidl)
        return None


if sys.platform == "win32":
    user32.GetTopWindow.restype = user32.GetWindow.restype = wintypes.HWND
    for _f in (user32.GetWindow, user32.IsWindowVisible, user32.IsIconic, user32.GetWindowRect, user32.GetClassNameW,
               user32.GetWindowThreadProcessId, user32.GetWindowLongW, ctypes.windll.dwmapi.DwmGetWindowAttribute):
        _f.argtypes = None                   # handles are small enough to pass as plain ints
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]


def find(icons: list[Icon], wanted: str) -> Icon | None:
    """The icon you mean: exact name first, then starts with, then contains."""
    want = re.sub(r"[^a-z0-9]+", " ", wanted.lower()).strip()
    names = [(re.sub(r"[^a-z0-9]+", " ", i.name.lower()).strip(), i) for i in icons]
    for test in (lambda n: n == want, lambda n: n.startswith(want), lambda n: f" {want} " in f" {n} "):
        hits = [i for n, i in names if want and test(n)]
        if hits:
            return min(hits, key=lambda i: len(i.name))
    return None


def free_cell(icons: list[Icon], spacing: tuple[int, int], size: tuple[int, int],
              near: tuple[float, float]) -> tuple[int, int] | None:
    """The empty grid cell closest to `near` (fractions of the desktop, 0..1)."""
    sx, sy = max(1, spacing[0]), max(1, spacing[1])
    ox, oy = (min(i.x for i in icons) % sx, min(i.y for i in icons) % sy) if icons else (0, 0)
    taken = {(round((i.x - ox) / sx), round((i.y - oy) / sy)) for i in icons}
    cols, rows = int((size[0] - ox) // sx), int((size[1] - oy) // sy)
    cells = [(c, r) for c in range(cols) for r in range(rows) if (c, r) not in taken]
    if not cells:
        return None
    c, r = min(cells, key=lambda q: ((q[0] - near[0] * (cols - 1)) * sx) ** 2 + ((q[1] - near[1] * (rows - 1)) * sy) ** 2)
    return ox + c * sx, oy + r * sy


def desktop() -> Desktop | None:
    try:
        return Desktop()
    except (OSError, ValueError):
        return None


if sys.platform == "darwin":
    from mac.icons import MacDesktop as Desktop  # noqa: F811
