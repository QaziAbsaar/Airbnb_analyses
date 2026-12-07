"""ORB feature matching + RANSAC homography, returned in full-resolution coordinates."""
from dataclasses import dataclass

import cv2
import numpy as np

from . import config
from .types import MatchResult

_NO_MATCH = MatchResult(0, None)


def downscale_gray(img: np.ndarray) -> tuple[np.ndarray, float]:
    """Grayscale copy with longer side <= MATCH_MAX_SIDE, and the scale applied."""
    s = min(1.0, config.MATCH_MAX_SIDE / max(img.shape[:2]))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    if s < 1.0:
        gray = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return gray, s


def homography_sane(H: np.ndarray, shape_a: tuple[int, int]) -> bool:
    det = float(np.linalg.det(H[:2, :2]))
    if not (config.H_DET_MIN <= det <= config.H_DET_MAX):
        return False
    h, w = shape_a[:2]
    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2)
    projected = cv2.perspectiveTransform(corners, H)
    return bool(cv2.isContourConvex(projected.astype(np.float32)))


@dataclass
class Features:
    keypoints: tuple
    descriptors: np.ndarray | None
    scale: float  # downscale factor applied before ORB
    shape: tuple[int, int]  # full-resolution (h, w)


def features(img: np.ndarray) -> Features:
    gray, s = downscale_gray(img)
    kps, desc = cv2.ORB_create(config.ORB_FEATURES).detectAndCompute(gray, None)
    return Features(kps, desc, s, img.shape[:2])


def match(img_a: np.ndarray, img_b: np.ndarray) -> MatchResult:
    """Match img_a to img_b. H maps img_a pixel coords -> img_b pixel coords."""
    return match_features(features(img_a), features(img_b))


def match_features(fa: Features, fb: Features) -> MatchResult:
    ka, da, sa = fa.keypoints, fa.descriptors, fa.scale
    kb, db, sb = fb.keypoints, fb.descriptors, fb.scale
    if da is None or db is None or len(ka) < 4 or len(kb) < 4:
        return _NO_MATCH
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2)
    good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < config.RATIO_TEST * p[1].distance]
    if len(good) < 4:
        return _NO_MATCH
    pa = np.float32([ka[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    pb = np.float32([kb[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H_small, mask = cv2.findHomography(pa, pb, cv2.RANSAC, config.RANSAC_REPROJ)
    if H_small is None:
        return _NO_MATCH
    inliers = int(mask.sum())
    # Lift to full resolution: H_full = S_b^-1 . H_small . S_a
    H = np.diag([1 / sb, 1 / sb, 1.0]) @ H_small @ np.diag([sa, sa, 1.0])
    H /= H[2, 2]
    if not homography_sane(H, fa.shape):
        return MatchResult(inliers, None)
    return MatchResult(inliers, H)
