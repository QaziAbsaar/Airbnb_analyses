"""Sample frames from a walkthrough video."""
from pathlib import Path

import cv2

from . import config
from .types import Frame


def _cap_size(img):
    s = config.FRAME_MAX_SIDE / max(img.shape[:2])
    return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img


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
    # ponytail: keeps sampled frames in RAM (~1.1 GB for 45 s at 1080p / 4 fps); stream if videos get longer.
    while cap.grab():
        if i % step == 0:
            ok, img = cap.retrieve()
            if not ok:
                break
            frames.append(Frame(index=i, t=i / native, image=_cap_size(img)))
        i += 1
    cap.release()
    return frames
