import cv2
import numpy as np

from roomcheck.quality import exposure_ok, is_usable, sharpness


def test_blur_lowers_sharpness(scene):
    img = scene()
    blurred = cv2.GaussianBlur(img, (15, 15), 0)
    assert sharpness(blurred) < sharpness(img)
    assert is_usable(img) and not is_usable(blurred)


def test_exposure(scene):
    assert exposure_ok(scene())
    assert not exposure_ok(np.zeros((720, 1280, 3), np.uint8))
    assert not exposure_ok(np.full((720, 1280, 3), 250, np.uint8))


def test_sharpness_independent_of_resolution(scene):
    img = scene(seed=1, w=1920, h=1080)
    up = cv2.resize(img, (3840, 2160), interpolation=cv2.INTER_CUBIC)
    assert is_usable(up)
    assert 0.5 < sharpness(up) / sharpness(img) < 2.0
