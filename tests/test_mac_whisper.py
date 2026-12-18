"""Unit tests for the optional macOS offline Whisper model and MacListener backend."""
from __future__ import annotations

from hashlib import sha256
import io
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication, QMessageBox
import numpy as np

from mac import speech_model as M
from mac.speech_model_dialog import SpeechModelDialog
from mac.voice import MacListener
from mac.whisper_local import LocalDecoder, LocalRecorder, find_dylib
from voice.whisper import BLOCK, RATE


def _fixture_model(payload: bytes) -> M.Model:
    return M.Model(
        "ggml-fixture.bin",
        "https://huggingface.co/ggerganov/whisper.cpp/resolve/deadbeef/ggml-fixture.bin",
        len(payload),
        sha256(payload).hexdigest(),
    )


class _FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, length: int | None = None) -> None:
        super().__init__(data)
        self.status = 200
        self.headers = {"Content-Length": str(len(data) if length is None else length)}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class SpeechModelTests(unittest.TestCase):
    def test_untrusted_hosts_and_schemes_rejected(self):
        for bad in (
            "http://huggingface.co/model.bin",
            "https://evil.example/model.bin",
            "https://user:pass@huggingface.co/model.bin",
            "https://huggingface.co:8443/model.bin",
        ):
            with self.assertRaises(M.InstallError):
                M._allow_url(bad)

    @unittest.skipIf(sys.platform == "win32", "uses POSIX dir_fd/O_NOFOLLOW/chmod semantics")
    def test_install_verify_open_and_tamper_detection(self):
        payload = b"whisper-fixture-bytes" * 64
        model = _fixture_model(payload)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "Speech Models"
            seen_progress: list[int] = []
            cancel = threading.Event()
            stamp = M.install(
                folder,
                model,
                cancel,
                seen_progress.append,
                opener=lambda _url: _FakeResponse(payload),
            )
            self.assertEqual(seen_progress[-1], len(payload))
            self.assertEqual((folder / model.name).read_bytes(), payload)
            self.assertEqual(M.verify(folder, model, cancel), stamp)

            fd = M.open_verified(folder, model, stamp)
            try:
                self.assertEqual(os.read(fd, len(payload)), payload)
            finally:
                os.close(fd)

            # Cancel leaves no partial or installed model.
            other = Path(tmp) / "Canceled"
            stop = threading.Event()
            stop.set()
            with self.assertRaises(M.Cancelled):
                M.install(other, model, stop, lambda _n: None, opener=lambda _url: _FakeResponse(payload))
            self.assertFalse((other / model.name).exists())

            # Tampered content fails verification.
            bad_folder = Path(tmp) / "Tampered"
            with self.assertRaises(M.InstallError):
                M.install(
                    bad_folder,
                    model,
                    cancel,
                    lambda _n: None,
                    opener=lambda _url: _FakeResponse(b"X" * len(payload)),
                )
            self.assertFalse((bad_folder / model.name).exists())

    @unittest.skipIf(sys.platform == "win32", "uses POSIX permission bits")
    def test_rejects_world_readable_model_dir(self):
        payload = b"abc"
        model = _fixture_model(payload)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "Public"
            folder.mkdir(mode=0o755)
            with self.assertRaises(M.InstallError):
                M.install(folder, model, threading.Event(), lambda _n: None, opener=lambda _url: _FakeResponse(payload))


class _FakeDecoder:
    def __init__(self, ready: bool = True, text: str = "hello world", error: Exception | None = None) -> None:
        self._ready = ready
        self._text = text
        self._error = error
        self.calls: list[int] = []

    def available(self) -> bool:
        return self._ready

    def decode(self, samples_int16: np.ndarray, _cancel=None) -> str:
        self.calls.append(int(samples_int16.size))
        if self._error is not None:
            raise self._error
        return self._text


class _FakeStream:
    def __init__(self, feed, blocks: list[np.ndarray]) -> None:
        self._feed = feed
        self._blocks = blocks
        self.stopped = False
        self.closed = False

    def start(self) -> None:
        for block in self._blocks:
            self._feed(block)

    def stop(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


def _wait_until(predicate, timeout: float = 2.0) -> bool:
    app = QCoreApplication.instance()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if app is not None:
            app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


class MacListenerOfflineWhisperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QApplication.instance() or QApplication([])

    def test_falls_back_to_needs_key_when_unavailable(self):
        listener = MacListener(local_recorder=LocalRecorder(_FakeDecoder(ready=False)))
        errors: list[str] = []
        listener.error.connect(errors.append)
        self.assertFalse(listener.available)
        listener.begin_hold()
        listener.listen_once()
        self.assertEqual(errors, ["needs_key", "needs_key"])

    def test_hold_to_talk_transcribes_speech_locally(self):
        quiet = np.zeros(BLOCK, dtype=np.int16)
        loud = np.full(BLOCK, 4000, dtype=np.int16)
        # Calibrate noise floor, then speak for ~0.45s.
        blocks = [quiet] * 12 + [loud] * 15
        streams: list[_FakeStream] = []
        decoder = _FakeDecoder(ready=True, text="Please move left.")
        rec = LocalRecorder(decoder, stream_factory=lambda feed: (s := _FakeStream(feed, blocks), streams.append(s))[0])
        listener = MacListener(local_recorder=rec)

        states: list[bool] = []
        heard: list[str] = []
        errors: list[str] = []
        listener.listening.connect(states.append)
        listener.heard.connect(heard.append)
        listener.error.connect(errors.append)

        self.assertTrue(listener.available)
        listener.begin_hold()
        self.assertTrue(_wait_until(lambda: True in states))
        listener.end_hold()
        self.assertTrue(_wait_until(lambda: bool(heard)))
        self.assertEqual(heard, ["Please move left."])
        self.assertEqual(errors, [])
        self.assertEqual(states, [True, False])
        self.assertTrue(streams[0].stopped and streams[0].closed)
        self.assertTrue(decoder.calls and decoder.calls[0] > 0)

    def test_silence_returns_empty_without_calling_decoder(self):
        quiet = np.zeros(BLOCK, dtype=np.int16)
        decoder = _FakeDecoder(ready=True, text="should not run")
        rec = LocalRecorder(decoder, stream_factory=lambda feed: _FakeStream(feed, [quiet] * 15))
        listener = MacListener(local_recorder=rec)
        heard: list[str] = []
        listener.heard.connect(heard.append)

        listener.begin_hold()
        self.assertTrue(_wait_until(lambda: rec.busy))
        listener.end_hold()
        self.assertTrue(_wait_until(lambda: len(heard) == 1))
        self.assertEqual(heard, [""])
        self.assertEqual(decoder.calls, [])

    def test_cancel_emits_no_text_and_does_not_decode(self):
        loud = np.full(BLOCK, 4000, dtype=np.int16)
        decoder = _FakeDecoder(ready=True, text="should not emit")
        rec = LocalRecorder(decoder, stream_factory=lambda feed: _FakeStream(feed, [loud] * 15))
        listener = MacListener(local_recorder=rec)
        heard: list[str] = []
        listener.heard.connect(heard.append)

        listener.begin_hold()
        self.assertTrue(_wait_until(lambda: rec.busy))
        listener.cancel()
        self.assertTrue(_wait_until(lambda: not rec.busy))
        self.assertEqual(heard, [])
        self.assertEqual(decoder.calls, [])

    def test_find_dylib_ignores_missing_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            target = folder / "real.dylib"
            target.write_bytes(b"dylib")
            link = folder / "libBofrotWhisperDecode.dylib"
            os.symlink(target, link)
            self.assertIsNone(find_dylib(folder))
            self.assertFalse(LocalDecoder(model_dir=folder).available())


class SpeechModelDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QApplication.instance() or QApplication([])

    def test_dialog_requires_confirmation_and_updates_state(self):
        from unittest.mock import patch

        payload = b"fixture"
        model = _fixture_model(payload)
        installed: list[bool] = []
        states: list[bool] = []

        def fake_verify(_folder, _model, _cancel):
            raise FileNotFoundError

        def fake_install(_folder, _model, _cancel, progress):
            installed.append(True)
            progress(len(payload))
            return ("stamp",)

        with tempfile.TemporaryDirectory() as tmp:
            dlg = SpeechModelDialog(
                Path(tmp),
                model=model,
                installer=fake_install,
                verifier=fake_verify,
                on_changed=states.append,
            )
            dlg.show()
            self.assertTrue(_wait_until(lambda: dlg.state == "missing"))
            with patch("mac.speech_model_dialog.QMessageBox.question", return_value=QMessageBox.StandardButton.Cancel):
                dlg._approve_download()
            self.assertEqual(installed, [])
            with patch("mac.speech_model_dialog.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
                dlg._approve_download()
            self.assertTrue(_wait_until(lambda: dlg.ready))
            self.assertEqual(installed, [True])
            self.assertTrue(states[-1])
            dlg.close()


if __name__ == "__main__":
    unittest.main()
