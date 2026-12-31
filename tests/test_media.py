"""Small synthetic fixtures. No private footage, network or display required."""
from array import array
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

import engine
import media


def ffmpeg(*args):
    return subprocess.run(
        [*media._ffmpeg(), *map(str, args)], stdin=subprocess.DEVNULL,
        capture_output=True, check=True, creationflags=media._FLAGS, timeout=45,
    ).stdout


def peak(path):
    audio = ffmpeg("-threads", 2, "-i", path, "-map", "0:a:0",
                   "-ar", 8000, "-ac", 1, "-f", "s16le", "-")
    return max(map(abs, array("h", audio)))


class MediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        store = TemporaryDirectory(prefix="framepick-media-")
        cls.addClassCleanup(store.cleanup)
        cls.root = Path(store.name) / "中文 与空格"
        cls.root.mkdir()
        cls.wide = cls.root / "wide.mp4"
        cls.tall = cls.root / "tall.webm"
        ffmpeg("-f", "lavfi", "-i", "color=red:s=320x180:r=30:d=1[red];"
               "color=lime:s=320x180:r=30:d=1[green];[red][green]concat=n=2:v=1:a=0",
               "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
               "-threads:v", 2, "-c:v", "libx264", "-c:a", "aac", cls.wide)
        ffmpeg("-f", "lavfi", "-i", "color=blue:s=180x320:r=25:d=2",
               "-threads:v", 2, "-c:v", "libvpx-vp9", cls.tall)
        cls.sound = cls.root / "sound.mp4"
        cls.quiet = cls.root / "quiet.mp4"
        cls.events = []
        media.proxy(cls.wide, cls.sound, cls.events.append)
        media.proxy(cls.tall, cls.quiet, lambda f: None)

    def check_progress(self, events):
        self.assertEqual(events[0], 0.0)
        self.assertEqual(events[-1], 1.0)
        self.assertEqual(events, sorted(events))
        self.assertTrue(all(isinstance(e, float) for e in events))

    def test_proxy_and_audio(self):
        self.assertTrue(media.probe(self.wide)["audio"])
        self.assertFalse(media.probe(self.tall)["audio"])
        for path, size in ((self.sound, (320, 180)), (self.quiet, (180, 320))):
            info = media.probe(path)
            self.assertEqual((info["width"], info["height"]), size)
            self.assertAlmostEqual(info["duration"], 2.0, delta=0.06)
            self.assertTrue(info["audio"])
            self.assertEqual(info["fps"], 24.0)
        self.assertGreater(peak(self.sound), 200)
        self.assertLess(peak(self.quiet), 2)
        self.check_progress(self.events)

    def test_sampling_keeps_timestamps_and_aspect(self):
        frames = list(media.samples(self.sound, 0.5))
        self.assertEqual([t for t, _ in frames], [0.0, 0.5, 1.0, 1.5])
        self.assertTrue(all(f.size == (384, 216) and f.mode == "RGB" for _, f in frames))
        self.assertGreater(frames[0][1].getpixel((100, 100))[0], 200)
        self.assertGreater(frames[2][1].getpixel((100, 100))[1], 200)
        self.assertEqual([f.size for _, f in media.samples(self.quiet, 5)], [(216, 384)])

    def test_preview_and_index_retain_the_final_frame_at_fractional_seconds(self):
        # FFmpeg prints durations to two decimal places. 13/24 and 14/24
        # seconds round down to 0.54 and 0.58, respectively.
        for count in (13, 14, 26):
            with self.subTest(frames=count):
                folder = self.root / f"clip-{count}"
                folder.mkdir()
                source, preview = folder / "original.mp4", folder / "play.mp4"
                ffmpeg("-f", "lavfi", "-i", "color=red:s=64x48:r=24",
                       "-frames:v", count, "-threads:v", 2, "-c:v", "libx264", source)
                events = []
                frames = media.proxy(source, preview, events.append)
                decoded = ffmpeg("-i", preview, "-map", "0:V:0", "-vf", "scale=2:2",
                                 "-fps_mode", "passthrough", "-threads:v", 1,
                                 "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
                self.assertEqual(len(decoded), count * 2 * 2 * 3)
                self.assertEqual(frames, count)
                self.check_progress(events)
                with patch.object(engine, "images", side_effect=lambda batch: np.ones((len(batch), 2))), \
                        patch.object(media, "probe", side_effect=AssertionError("redundant duration probe")):
                    data = engine.index_video(preview, folder, source.name, True, lambda _: None,
                                              frame_count=frames)
                self.assertEqual(data["duration"], count / 24)
                indexed = engine.Source.load(folder)
                self.assertEqual(indexed.duration, count / 24)
                self.assertEqual(len(indexed.times), len(indexed.vectors))
                self.assertTrue(np.all(indexed.times < indexed.duration))

    def test_display_rotation_is_applied_once(self):
        rotated = self.root / "rotated.mov"
        ffmpeg("-display_rotation:v:0", 90, "-threads", 2, "-i", self.wide,
               "-c", "copy", rotated)
        out = self.root / "upright.mp4"
        media.proxy(rotated, out, lambda _: None)
        for path in (rotated, out):
            meta = media.probe(path)
            self.assertEqual((meta["width"], meta["height"]), (180, 320))
        self.assertEqual([f.size for _, f in media.samples(out, 1.75)], [(216, 384)] * 2)

    def test_concatenation_and_padding(self):
        out = self.root / "剪辑.mp4"
        events = []
        media.render([(self.sound, 1.25, .5), (self.quiet, .25, .5), (self.sound, 0, .5)],
                     out, "16:9", False, events.append)
        info = media.probe(out)
        self.assertEqual((info["width"], info["height"]), (1280, 720))
        self.assertEqual(info["fps"], 24.0)
        self.assertAlmostEqual(info["duration"], 1.5, delta=0.06)
        self.assertGreater(peak(out), 200)
        frames = list(media.samples(out, .25))
        for idx, channel in ((1, 1), (3, 2), (5, 0)):
            self.assertGreater(frames[idx][1].getpixel((192, 108))[channel], 200)
        self.assertLess(max(frames[3][1].getpixel((10, 108))), 10)
        self.check_progress(events)

    def test_muted_exports(self):
        for ratio, size in (("9:16", (720, 1280)), ("1:1", (720, 720))):
            out = self.root / f"muted-{size[1]}.mp4"
            media.render([(self.sound, 0, .5)], out, ratio, True, lambda n: None)
            info = media.probe(out)
            self.assertEqual((info["width"], info["height"]), size)
            self.assertLess(peak(out), 2)

    def test_refuse_playlists_and_overwrites(self):
        fake = self.root / "playlist.mp4"
        fake.write_text("ffconcat version 1.0\nfile wide.mp4\n", encoding="ascii")
        with self.assertRaises(media.MediaError):
            media.probe(fake)
        before = self.wide.read_bytes()
        with self.assertRaises(media.MediaError):
            media.proxy(self.tall, self.wide, lambda x: None)
        self.assertEqual(before, self.wide.read_bytes())


if __name__ == "__main__":
    unittest.main()
