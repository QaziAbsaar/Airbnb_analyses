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
    r_small_inside = Region(BBox(410, 110, 470, 170), 0.6, 0.004)  # contained in moved.box_before, 36% of it
    r_unrelated = Region(BBox(900, 500, 960, 560), 0.6, 0.004)
    kept = drop_explained([r_missing, r_moved_new, r_small_inside, r_unrelated], [missing, moved], H)
    assert kept == [r_unrelated]


# ---- review fixes ----
import cv2  # noqa: E402
import pytest  # noqa: E402

from roomcheck.surface import Region, drop_explained, surface_suspect  # noqa: E402
from roomcheck.types import BBox, Finding, FindingType as T  # noqa: E402


def _regions(before, after):
    return change_regions(change_map(before, after, FULL, PixelChange()))


@pytest.mark.xfail(strict=True, reason="known ceiling: PixelChange cannot separate local lighting from stains; DinoChange is the production model (needs torch to test)")
def test_pixel_ignores_lamp_pool(scene):
    b = scene(seed=1)
    yy, xx = np.mgrid[0:720, 0:1280]
    gain = 1 + 0.5 * np.exp(-((xx - 640) ** 2 + (yy - 360) ** 2) / (2 * 150 ** 2))
    a = np.clip(b * gain[..., None], 0, 255).astype(np.uint8)
    assert _regions(b, a) == []


@pytest.mark.xfail(strict=True, reason="known ceiling: PixelChange cannot separate local lighting from stains; DinoChange is the production model (needs torch to test)")
def test_pixel_ignores_soft_shadow(scene):
    b = scene(seed=1)
    m = np.zeros((720, 1280), np.float32); m[200:500, 300:700] = 1
    m = cv2.GaussianBlur(m, (0, 0), 20)
    a = (b * (1 - 0.4 * m)[..., None]).astype(np.uint8)
    assert _regions(b, a) == []


def test_pixel_ignores_jpeg_and_blur(scene):
    b = scene(seed=1)
    jpg = cv2.imdecode(cv2.imencode(".jpg", b, [cv2.IMWRITE_JPEG_QUALITY, 70])[1], cv2.IMREAD_COLOR)
    blur = cv2.filter2D(b, -1, np.ones((1, 9), np.float32) / 9)
    assert _regions(b, jpg) == [] and _regions(b, blur) == []


class OneToken:
    """Fake DINO-like model: 25x46 grid with a single changed token."""

    def __call__(self, before, after):
        g = np.zeros((25, 46), np.float32)
        g[12, 20] = 0.6
        return g


def test_single_token_change_is_a_region(scene):
    img = scene(seed=1)
    assert len(change_regions(change_map(img, img, FULL, OneToken()))) == 1


def test_small_damage_on_moved_or_unverifiable_big_object_kept():
    bed = BBox(100, 100, 900, 600)
    stain = Region(BBox(400, 300, 480, 370), 0.6, 0.006)
    for t in (T.MOVED, T.NOT_VERIFIABLE):
        f = Finding("v", t, "bed", 0.9, box_before=bed, box_after=bed)
        assert drop_explained([stain], [f], np.eye(3)) == [stain]


def test_surface_suspect_uses_covered_area():
    cov = FULL.copy(); cov[:, 640:] = False  # half the view covered
    regs = [Region(BBox(0, 0, 10, 10), 0.6, 0.15)]  # 15% of image = 30% of covered area
    assert surface_suspect(regs, cov) and not surface_suspect(regs, FULL)
