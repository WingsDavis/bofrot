"""Bofrot's cute robot voice: small, high and friendly, with a hint of machine.

How it's made (see voice/tts.py):
  1. Windows speaks the line `RATE_DROP` speed steps slower, into memory.
  2. `cute()` plays it back faster by the same amount. Speed is back to
     normal, but the pitch and the "size" of the voice go up: a tiny
     speaker instead of a grown-up one.
  3. A very short echo gives a soft, toy-like "inside a little shell" ring,
     and a faint high shimmer adds the robot sparkle without any growl.
"""
from __future__ import annotations

import numpy as np

RATE_DROP = 3            # SAPI speed steps slower before speeding back up
STEP = 1.115             # each SAPI speed step changes the length by this much (measured)
ECHO_S, ECHO_GAIN = 0.0022, 0.28       # a tiny tube resonance
SHIMMER_HZ, SHIMMER_MIX = 620.0, 0.06  # faint ring-mod sparkle, high so it never growls
HIGHPASS_HZ = 220.0
PEAK = 0.8


def speedup(drop: int = RATE_DROP) -> float:
    return STEP ** drop


def cute(samples: np.ndarray, rate: int, drop: int = RATE_DROP, shimmer: float = SHIMMER_MIX,
         echo: float = ECHO_GAIN) -> np.ndarray:
    """int16 mono in (spoken `drop` steps slow), int16 mono out at the same sample rate."""
    if samples.size == 0:
        return samples.astype(np.int16)
    x = samples.astype(np.float32) / 32768.0

    # 1. Faster playback: higher, smaller voice at normal speed.
    factor = speedup(drop)
    n = max(1, int(x.size / factor))
    y = np.interp(np.arange(n, dtype=np.float32) * factor, np.arange(x.size, dtype=np.float32), x)
    y = y.astype(np.float32)

    # 2. Tiny echo: toy-like resonance.
    d = int(ECHO_S * rate)
    if echo and 0 < d < y.size:
        y[d:] += echo * y[:-d].copy()

    # 3. Faint high shimmer.
    if shimmer:
        t = np.arange(y.size, dtype=np.float32) / rate
        y = (1 - shimmer) * y + shimmer * y * np.sin(2 * np.pi * SHIMMER_HZ * t) * 2.0

    # 4. Trim the low end so it stays light and sweet.
    k = max(1, int(rate / HIGHPASS_HZ))
    y = y - np.convolve(y, np.ones(k, np.float32) / k, mode="same")

    peak = float(np.max(np.abs(y))) or 1.0
    return (y * (PEAK / peak) * 32767).astype(np.int16)
