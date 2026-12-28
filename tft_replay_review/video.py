"""Extract local TFT replay evidence for a 16:9 HUD."""

from collections.abc import Sequence
from math import isfinite
from pathlib import Path

import cv2
import numpy as np


def frame(video, t):
    if not video.set(cv2.CAP_PROP_POS_MSEC, 1000 * t):
        raise ValueError(f"Cannot seek to {t}s")
    ok, image = video.read()
    if not ok:
        raise ValueError(f"Cannot decode {t}s")
    return cv2.resize(image, (1280, 720), interpolation=cv2.INTER_AREA)


def stamp(t):
    image = np.zeros((30, 64, 3), dtype=np.uint8)
    cv2.putText(
        image, str(t), (1, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (170, 240, 220), 1
    )
    return image


def _write(path, image):
    if not cv2.imwrite(str(path), image):
        raise OSError(f"Cannot write {path.name}")


def sample(
    path: str | Path, folder: str | Path, times: Sequence[float] = ()
) -> int | None:
    """Write timestamped JPEGs, or a preview and HUD sheet if no times are given.

    Overview mode returns the duration in whole seconds. The first HUD sample
    is at 15 seconds, with 25-second intervals and a two-second end margin.
    Use a separate output directory for each video.
    """
    path, folder = Path(path), Path(folder)
    if not path.is_file():
        raise FileNotFoundError(path)
    video = cv2.VideoCapture(str(path))
    try:
        fps = video.get(cv2.CAP_PROP_FPS)
        count = video.get(cv2.CAP_PROP_FRAME_COUNT)
        if (
            not video.isOpened()
            or not isfinite(fps)
            or fps <= 0
            or not isfinite(count)
            or count < 1
        ):
            raise ValueError("Recording not yet readable")
        seconds = count / fps
        for t in times:
            if not isinstance(t, (int, float)) or not 0 <= t < seconds:
                raise ValueError(f"Invalid timestamp: {t}")
        folder.mkdir(parents=True, exist_ok=True)
        if times:
            for t in times:
                _write(folder / f"{t}.jpg", frame(video, min(t, (count - 1) / fps)))
            return None

        duration = int(seconds)
        preview = []
        points = [duration * i // 6 for i in range(1, 6)]
        points.append(duration - 9 if duration > 9 else min(1, duration // 2))
        for t in points:
            thumb = cv2.resize(frame(video, min(t, (count - 1) / fps)), (320, 180))
            thumb[:30, :64] = stamp(t)
            preview.append(thumb)
        sheet = np.vstack([np.hstack(preview[i : i + 2]) for i in (0, 2, 4)])
        _write(folder / "preview.jpg", sheet)

        rows = []
        for t in range(15, duration - 2, 25):
            image = frame(video, t)
            stage = image[:30, 485:555]
            level = image[582:612, 175:306]
            gold = image[582:612, 590:675]
            rows.append(np.hstack((stamp(t), stage, level, gold)))
        if rows:
            while len(rows) % 3:
                rows.append(np.zeros_like(rows[0]))
            _write(folder / "hud.jpg", np.hstack(np.split(np.vstack(rows), 3)))
        return duration
    finally:
        video.release()
