import cv2
import numpy as np

from roomcheck.keyframes import missing_views, select_keyframes
from roomcheck.types import Frame


def fr(i, img):
    return Frame(i, i / 4, img)


def test_picks_sharp_matching_frame(scene, shift):
    A, B = scene(seed=1), scene(seed=2)
    frames = [fr(0, cv2.GaussianBlur(A, (15, 15), 0)), fr(1, shift(A, 15, 10)), fr(2, B)]
    sel = select_keyframes(frames, {"bed": A, "desk": B, "bath": scene(seed=3)})
    assert sel["bed"].frame.index == 1 and sel["desk"].frame.index == 2
    assert sel["bath"] is None and missing_views(sel) == ["bath"]


def test_dark_frames_are_skipped(scene):
    A = scene(seed=1)
    dark = (A * 0.1).astype(np.uint8)
    assert select_keyframes([fr(0, dark)], {"bed": A})["bed"] is None


def test_select_handles_reference_resolution(scene):
    A = scene(seed=1, w=1920, h=1080)
    ref = cv2.resize(A, (4000, 2250))
    assert select_keyframes([fr(0, A)], {"bed": ref})["bed"] is not None


def test_select_empty_frames(scene):
    sel = select_keyframes([], {"bed": scene(seed=1), "desk": scene(seed=2)})
    assert missing_views(sel) == ["bed", "desk"]
