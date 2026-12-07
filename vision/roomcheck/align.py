"""Align an AFTER keyframe onto its BEFORE keyframe and compute the shared-visibility mask."""
import cv2
import numpy as np

from . import config
from .matching import match
from .types import Alignment


def normalize_lighting(src: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """Per-channel histogram matching of src to ref."""
    out = np.empty_like(src)
    for c in range(src.shape[2]):
        s_cdf = np.cumsum(np.bincount(src[..., c].ravel(), minlength=256)) / src[..., c].size
        r_cdf = np.cumsum(np.bincount(ref[..., c].ravel(), minlength=256)) / ref[..., c].size
        lut = np.clip(np.searchsorted(r_cdf, s_cdf), 0, 255).astype(np.uint8)
        out[..., c] = lut[src[..., c]]
    return out


def align(before: np.ndarray, after: np.ndarray) -> Alignment:
    # Bring AFTER to BEFORE's scale first, so different phones/resolutions still pass the sanity check.
    s = max(before.shape[:2]) / max(after.shape[:2])
    scaled = after if abs(s - 1) < 1e-3 else cv2.resize(after, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    r = match(scaled, before)  # H: scaled after -> before
    if r.H is None or r.inliers < config.MIN_INLIERS:
        return Alignment(None, r.inliers, None, None, ok=False)
    size = (before.shape[1], before.shape[0])
    warped = cv2.warpPerspective(normalize_lighting(scaled, before), r.H, size)
    ones = np.ones(scaled.shape[:2], np.uint8)
    coverage = cv2.warpPerspective(ones, r.H, size, flags=cv2.INTER_NEAREST) > 0
    H = r.H @ np.diag([s, s, 1.0])  # original AFTER coords -> BEFORE coords
    return Alignment(H, r.inliers, warped, coverage, ok=True)
