"""v2: reacting to your PC."""
from __future__ import annotations

import unittest

from features import pcwatch as W


class Sleep(unittest.TestCase):
    def test_wall_clock_jump_means_it_slept(self):
        t = [1000.0]
        w = W.SleepWatch(clock=lambda: t[0])
        self.assertIsNone(w.update())
        t[0] += 5
        self.assertIsNone(w.update())
        t[0] += 3600
        self.assertEqual(w.update(), "woke")
        t[0] += 5
        self.assertIsNone(w.update())


class Net(unittest.TestCase):
    def test_drop_and_return(self):
        w = W.NetWatch()
        self.assertIsNone(w.update(True))                  # first reading: quiet
        self.assertIsNone(w.update(False))                 # one blip
        self.assertIsNone(w.update(True))
        self.assertIsNone(w.update(False))
        self.assertEqual(w.update(False), "lost")
        self.assertIsNone(w.update(False))
        self.assertEqual(w.update(True), "back")
        self.assertIsNone(w.update(None))

    def test_starting_offline_is_quiet(self):
        w = W.NetWatch()
        self.assertIsNone(w.update(False))
        self.assertIsNone(w.update(False))
        self.assertEqual(w.update(True), "back")


class Disk(unittest.TestCase):
    def test_low_once_in_a_while(self):
        t = [0.0]
        w = W.DiskWatch(clock=lambda: t[0], gap=100)
        self.assertIsNone(w.update((50.0, 0.3)))
        self.assertEqual(w.update((2.0, 0.01)), "low")
        t[0] += 50
        self.assertIsNone(w.update((2.0, 0.01)))
        t[0] += 60
        self.assertEqual(w.update((2.0, 0.01)), "low")
        self.assertIsNone(w.update(None))

    def test_reading(self):
        free, frac = W.system_disk()
        self.assertGreaterEqual(free, 0)
        self.assertTrue(0 <= frac <= 1)


class Usb(unittest.TestCase):
    def test_new_drive(self):
        w = W.UsbWatch()
        self.assertIsNone(w.update({"E:": "OLD"}))         # already plugged in at start: quiet
        self.assertIsNone(w.update({"E:": "OLD"}))
        self.assertEqual(w.update({"E:": "OLD", "F:": "KINGSTON"}), ("F:", "KINGSTON"))
        self.assertIsNone(w.update({"E:": "OLD"}))         # pulled out: nothing
        self.assertEqual(w.update({"E:": "OLD", "F:": ""}), ("F:", ""))

    def test_reading(self):
        self.assertIsInstance(W.removable_drives(), dict)


class Volume(unittest.TestCase):
    def test_loud_needs_volume_and_sound(self):
        t = [0.0]
        w = W.VolumeWatch(clock=lambda: t[0], gap=100)
        self.assertIsNone(w.update((1.0, 0.0)))             # turned up, but silent
        self.assertIsNone(w.update((0.3, 0.9)))             # loud song, low volume
        self.assertIsNone(w.update((0.9, 0.6)))
        self.assertEqual(w.update((0.9, 0.6)), "loud")
        self.assertIsNone(w.update((0.9, 0.6)))             # not again so soon
        t[0] += 200
        self.assertEqual(w.update((0.9, 0.6)), "loud")
        self.assertIsNone(w.update(None))


class Downloads(unittest.TestCase):
    def test_big_download(self):
        w = W.DownloadWatch()
        self.assertIsNone(w.update(0))
        self.assertIsNone(w.update(50 * 2 ** 20))           # first sight
        self.assertEqual(w.update(80 * 2 ** 20), "start")
        self.assertIsNone(w.update(120 * 2 ** 20))
        self.assertEqual(w.update(0), "done")
        self.assertIsNone(w.update(0))

    def test_small_download_is_ignored(self):
        w = W.DownloadWatch()
        for _ in range(5):
            self.assertIsNone(w.update(2 * 2 ** 20))
        self.assertIsNone(w.update(0))

    def test_scan(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for name, size in (("movie.mp4.crdownload", 300), ("done.zip", 999), ("x.part", 200)):
                with open(os.path.join(d, name), "wb") as f:
                    f.write(b"0" * size)
            self.assertEqual(W.downloading(d), 500)
        self.assertEqual(W.downloading(None), 0)


class Away(unittest.TestCase):
    def test_coming_back(self):
        t = [10_000.0]
        w = W.AwayWatch(clock=lambda: t[0], away=1200)
        self.assertIsNone(w.update(1.0))
        t[0] += 600
        self.assertIsNone(w.update(599.0))                 # still away
        t[0] += 3000
        self.assertEqual(round(w.update(1.0)), 3598)       # back after an hour
        t[0] += 5
        self.assertIsNone(w.update(1.0))

    def test_short_break(self):
        t = [0.0]
        w = W.AwayWatch(clock=lambda: t[0], away=1200)
        w.update(0.0)
        t[0] += 300
        self.assertIsNone(w.update(0.5))

    def test_text(self):
        self.assertEqual(W.away_text(25 * 60), "25 minutes")
        self.assertEqual(W.away_text(3 * 3600 + 120), "3 hours")
        self.assertEqual(W.away_text(3600 + 30 * 60), "an hour and 30 minutes")
        self.assertEqual(W.away_text(30 * 3600), "a whole day")


class RecycleBin(unittest.TestCase):
    def test_emptied(self):
        w = W.RecycleWatch()
        self.assertIsNone(w.update(0))
        self.assertIsNone(w.update(12))
        self.assertIsNone(w.update(13))
        self.assertEqual(w.update(0), 13)
        self.assertIsNone(w.update(0))
        self.assertIsNone(w.update(None))

    def test_reading(self):
        n = W.recycle_bin_count()
        self.assertTrue(n is None or n >= 0)


class Lines(unittest.TestCase):
    KEYS = ["woke_morning", "woke_up", "wifi_lost", "wifi_back", "disk_low", "usb_in", "too_loud",
            "download_start", "download_done", "sticky_away", "bin_emptied"]

    def test_lines(self):
        from brain.lines import pick
        for key in self.KEYS:
            for mode in ("chill", "sass"):
                self.assertTrue(pick(key, mode, name="Sam", drive="E:", label="USB", percent="80", free="2.5 GB", time="3 hours", files="3 files"), key)


if __name__ == "__main__":
    unittest.main()
