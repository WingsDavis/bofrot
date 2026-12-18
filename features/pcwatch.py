"""v2: reacting to your PC.

Small watchers, each fed a reading every few seconds by the app, each
returning an event (or None) when something worth reacting to happens. The
readers that talk to Windows are kept apart from the logic so the logic can
be tested.
"""
from __future__ import annotations

import sys
import time

WOKE_GAP = 120.0              # s of wall-clock time missing between two checks = the PC was asleep


class SleepWatch:
    """The laptop was asleep (or hibernating): the wall clock jumps between two checks."""

    def __init__(self, clock=time.time) -> None:
        self._clock = clock
        self._last: float | None = None

    def update(self) -> str | None:
        now = self._clock()
        last, self._last = self._last, now
        if last is not None and now - last > WOKE_GAP:
            return "woke"
        return None


# ----- Wi-Fi / internet ------------------------------------------------------------------------

def online() -> bool | None:
    """Does Windows think there's a network connection? None if it can't say."""
    import ctypes
    from ctypes import wintypes
    try:
        flags = wintypes.DWORD()
        return bool(ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(flags), 0))
    except (AttributeError, OSError):
        return None


class NetWatch:
    """"lost" after two offline readings in a row (a blip isn't worth panicking over),
    "back" when it returns. The first reading is quiet."""

    def __init__(self) -> None:
        self.state: str | None = None          # "up" / "down"
        self._offline_count = 0

    def update(self, is_online: bool | None) -> str | None:
        if is_online is None:
            return None
        if is_online:
            self._offline_count = 0
            was, self.state = self.state, "up"
            return "back" if was == "down" else None
        self._offline_count += 1
        if self.state is None:
            self.state = "down" if self._offline_count >= 2 else None
            return None
        if self.state == "up" and self._offline_count >= 2:
            self.state = "down"
            return "lost"
        return None


# ----- disk space --------------------------------------------------------------------------------

LOW_DISK_GB = 5.0             # free space under this (or under 5%) is "low"
LOW_DISK_GAP = 6 * 3600.0     # s between two "I'm stuffed" moments


def system_disk() -> tuple[float, float] | None:
    """(free GB, free fraction) of the Windows drive."""
    import os
    import shutil
    try:
        u = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
    except OSError:
        return None
    return u.free / 1024 ** 3, u.free / u.total if u.total else 1.0


class DiskWatch:
    """"low" when the system drive is nearly full: once at most every few hours."""

    def __init__(self, clock=time.monotonic, gap: float = LOW_DISK_GAP) -> None:
        self._clock = clock
        self._gap = gap
        self._said_at: float | None = None

    def update(self, reading: tuple[float, float] | None) -> str | None:
        if reading is None:
            return None
        free_gb, frac = reading
        if free_gb >= LOW_DISK_GB and frac >= 0.05:
            return None
        now = self._clock()
        if self._said_at is not None and now - self._said_at < self._gap:
            return None
        self._said_at = now
        return "low"


# ----- USB drives ------------------------------------------------------------------------------------

def removable_drives() -> dict[str, str]:
    """{"E:": "KINGSTON", ...}: removable drives (USB sticks, SD cards) and their labels."""
    import ctypes
    out: dict[str, str] = {}
    try:
        k32 = ctypes.windll.kernel32
        mask = k32.GetLogicalDrives()
    except (AttributeError, OSError):
        return out
    old_mode = k32.SetErrorMode(1)                      # no "insert a disk" pop-ups for empty readers
    try:
        for i in range(26):
            if not mask & (1 << i):
                continue
            root = f"{chr(65 + i)}:\\"
            if k32.GetDriveTypeW(root) != 2:            # DRIVE_REMOVABLE
                continue
            label = ctypes.create_unicode_buffer(261)
            if not k32.GetVolumeInformationW(root, label, 261, None, None, None, None, 0):
                continue                                # an empty card reader
            out[root[:2]] = label.value
    finally:
        k32.SetErrorMode(old_mode)
    return out


class UsbWatch:
    """Returns (drive, label) for a drive that wasn't there last time. The first reading is quiet."""

    def __init__(self) -> None:
        self._known: set[str] | None = None

    def update(self, drives: dict[str, str]) -> tuple[str, str] | None:
        known, self._known = self._known, set(drives)
        if known is None:
            return None
        new = sorted(set(drives) - known)
        return (new[0], drives[new[0]]) if new else None


# ----- loud volume -------------------------------------------------------------------------------

LOUD_LEVEL = 0.8              # master volume at or above this...
LOUD_PEAK = 0.3               # ...while this loud a sound is playing
LOUD_GAP = 15 * 60.0          # s between two "too loud!" moments

_audio = None                 # (IAudioEndpointVolume, IAudioMeterInformation), made once


def _audio_interfaces():
    global _audio
    if _audio is not None:
        return _audio
    import ctypes
    from ctypes import HRESULT, POINTER, c_float, c_uint, c_void_p
    from ctypes.wintypes import BOOL, DWORD

    import comtypes
    from comtypes import COMMETHOD, GUID, IUnknown

    class IAudioEndpointVolume(IUnknown):
        _iid_ = GUID("{5CDF2C82-841E-4546-9722-0CF74078229A}")
        _methods_ = [
            COMMETHOD([], HRESULT, "RegisterControlChangeNotify", (["in"], c_void_p)),
            COMMETHOD([], HRESULT, "UnregisterControlChangeNotify", (["in"], c_void_p)),
            COMMETHOD([], HRESULT, "GetChannelCount", (["out"], POINTER(c_uint))),
            COMMETHOD([], HRESULT, "SetMasterVolumeLevel", (["in"], c_float), (["in"], c_void_p)),
            COMMETHOD([], HRESULT, "SetMasterVolumeLevelScalar", (["in"], c_float), (["in"], c_void_p)),
            COMMETHOD([], HRESULT, "GetMasterVolumeLevel", (["out"], POINTER(c_float))),
            COMMETHOD([], HRESULT, "GetMasterVolumeLevelScalar", (["out"], POINTER(c_float))),
            COMMETHOD([], HRESULT, "SetChannelVolumeLevel", (["in"], c_uint), (["in"], c_float), (["in"], c_void_p)),
            COMMETHOD([], HRESULT, "SetChannelVolumeLevelScalar", (["in"], c_uint), (["in"], c_float),
                      (["in"], c_void_p)),
            COMMETHOD([], HRESULT, "GetChannelVolumeLevel", (["in"], c_uint), (["out"], POINTER(c_float))),
            COMMETHOD([], HRESULT, "GetChannelVolumeLevelScalar", (["in"], c_uint), (["out"], POINTER(c_float))),
            COMMETHOD([], HRESULT, "SetMute", (["in"], BOOL), (["in"], c_void_p)),
            COMMETHOD([], HRESULT, "GetMute", (["out"], POINTER(BOOL))),
        ]

    class IAudioMeterInformation(IUnknown):
        _iid_ = GUID("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")
        _methods_ = [COMMETHOD([], HRESULT, "GetPeakValue", (["out"], POINTER(c_float)))]

    class IMMDevice(IUnknown):
        _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
        _methods_ = [COMMETHOD([], HRESULT, "Activate", (["in"], POINTER(GUID)), (["in"], DWORD),
                               (["in"], c_void_p), (["out"], POINTER(POINTER(IUnknown))))]

    class IMMDeviceEnumerator(IUnknown):
        _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        _methods_ = [
            COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], c_uint), (["in"], DWORD),
                      (["out"], POINTER(c_void_p))),
            COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], c_uint), (["in"], c_uint),
                      (["out"], POINTER(POINTER(IMMDevice)))),
        ]

    CLSCTX_ALL = 23
    enum = comtypes.CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), IMMDeviceEnumerator,
                                     CLSCTX_ALL)
    device = enum.GetDefaultAudioEndpoint(0, 1)          # eRender, eMultimedia
    vol = device.Activate(ctypes.byref(IAudioEndpointVolume._iid_), CLSCTX_ALL, None)
    meter = device.Activate(ctypes.byref(IAudioMeterInformation._iid_), CLSCTX_ALL, None)
    _audio = (vol.QueryInterface(IAudioEndpointVolume), meter.QueryInterface(IAudioMeterInformation))
    return _audio


def loudness() -> tuple[float, float] | None:
    """(master volume 0..1, current peak 0..1) of the speakers; volume 0 if muted. None if unknown."""
    global _audio
    try:
        vol, meter = _audio_interfaces()
        level = 0.0 if vol.GetMute() else float(vol.GetMasterVolumeLevelScalar())
        return level, float(meter.GetPeakValue())
    except Exception:
        _audio = None                                   # the default device may have changed: retry later
        return None


class VolumeWatch:
    """"loud" after two readings in a row of high volume with loud sound playing."""

    def __init__(self, clock=time.monotonic, gap: float = LOUD_GAP) -> None:
        self._clock = clock
        self._gap = gap
        self._count = 0
        self._said_at: float | None = None

    def update(self, reading: tuple[float, float] | None) -> str | None:
        if reading is None:
            return None
        level, peak = reading
        self._count = self._count + 1 if level >= LOUD_LEVEL and peak >= LOUD_PEAK else 0
        if self._count < 2:
            return None
        now = self._clock()
        if self._said_at is not None and now - self._said_at < self._gap:
            return None
        self._said_at = now
        return "loud"


# ----- downloads ---------------------------------------------------------------------------------

PARTIAL = (".crdownload", ".part", ".partial", ".opdownload", ".download")
BIG_DOWNLOAD = 10 * 1024 * 1024          # bytes: smaller downloads come and go without a fuss


def downloads_folder() -> str | None:
    """The user's Downloads folder (wherever they moved it)."""
    import ctypes
    import os
    from ctypes import wintypes

    class _GUID(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
    fid = _GUID(0x374DE290, 0x123F, 0x4565, (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B))
    path = ctypes.c_wchar_p()
    try:
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(path)) == 0:
            try:
                return path.value
            finally:
                ctypes.windll.ole32.CoTaskMemFree(path)
    except (AttributeError, OSError):
        pass
    fallback = os.path.join(os.path.expanduser("~"), "Downloads")
    return fallback if os.path.isdir(fallback) else None


def downloading(folder: str | None) -> int:
    """Total bytes so far of the downloads still in progress in `folder` (0 if none).
    Only file names and sizes are looked at, nothing is opened."""
    import os
    if not folder:
        return 0
    total = 0
    try:
        with os.scandir(folder) as it:
            for entry in it:
                if entry.name.lower().endswith(PARTIAL):
                    try:
                        total += entry.stat().st_size
                    except OSError:
                        pass
    except OSError:
        return 0
    return total


class DownloadWatch:
    """"start" once a big download has been going for two readings, "done" when it's finished."""

    def __init__(self) -> None:
        self.active = False
        self._seen = 0

    def update(self, partial_bytes: int) -> str | None:
        if partial_bytes > 0:
            self._seen += 1
            if not self.active and self._seen >= 2 and partial_bytes >= BIG_DOWNLOAD:
                self.active = True
                return "start"
            return None
        self._seen = 0
        if self.active:
            self.active = False
            return "done"
        return None


# ----- away from the PC ------------------------------------------------------------------------------

AWAY_NOTE = 20 * 60.0         # s away before he leaves you a note


class AwayWatch:
    """Notices you coming back after a long time away (idle, locked or asleep):
    returns how many seconds you were gone."""

    def __init__(self, clock=time.time, away: float = AWAY_NOTE) -> None:
        self._clock = clock
        self._away = away
        self._last_input: float | None = None

    def update(self, idle_seconds: float) -> float | None:
        now = self._clock()
        last_input = now - idle_seconds
        before, self._last_input = self._last_input, last_input
        if before is None or idle_seconds > 5:
            return None
        gone = last_input - before                    # the gap between your last two touches
        return gone if gone >= self._away else None


def away_text(seconds: float) -> str:
    m = int(seconds // 60)
    if m < 60:
        return f"{m} minutes"
    h, m = divmod(m, 60)
    if h >= 24:
        d = h // 24
        return "a whole day" if d == 1 else f"{d} days"
    hs = "an hour" if h == 1 else f"{h} hours"
    return f"{hs} and {m} minutes" if 10 <= m <= 50 else hs


# ----- the Recycle Bin -----------------------------------------------------------------------------------

def recycle_bin_count() -> int | None:
    """How many items are in the Recycle Bin (all drives). None if Windows won't say."""
    import ctypes
    from ctypes import wintypes

    class SHQUERYRBINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]
    info = SHQUERYRBINFO()
    info.cbSize = ctypes.sizeof(info)
    try:
        if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) != 0:
            return None
    except (AttributeError, OSError):
        return None
    return int(info.i64NumItems)


class RecycleWatch:
    """Returns how many items there were when the Recycle Bin goes from something to empty."""

    def __init__(self) -> None:
        self._last: int | None = None

    def update(self, count: int | None) -> int | None:
        if count is None:
            return None
        last, self._last = self._last, count
        return last if last and count == 0 else None


if sys.platform == "darwin":
    from mac.system import removable_drives, system_disk  # noqa: F811
