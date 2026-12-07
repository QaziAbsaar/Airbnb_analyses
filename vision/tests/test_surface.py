import numpy as np

from roomcheck.align import align
from roomcheck.config import CHANGE_THR
from roomcheck.surface import PixelChange, change_map, change_regions

FULL = np.ones((720, 1280), bool)


def paste(img, x, y, s, color=(20, 20, 20)):
    out = img.copy()
    out[y:y + s, x:x + s] = color
    return out


def test_identical_no_change(scene):
    img = scene(seed=1)
    cmap = change_map(img, img, FULL, PixelChange())
    assert cmap.max() < CHANGE_THR and change_regions(cmap) == []


def test_pasted_square_one_region(scene):
    img = scene(seed=1)
    regions = change_regions(change_map(img, paste(img, 600, 300, 60), FULL, PixelChange()))
    assert len(regions) == 1
    b = regions[0].box
    assert abs(b.x1 - 600) <= 16 and abs(b.y1 - 300) <= 16 and abs(b.x2 - 660) <= 16 and abs(b.y2 - 360) <= 16
    assert 0 < regions[0].area_frac < 0.01 and regions[0].score > CHANGE_THR


def test_change_outside_coverage_ignored(scene):
    img = scene(seed=1)
    cov = FULL.copy(); cov[:, 500:] = False
    assert change_regions(change_map(img, paste(img, 600, 300, 60), cov, PixelChange())) == []


def test_tiny_change_ignored(scene):
    img = scene(seed=1)
    assert change_regions(change_map(img, paste(img, 600, 300, 5), FULL, PixelChange())) == []


def test_coverage_edge_no_regions(scene):
    big = scene(seed=1, w=1400, h=800)
    before, after = big[0:720, 0:1280], big[20:740, 30:1310]
    a = align(before, after)
    assert change_regions(change_map(before, a.warped, a.coverage, PixelChange())) == []


def test_drop_explained():
    from roomcheck.surface import Region, drop_explained
    from roomcheck.types import BBox, Finding, FindingType as T
    H = np.array([[1, 0, 50], [0, 1, 0], [0, 0, 1]], float)
    missing = Finding("v", T.MISSING, "tv", 0.9, box_before=BBox(100, 100, 200, 200))
    moved = Finding("v", T.MOVED, "chair", 0.9, box_before=BBox(400, 100, 500, 200), box_after=BBox(550, 300, 650, 400))
    r_missing = Region(BBox(110, 105, 205, 210), 0.6, 0.01)
    r_moved_new = Region(BBox(600, 300, 700, 400), 0.6, 0.01)  # = moved.box_after projected (+50)
    r_small_inside = Region(BBox(420, 120, 450, 150), 0.6, 0.001)  # contained in moved.box_before
    r_unrelated = Region(BBox(900, 500, 960, 560), 0.6, 0.004)
    kept = drop_explained([r_missing, r_moved_new, r_small_inside, r_unrelated], [missing, moved], H)
    assert kept == [r_unrelated]
