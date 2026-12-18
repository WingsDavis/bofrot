"""Keeping the AI key safe on disk.

The key is encrypted with Windows DPAPI (CryptProtectData), so the value in
settings.json only decrypts under your Windows account on this PC. It is
never hard-coded, printed or logged.
"""
from __future__ import annotations

import base64
import ctypes
import sys
from ctypes import wintypes

_ENTROPY = b"Bofrot AI key v1"        # ties the blob to this app


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(data: bytes) -> _Blob:
    buf = ctypes.create_string_buffer(data, len(data))
    return _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def _call(fn_name: str, data: bytes) -> bytes:
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    src, ent, out = _blob(data), _blob(_ENTROPY), _Blob()
    fn = getattr(crypt32, fn_name)
    ok = fn(ctypes.byref(src), None, ctypes.byref(ent), None, None, 0x1, ctypes.byref(out))  # UI_FORBIDDEN
    if not ok:
        raise OSError("DPAPI failed")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def protect(secret: str) -> str:
    """Encrypt for storage. Empty stays empty."""
    if not secret:
        return ""
    if sys.platform != "win32":
        raise OSError("key storage needs Windows")
    return "dpapi:" + base64.b64encode(_call("CryptProtectData", secret.encode("utf-8"))).decode("ascii")


def unprotect(stored: str) -> str:
    """Decrypt a stored value; "" if missing or unreadable (e.g. copied from another PC)."""
    if not stored or not stored.startswith("dpapi:") or sys.platform != "win32":
        return ""
    try:
        return _call("CryptUnprotectData", base64.b64decode(stored[6:])).decode("utf-8")
    except (OSError, ValueError):
        return ""


def mask(secret: str) -> str:
    """For showing in the UI: gsk_...a1b2"""
    if not secret:
        return ""
    return secret[:4] + "..." + secret[-4:] if len(secret) > 10 else "..."


if sys.platform == "darwin":
    from mac.system import protect, unprotect  # noqa: F811
