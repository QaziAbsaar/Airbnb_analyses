import numpy as np

from roomcheck.align import align, normalize_lighting


def test_shifted_after_aligns(scene):
    big = scene(seed=1, w=1400, h=800)  # crop two views from one larger scene: no black borders
    before, after = big[0:720, 0:1280], big[20:740, 30:1310]
    a = align(before, after)
    assert a.ok
    diff = np.abs(a.warped.astype(int) - before.astype(int)).mean(axis=2)
    assert diff[a.coverage].mean() < 5
    assert not a.coverage[:15, :].any()  # top strip of BEFORE never seen in AFTER -> not covered


def test_lighting_normalised(scene):
    ref = scene(seed=1)
    dim = (ref * 0.7).astype(np.uint8)
    assert abs(normalize_lighting(dim, ref).mean() - ref.mean()) < 5


def test_unrelated_not_ok(scene):
    a = align(scene(seed=1), scene(seed=2))
    assert not a.ok and a.warped is None and a.coverage is None


def test_aligns_different_resolutions(scene):
    import cv2
    after = scene(seed=1, w=1920, h=1080)
    before = cv2.resize(after, (3840, 2160))
    a = align(before, after)
    assert a.ok and a.warped.shape == before.shape and a.coverage.mean() > 0.95
    # H maps ORIGINAL after coords -> before coords (scale ~2)
    assert abs(a.H[0, 0] - 2.0) < 0.1
