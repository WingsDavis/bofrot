"""Speech detection and transcription plumbing for the Whisper ears."""
from __future__ import annotations

import unittest

import numpy as np

from voice import whisper as W


def blocks(audio):
    for i in range(0, len(audio) - W.BLOCK + 1, W.BLOCK):
        yield audio[i:i + W.BLOCK]


def tone(seconds, amp, rng):
    n = int(seconds * W.RATE)
    if amp == 0:
        return (rng.normal(0, 40, n)).astype(np.int16)         # room noise
    t = np.arange(n) / W.RATE
    return (amp * np.sin(2 * np.pi * 220 * t) + rng.normal(0, 40, n)).astype(np.int16)


class Detector(unittest.TestCase):
    def run_det(self, audio, stop_on_pause=True):
        det = W.Detector(stop_on_pause)
        events = []
        for b in blocks(audio):
            e = det.feed(b)
            if e:
                events.append(e)
            if e == "done":
                break
        return det, events

    def test_speech_then_pause_ends_the_message(self):
        rng = np.random.default_rng(1)
        audio = np.concatenate([tone(0.5, 0, rng), tone(1.2, 4000, rng), tone(2.0, 0, rng)])
        det, events = self.run_det(audio)
        self.assertEqual(events, ["started", "done"])
        clip = det.speech(audio)
        self.assertIsNotNone(clip)
        self.assertAlmostEqual(len(clip) / W.RATE, 1.2 + W.PRE_ROLL_S + 0.3, delta=0.25)

    def test_silence_gives_up(self):
        rng = np.random.default_rng(2)
        audio = tone(W.INITIAL_SILENCE_S + 1, 0, rng)
        det, events = self.run_det(audio)
        self.assertEqual(events, ["done"])
        self.assertIsNone(det.speech(audio))

    def test_push_to_talk_ignores_pauses(self):
        rng = np.random.default_rng(3)
        audio = np.concatenate([tone(0.5, 0, rng), tone(0.8, 4000, rng), tone(3.0, 0, rng)])
        _det, events = self.run_det(audio, stop_on_pause=False)
        self.assertEqual(events, ["started"])

    def test_a_click_is_not_speech(self):
        rng = np.random.default_rng(4)
        audio = np.concatenate([tone(0.5, 0, rng), tone(0.12, 6000, rng), tone(2.0, 0, rng)])
        det, _ = self.run_det(audio)
        self.assertIsNone(det.speech(audio))

    def test_talking_from_the_first_moment(self):
        rng = np.random.default_rng(5)
        speech = tone(1.5, 4000, rng)
        speech[int(0.1 * W.RATE):int(0.2 * W.RATE)] = rng.normal(0, 40, int(0.1 * W.RATE))
        audio = np.concatenate([speech, tone(2.0, 0, rng)])
        det, events = self.run_det(audio)
        self.assertIn("started", events)
        self.assertIsNotNone(det.speech(audio))


class Wav(unittest.TestCase):
    def test_wav_header(self):
        wav = W.to_wav(np.zeros(W.RATE, np.int16))
        self.assertTrue(wav.startswith(b"RIFF") and b"WAVE" in wav[:16])
        self.assertEqual(len(wav), 44 + 2 * W.RATE)

    def test_hallucinations_dropped(self):
        for t in ("Thank you.", "Thanks for watching!", "you", "..."):
            self.assertTrue(W._HALLUCINATIONS.match(t), t)
        self.assertFalse(W._HALLUCINATIONS.match("thank you for the help with my essay"))


if __name__ == "__main__":
    unittest.main()
