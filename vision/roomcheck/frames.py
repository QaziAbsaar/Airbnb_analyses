"""Sample frames from a walkthrough video."""
from pathlib import Path

import cv2

from . import config
from .types import Frame


def sample_frames(video_path: str | Path, fps: float = config.SAMPLE_FPS) -> list[Frame]:
    path = Path(video_path)
    if not path.exists():
        raise FileNotFoundError(path)
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"cannot open video: {path}")
    native = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, round(native / fps))
    frames: list[Frame] = []
    i = 0
    while True:
        ok, img = cap.read()
        if not ok:
            break
        if i % step == 0:
            frames.append(Frame(index=i, t=i / native, image=img))
        i += 1
    cap.release()
    return frames
