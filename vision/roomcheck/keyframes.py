"""Pick the best video frame for each reference viewpoint."""
import cv2
import numpy as np

from . import config
from .matching import match
from .quality import is_usable, sharpness
from .types import Frame, Keyframe


def _to_scale_of(ref: np.ndarray, frame_shape: tuple[int, ...]) -> np.ndarray:
    """Resize ref so its longer side equals the frame's (keeps aspect), so a correct match has scale ~1."""
    s = max(frame_shape[:2]) / max(ref.shape[:2])
    return ref if abs(s - 1) < 1e-3 else cv2.resize(ref, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)


# ponytail: recomputes ORB per (frame, ref) pair, O(frames x refs); cache descriptors if >60 s per room.
def select_keyframes(frames: list[Frame], refs: dict[str, np.ndarray]) -> dict[str, Keyframe | None]:
    usable = [(f, sharpness(f.image)) for f in frames if is_usable(f.image)]
    result: dict[str, Keyframe | None] = {}
    for view_id, ref in refs.items():
        best: Keyframe | None = None
        for f, sharp in usable:
            r = match(f.image, _to_scale_of(ref, f.image.shape))
            if r.H is None or r.inliers < config.MIN_INLIERS:
                continue
            if best is None or (r.inliers, sharp) > (best.inliers, best.sharpness):
                best = Keyframe(view_id, f, sharp, r.inliers)
        result[view_id] = best
    return result


def missing_views(sel: dict[str, Keyframe | None]) -> list[str]:
    return [v for v, k in sel.items() if k is None]
