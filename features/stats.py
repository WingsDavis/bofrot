"""System stats: CPU, RAM and battery, straight from Windows (no extra packages).

  CPU      GetSystemTimes, compared between two samples
  RAM      GlobalMemoryStatusEx
  battery  GetSystemPowerStatus

Each reading is one cheap system call; the app samples every few seconds.
The watchers turn readings into events (battery low/critical, CPU hot) and
are pure logic, so they're easy to test.
"""
from __future__ import annotations

import ctypes
import sys
from collections import deque
from ctypes import wintypes
from dataclasses import dataclass


@dataclass
class Battery:
    percent: int
    plugged: bool
    seconds_left: int | None       # None when charging or unknown


@dataclass
class Snapshot:
    cpu: float                     # 0..100, over the last sample period
    ram: float                     # 0..100
    ram_used_gb: float
    ram_total_gb: float
    battery: Battery | None        # None on a desktop PC


# ----- readings ----------------------------------------------------------------------------

class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


class _POWERSTATUS(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]


def _filetime(ft: wintypes.FILETIME) -> int:
    return (ft.dwHighDateTime << 32) | ft.dwLowDateTime


def cpu_times() -> tuple[int, int]:
    """(busy, total) in 100 ns units since boot, all cores."""
    idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
    if sys.platform != "win32" or not ctypes.windll.kernel32.GetSystemTimes(
            ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        return 0, 0
    total = _filetime(kernel) + _filetime(user)        # kernel time includes idle time
    return total - _filetime(idle), total


def memory() -> tuple[float, float, float]:
    """(percent used, used GB, total GB)"""
    m = _MEMORYSTATUSEX()
    m.dwLength = ctypes.sizeof(m)
    if sys.platform != "win32" or not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return 0.0, 0.0, 0.0
    total = m.ullTotalPhys / 2**30
    used = (m.ullTotalPhys - m.ullAvailPhys) / 2**30
    return (used / total * 100 if total else 0.0), used, total


def battery() -> Battery | None:
    s = _POWERSTATUS()
    if sys.platform != "win32" or not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
        return None
    if s.BatteryFlag == 128 or s.BatteryFlag == 255 or s.BatteryLifePercent == 255:
        return None                                    # no battery, or unknown
    plugged = s.ACLineStatus == 1
    left = None if plugged or s.BatteryLifeTime == 0xFFFFFFFF else int(s.BatteryLifeTime)
    return Battery(int(s.BatteryLifePercent), plugged, left)


class Sampler:
    """Takes a snapshot each call; CPU is the average since the previous call."""

    def __init__(self) -> None:
        self._last = cpu_times()
        self.latest: Snapshot | None = None

    def sample(self) -> Snapshot:
        busy, total = cpu_times()
        b0, t0 = self._last
        self._last = (busy, total)
        cpu = (busy - b0) / (total - t0) * 100 if total > t0 else 0.0
        ram, used, tot = memory()
        self.latest = Snapshot(max(0.0, min(100.0, cpu)), ram, used, tot, battery())
        return self.latest


# ----- watchers (pure logic) ------------------------------------------------------------------

LOW, CRITICAL = 20, 10


class BatteryWatch:
    """Warn once when the battery drops below 20% (and again below 10%) while unplugged.

    Events: "low", "critical", "saved" (plugged in after a warning).
    """

    def __init__(self) -> None:
        self.warned: str | None = None      # None, "low" or "critical"

    @property
    def state(self) -> str | None:
        return self.warned

    def update(self, b: Battery | None) -> str | None:
        if b is None:
            return None
        if b.plugged:
            if self.warned:
                self.warned = None
                return "saved"
            return None
        if b.percent < CRITICAL and self.warned != "critical":
            self.warned = "critical"
            return "critical"
        if b.percent < LOW and self.warned is None:
            self.warned = "low"
            return "low"
        if b.percent >= LOW + 5:
            self.warned = None              # e.g. a fresh battery swapped in
        return None


class PlugWatch:
    """v2 unplugged mode: notices the charger being pulled out or plugged back in.

    Events: "unplugged", "plugged". The first reading only sets the scene (no
    event for "you started Bofrot on battery").
    """

    def __init__(self) -> None:
        self.plugged: bool | None = None

    @property
    def on_battery(self) -> bool:
        return self.plugged is False

    def update(self, b: Battery | None) -> str | None:
        if b is None:
            return None
        before, self.plugged = self.plugged, b.plugged
        if before is None or before == b.plugged:
            return None
        return "plugged" if b.plugged else "unplugged"


HOT_CPU, COOL_CPU = 85.0, 60.0
HOT_FOR = 60.0                              # s of high CPU before he gets hot
COOL_FOR = 30.0


class CpuWatch:
    """Hot after a minute of high CPU; cool again after half a minute of normal.

    Events: "hot", "cool".
    """

    def __init__(self, period: float) -> None:
        self.period = period                # seconds between samples
        self.hot = False
        self._recent: deque[float] = deque(maxlen=max(1, round(HOT_FOR / period)))
        self._calm = 0.0

    def update(self, cpu: float) -> str | None:
        self._recent.append(cpu)
        if not self.hot:
            full = len(self._recent) == self._recent.maxlen
            if full and sum(self._recent) / len(self._recent) >= HOT_CPU:
                self.hot, self._calm = True, 0.0
                return "hot"
            return None
        self._calm = self._calm + self.period if cpu < COOL_CPU else 0.0
        if self._calm >= COOL_FOR:
            self.hot = False
            self._recent.clear()
            return "cool"
        return None


def time_left(seconds: int | None) -> str:
    if not seconds:
        return ""
    h, m = divmod(round(seconds / 60), 60)
    if h and m:
        return f"{h} hour{'s' if h > 1 else ''} {m} min"
    if h:
        return f"{h} hour{'s' if h > 1 else ''}"
    return f"{m} minute{'s' if m != 1 else ''}"


if sys.platform == "darwin":
    from mac.system import battery, cpu_times, memory  # noqa: F811
