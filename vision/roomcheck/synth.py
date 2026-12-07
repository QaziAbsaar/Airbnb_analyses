"""Synthetic before/after pairs for training and testing (spec §10)."""
import cv2
import numpy as np

from .types import BBox


def _ibox(b: BBox, w: int, h: int) -> tuple[int, int, int, int]:
    return max(0, int(b.x1)), max(0, int(b.y1)), min(w, int(b.x2)), min(h, int(b.y2))


def remove_object(img: np.ndarray, box: BBox) -> np.ndarray:
    """Erase the object by inpainting its (slightly dilated) box. ponytail: cv2 TELEA; swap in LaMa for realism."""
    h, w = img.shape[:2]
    x1, y1, x2, y2 = _ibox(box, w, h)
    mask = np.zeros((h, w), np.uint8)
    mask[y1:y2, x1:x2] = 255
    mask = cv2.dilate(mask, np.ones((11, 11), np.uint8))
    return cv2.inpaint(img, mask, 5, cv2.INPAINT_TELEA)


def move_object(img: np.ndarray, box: BBox, dx: int, dy: int) -> tuple[np.ndarray, BBox]:
    h, w = img.shape[:2]
    x1, y1, x2, y2 = _ibox(box, w, h)
    crop = img[y1:y2, x1:x2].copy()
    out = remove_object(img, box)
    nx1, ny1 = min(max(0, x1 + dx), w - 1), min(max(0, y1 + dy), h - 1)
    nx2, ny2 = min(w, nx1 + crop.shape[1]), min(h, ny1 + crop.shape[0])
    out[ny1:ny2, nx1:nx2] = crop[: ny2 - ny1, : nx2 - nx1]
    return out, BBox(float(nx1), float(ny1), float(nx2), float(ny2))


def add_stain(img: np.ndarray, center: tuple[int, int], radius: int, rng: np.random.Generator) -> tuple[np.ndarray, BBox]:
    """Blend an irregular, feathered brown/dark blob; returns the image and the stain's bounding box."""
    h, w = img.shape[:2]
    mask = np.zeros((h, w), np.float32)
    cx, cy = center
    for _ in range(int(rng.integers(4, 9))):  # union of offset ellipses = irregular outline
        ox, oy = rng.normal(0, radius / 3, 2)
        ax, ay = rng.uniform(0.4, 1.0, 2) * radius
        cv2.ellipse(mask, (int(cx + ox), int(cy + oy)), (int(ax), int(ay)), float(rng.uniform(0, 180)), 0, 360, 1.0, -1)
    mask = cv2.GaussianBlur(mask, (0, 0), radius / 6)
    color = np.array([rng.uniform(10, 60), rng.uniform(30, 80), rng.uniform(50, 110)], np.float32)  # BGR browns
    alpha = (mask * rng.uniform(0.4, 0.7))[..., None]
    out = (img.astype(np.float32) * (1 - alpha) + color * alpha).round().astype(np.uint8)
    ys, xs = np.nonzero(np.abs(out.astype(int) - img.astype(int)).sum(axis=2))
    if len(xs) == 0:
        return out, BBox(float(cx), float(cy), float(cx), float(cy))
    return out, BBox(float(xs.min()), float(ys.min()), float(xs.max() + 1), float(ys.max() + 1))
