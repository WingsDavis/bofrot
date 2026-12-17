"""The wake word: hears "Hey Bofrot" (or just "Bofrot") on this PC, with no internet.

A tiny speech model (sherpa-onnx, 5 MB, assets/wake/) follows the mic. It was never taught
the word "Bofrot", so it listens in two ways, and either one will do:
  * it looks for PHRASES: how it writes the name down when different voices say it
    (measured with made-up voices), plus how it writes it when *you* do ("learn my voice")
  * it writes down what it hears, and `sounds_like` checks that for the sound of his name

It only works while there's sound in the room, so silence costs next to nothing.
Nothing it hears is stored or sent.
"""
from __future__ import annotations

import itertools
import queue
import re
import threading
import time
from pathlib import Path
from typing import Callable

import numpy as np
from PySide6.QtCore import QObject, Signal

from voice.vlog import vlog

MODEL = Path(__file__).resolve().parent.parent / "assets" / "wake"
RATE = 16000
SCORE, THRESHOLD = 2.5, 0.06        # how eagerly it follows a phrase, and how sure it has to be
GATE_RMS = 90.0                     # int16 loudness worth listening to
GATE_FACTOR = 2.0                   # ...or this many times the room's own noise
TAIL_S = 1.0                        # keeps listening this long after the sound stops
STEADY_S = 0.5                      # hear this much before deciding how far to turn it up
LEAD_BLOCKS = 14                    # and starts this many blocks (0.4 s) before it
GAP_S = 1.5                         # s between two wake-ups
MAX_LEARNED = 12

PHRASES = [" ".join(p) for p in itertools.product(
    ("BO", "BOW", "BOTH", "BAR", "BOFF", "BUFF", "BAH", "BALL"), ("FROAT", "FRAUGHT", "ROT", "WROTE"))] + [
    "BUFFRED", "BAFF ROT", "BO THROAT", "BOL THROAT", "BOW FRONT", "HEYBO FROAT", "HAYBO FROAT", "PAPER FROAT",
    "PAPER FRAUGHT", "HEYBA FRAUGHT", "FABLE THROAT", "HABILE THROAT", "TABLE THROAT", "HEYBOVE RUT", "HEY BAR FRONT",
    "HEY BALL FRONT", "PAY BOW FRONT", "HEY BOTH FRONT", "FABLE FRONT", "HABILE FRONT", "HABE E FRONT", "PAPER FRONT",
    "PAYBOFF ROT", "FABLE THROUGHOUT", "HEYBOUFROID", "HEYBAR FRONT", "HEY BO FROT", "HEY BOFROT"]


# The sound of "(hey) Bofrot" in the letters the model tends to use: B-F-R-T and the like.
_HEY = r"(?:HEY|HAY|HE|HA|HI|PAY|PAVE|PA|PHA|FAY|FA|TA|KAY|OKAY|AY|A)"
_CALL = re.compile(_HEY + r"[BPV][AEIOUWLRHYP]*(?:F+|TH|V|PH)+E?[AEIOUW]?R[AOUEIWLH]*(?:GH)?[TDN]"
                   r"|(?:HEY|HAY)B[AEIOUWLRHY]*F+(?:W?RO|[AEIOU]*L[TD])")
_BARE = r"B[OAU][AEIOUWLRHY]*(?:F+|TH)R[AOU][AOUEWLH]*(?:GH)?[TDN]"
_LATER = re.compile(r"(?:HEY|HAY|OKAY)" + _BARE)
_BARE_RX = re.compile(_BARE)
_NOT_HIM = re.compile(r"BROTHER|BEFORE|BIRTH|BEAUTIFUL")


def sounds_like(heard: str) -> bool:
    """Is "PAY BOW FROAT AND" somebody calling Bofrot?"""
    letters = re.sub(r"[^A-Z]", "", heard.upper())
    m = _CALL.match(letters) or _BARE_RX.match(letters) or _LATER.search(letters)
    return bool(m) and not _NOT_HIM.search(m.group())


def available() -> bool:
    if not all((MODEL / f).exists() for f in ("encoder.onnx", "decoder.onnx", "joiner.onnx", "tokens.txt")):
        return False
    import importlib.util
    return importlib.util.find_spec("sherpa_onnx") is not None


def _pieces() -> set[str]:
    with (MODEL / "tokens.txt").open(encoding="utf-8") as f:
        return {line.split()[0] for line in f if line.strip()}


def spell(phrase: str, pieces: set[str]) -> str | None:
    """"BO FROAT" in the model's own word pieces, or None if it can't be written with them."""
    out = []
    for word in phrase.upper().split():
        rest = "▁" + word
        while rest:
            n = next((n for n in range(len(rest), 0, -1) if rest[:n] in pieces), 0)
            if not n:
                return None
            out.append(rest[:n])
            rest = rest[n:]
    return " ".join(out)


def usable(heard: str) -> str | None:
    """Is what it heard distinctive enough to wake him? Not "HEY" or "HELLO", and not a whole sentence."""
    words = [w for w in heard.upper().split() if w.replace("'", "").isalpha()]
    while words and words[-1] in ("AND", "TO", "THE", "A", "BEEN", "IN", "IT"):         # it adds these to a silence
        words.pop()
    text = " ".join(words)
    core = "".join(w for w in words if w not in ("HEY", "HI", "HAY", "OKAY", "OK", "HELLO", "PAY", "A"))
    if len(words) < 2 and len(core) < 8:        # "BEFORE" on its own would wake him all day
        return None
    return text if 5 <= len(core) <= 16 and len(words) <= 4 else None


class WakeWord(QObject):
    woke = Signal()
    failed = Signal()                   # the model wouldn't load

    def __init__(self, learned: Callable[[], list[str]]) -> None:
        super().__init__()
        self._learned = learned
        self.on = False
        self._q: queue.Queue = queue.Queue(maxsize=400)
        self._thread: threading.Thread | None = None
        self._reload = threading.Event()

    def set_on(self, on: bool) -> None:
        self.on = bool(on)
        if self.on and self._thread is None:
            self._thread = threading.Thread(target=self._run, name="bofrot-wake", daemon=True)
            self._thread.start()

    def refresh(self) -> None:
        """You taught him a new way of saying it."""
        self._reload.set()

    def feed(self, block: np.ndarray) -> None:
        """One 30 ms block from the mic (called on the audio thread)."""
        if self.on:
            try:
                self._q.put_nowait(block)
            except queue.Full:
                pass

    # ----- the models ------------------------------------------------------------------------
    @staticmethod
    def _files() -> dict[str, str]:
        return {k: str(MODEL / f"{k}.onnx") for k in ("encoder", "decoder", "joiner")} | {
            "tokens": str(MODEL / "tokens.txt")}

    def _spotter(self):
        import sherpa_onnx
        from data.storage import app_dir
        pieces = _pieces()
        lines = list(dict.fromkeys(s for p in [*PHRASES, *self._learned()] if (s := spell(p, pieces))))
        path = app_dir() / "wake_phrases.txt"                       # the library only takes a file
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return sherpa_onnx.KeywordSpotter(keywords_file=str(path), num_threads=1, keywords_score=SCORE,
                                          keywords_threshold=THRESHOLD, **self._files())

    @classmethod
    def _writer(cls):
        import sherpa_onnx
        return sherpa_onnx.OnlineRecognizer.from_transducer(
            num_threads=1, decoding_method="modified_beam_search", max_active_paths=4, **cls._files())

    @classmethod
    def write_down(cls, audio: np.ndarray) -> str:
        """What the same model makes of a clip (int16): how it would write down your "Hey Bofrot"."""
        rec = cls._writer()
        s = rec.create_stream()
        x = audio.astype(np.float32) / 32768
        x *= min(12.0, 0.5 / max(1e-4, float(np.abs(x).max(initial=0))))
        s.accept_waveform(RATE, np.concatenate([np.zeros(6000, np.float32), x, np.zeros(12000, np.float32)]))
        s.input_finished()
        while rec.is_ready(s):
            rec.decode_stream(s)
        return rec.get_result(s).strip()

    # ----- listening --------------------------------------------------------------------------
    def _run(self) -> None:
        try:
            spotter, writer = self._spotter(), self._writer()
        except Exception as e:
            vlog(f"wake word failed to load: {type(e).__name__}: {e}")
            self.failed.emit()
            return
        vlog("wake word ready (on this PC)")
        lead: list[np.ndarray] = []                 # the last moments of quiet
        held: list[np.ndarray] | None = None        # the start of a sound, until it's clear how loud it is
        streams = None                              # following a sound
        floor, quiet, peak, last = 60.0, 0.0, 1.0, 0.0
        while True:
            block = self._q.get()
            if self._reload.is_set():
                self._reload.clear()
                try:
                    spotter, streams, held = self._spotter(), None, None
                except Exception as e:
                    vlog(f"wake word reload failed: {e}")
            if not self.on:
                lead, held, streams = [], None, None
                continue
            x = block.astype(np.float32)
            rms = float(np.sqrt(np.mean(x * x))) if x.size else 0.0
            floor = min(400.0, floor + (rms - floor) * (0.1 if rms < floor else 0.002))     # the room's own noise
            loud = rms > max(GATE_RMS, floor * GATE_FACTOR)
            if streams is None and held is None:
                lead = [*lead[-LEAD_BLOCKS:], x]
                if loud:
                    held, lead, quiet = lead, [], 0.0
                continue
            quiet = 0.0 if loud else quiet + len(block) / RATE
            if held is not None:
                held.append(x)
                if (len(held) - LEAD_BLOCKS) * len(block) / RATE < STEADY_S:
                    continue
                x, held = np.concatenate(held), None
                peak = max(1.0, float(np.abs(x).max()))
                streams = spotter.create_stream(), writer.create_stream()
            peak = max(peak * 0.9995, float(np.abs(x).max()))
            x = x / 32768 * min(12.0, 16384 / peak)                      # quiet voices count too
            hit = False
            try:
                for model, stream in zip((spotter, writer), streams):
                    stream.accept_waveform(RATE, x)
                    while not hit and model.is_ready(stream):
                        model.decode_stream(stream)
                        text = model.get_result(stream)
                        hit = bool(text) if model is spotter else sounds_like(text)
            except Exception as e:                                       # never stop listening over one bad sound
                vlog(f"wake word: {type(e).__name__}: {e}")
                streams = None
                continue
            if hit:
                streams, now = None, time.monotonic()
                if now - last > GAP_S:
                    last = now
                    vlog("wake word: heard his name")
                    self.woke.emit()
            elif quiet > TAIL_S:
                streams = None
