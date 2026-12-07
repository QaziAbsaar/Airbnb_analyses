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
    r = match(after, before)  # H: after -> before
    if r.H is None or r.inliers < config.MIN_INLIERS:
        return Alignment(None, r.inliers, None, None, ok=False)
    size = (before.shape[1], before.shape[0])
    warped = cv2.warpPerspective(normalize_lighting(after, before), r.H, size)
    ones = np.ones(after.shape[:2], np.uint8)
    coverage = cv2.warpPerspective(ones, r.H, size, flags=cv2.INTER_NEAREST) > 0
    return Alignment(r.H, r.inliers, warped, coverage, ok=True)
