import cv2
import numpy as np

from roomcheck.config import MIN_INLIERS
from roomcheck.matching import homography_sane, match


def test_identical_images(scene):
    r = match(scene(), scene())
    assert r.inliers >= 100 and np.allclose(r.H, np.eye(3), atol=0.05)


def test_translation_recovered(scene, shift):
    a = scene()
    b = shift(a, 40, -25)
    r = match(a, b)
    assert abs(r.H[0, 2] - 40) < 2 and abs(r.H[1, 2] + 25) < 2


def test_unrelated_scenes(scene):
    assert match(scene(seed=1), scene(seed=2)).inliers < MIN_INLIERS


def test_blank_image_no_crash(scene):
    r = match(np.zeros((720, 1280, 3), np.uint8), scene())
    assert r.inliers == 0 and r.H is None


def test_match_4k_returns_fullres_H(scene, shift):
    a = cv2.resize(scene(), (3840, 2160))
    b = shift(a, 120, 60)
    r = match(a, b)
    assert abs(r.H[0, 2] - 120) < 6 and abs(r.H[1, 2] - 60) < 6


def test_homography_sane_rejects_degenerate():
    assert homography_sane(np.eye(3), (720, 1280))
    assert not homography_sane(np.diag([5.0, 5.0, 1.0]), (720, 1280))  # extreme scale
    assert not homography_sane(np.diag([-1.0, 1.0, 1.0]), (720, 1280))  # mirror flip
