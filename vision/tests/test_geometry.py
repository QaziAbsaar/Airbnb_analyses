import numpy as np
import pytest

from roomcheck.geometry import center, coverage_frac, iou, project_box
from roomcheck.types import BBox


def test_iou():
    a = BBox(0, 0, 10, 10)
    assert iou(a, a) == 1.0
    assert iou(a, BBox(20, 20, 30, 30)) == 0.0
    assert iou(a, BBox(5, 0, 15, 10)) == pytest.approx(1 / 3)


def test_center():
    assert center(BBox(0, 0, 10, 20)) == (5.0, 10.0)


def test_project_box_translation():
    H = np.array([[1, 0, 30], [0, 1, -10], [0, 0, 1]], float)
    assert project_box(BBox(10, 20, 50, 60), H) == BBox(40, 10, 80, 50)


def test_coverage_frac():
    cov = np.ones((720, 1280), bool)
    assert coverage_frac(BBox(100, 100, 200, 200), cov) == 1.0
    cov[:, 640:] = False
    assert coverage_frac(BBox(540, 100, 740, 200), cov) == pytest.approx(0.5)
    assert coverage_frac(BBox(2000, 100, 2100, 200), cov) == 0.0
