"""Box geometry helpers (pixel coordinates)."""
import cv2
import numpy as np

from .types import BBox


def iou(a: BBox, b: BBox) -> float:
    iw = max(0.0, min(a.x2, b.x2) - max(a.x1, b.x1))
    ih = max(0.0, min(a.y2, b.y2) - max(a.y1, b.y1))
    inter = iw * ih
    union = (a.x2 - a.x1) * (a.y2 - a.y1) + (b.x2 - b.x1) * (b.y2 - b.y1) - inter
    return inter / union if union > 0 else 0.0


def center(b: BBox) -> tuple[float, float]:
    return ((b.x1 + b.x2) / 2, (b.y1 + b.y2) / 2)


def project_box(b: BBox, H: np.ndarray) -> BBox:
    pts = np.float32([[b.x1, b.y1], [b.x2, b.y1], [b.x2, b.y2], [b.x1, b.y2]]).reshape(-1, 1, 2)
    p = cv2.perspectiveTransform(pts, H).reshape(-1, 2)
    return BBox(float(p[:, 0].min()), float(p[:, 1].min()), float(p[:, 0].max()), float(p[:, 1].max()))


def coverage_frac(b: BBox, coverage: np.ndarray) -> float:
    h, w = coverage.shape[:2]
    x1, y1 = max(0, int(round(b.x1))), max(0, int(round(b.y1)))
    x2, y2 = min(w, int(round(b.x2))), min(h, int(round(b.y2)))
    area = max(1.0, (b.x2 - b.x1) * (b.y2 - b.y1))
    if x2 <= x1 or y2 <= y1:
        return 0.0
    return float(coverage[y1:y2, x1:x2].sum()) / area
