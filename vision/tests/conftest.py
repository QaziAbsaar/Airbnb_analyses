import cv2
import numpy as np
import pytest


def make_scene(seed: int = 0, w: int = 1280, h: int = 720) -> np.ndarray:
    """Deterministic textured synthetic 'room': shapes + noise, rich in ORB features."""
    rng = np.random.default_rng(seed)
    img = rng.integers(60, 190, size=(h // 8, w // 8, 3), dtype=np.uint8)
    img = cv2.resize(img, (w, h), interpolation=cv2.INTER_CUBIC)
    for _ in range(120):
        color = tuple(int(c) for c in rng.integers(0, 256, 3))
        x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
        s = int(rng.integers(10, max(w, h) // 10))
        if rng.random() < 0.5:
            cv2.rectangle(img, (x, y), (x + s, y + int(s * rng.uniform(0.3, 1.5))), color, -1)
        else:
            cv2.circle(img, (x, y), s // 2, color, -1)
    noise = rng.integers(-12, 13, size=img.shape)
    return np.clip(img.astype(int) + noise, 0, 255).astype(np.uint8)


def shift_image(img: np.ndarray, dx: float, dy: float) -> np.ndarray:
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), borderValue=(0, 0, 0))


@pytest.fixture
def scene():
    return make_scene


@pytest.fixture
def shift():
    return shift_image


def write_video_file(path, frames, fps: float = 30) -> None:
    h, w = frames[0].shape[:2]
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for f in frames:
        vw.write(f)
    vw.release()


@pytest.fixture
def write_video():
    return write_video_file
