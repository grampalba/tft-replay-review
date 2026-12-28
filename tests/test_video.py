import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from tft_replay_review.video import sample


class VideoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "clip.avi"
        self.out = Path(tmp.name) / "frames"

    def record(self, seconds):
        writer = cv2.VideoWriter(
            str(self.path), cv2.VideoWriter_fourcc(*"MJPG"), 2, (160, 90)
        )
        self.assertTrue(writer.isOpened())
        try:
            for i in range(2 * seconds):
                writer.write(np.full((90, 160, 3), i * 2, dtype=np.uint8))
        finally:
            writer.release()

    def test_overview(self):
        self.record(50)
        self.assertEqual(sample(self.path, self.out), 50)
        self.assertEqual(cv2.imread(str(self.out / "preview.jpg")).shape, (540, 640, 3))
        sheet = cv2.imread(str(self.out / "hud.jpg"))
        self.assertEqual(sheet.shape, (30, 1050, 3))
        for x, value in [(100, 60), (450, 160), (800, 0)]:
            self.assertAlmostEqual(int(sheet[15, x, 0]), value, delta=3)

    def test_short_recording(self):
        self.record(1)
        self.assertEqual(sample(self.path, self.out), 1)
        self.assertTrue((self.out / "preview.jpg").exists())
        self.assertFalse((self.out / "hud.jpg").exists())

    def test_explicit_frames(self):
        self.record(10)
        self.assertIsNone(sample(self.path, self.out, [0, 5.5]))
        self.assertEqual(
            sorted(p.name for p in self.out.iterdir()), ["0.jpg", "5.5.jpg"]
        )
        image = cv2.imread(str(self.out / "5.5.jpg"))
        self.assertEqual(image.shape, (720, 1280, 3))
        self.assertAlmostEqual(float(image.mean()), 22, delta=3)

    def test_errors(self):
        with self.assertRaises(FileNotFoundError):
            sample(self.path, self.out)
        self.record(4)
        for t in [-1, 4, float("nan")]:
            with self.assertRaises(ValueError):
                sample(self.path, self.out, [t])
        with patch.object(cv2, "imwrite", return_value=False):
            with self.assertRaises(OSError):
                sample(self.path, self.out, [0])
