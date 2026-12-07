import numpy as np

from roomcheck.damage import damage_findings
from roomcheck.scoring import damage_severity
from roomcheck.surface import Region
from roomcheck.types import BBox, FindingType as T, Severity as S

IMG = np.zeros((720, 1280, 3), np.uint8)
EYE = np.eye(3)


def reg(x=100, y=100, s=50, score=0.6, area=0.003):
    return Region(BBox(x, y, x + s, y + s), score, area)


def test_damage_severity_table():
    assert damage_severity("wall_mark", 0.001) == S.LOW
    assert damage_severity("stain", 0.5) == S.MEDIUM
    assert damage_severity("tear", 0.01) == S.MEDIUM and damage_severity("tear", 0.03) == S.HIGH
    assert damage_severity("burn", 0.02) == S.HIGH and damage_severity("hole_dent", 0.0) == S.MEDIUM
    assert damage_severity("crack_broken", 0.0) == S.HIGH
    assert damage_severity("unknown", 0.1) == S.MEDIUM


def test_unknown_without_classifier():
    f = damage_findings("bed", IMG, [reg(score=0.6)], EYE, None)
    assert len(f) == 1 and f[0].type == T.DAMAGE and f[0].damage_type == "unknown" and f[0].label == "unknown"
    assert f[0].severity == S.MEDIUM and f[0].confidence == 0.6


def test_classifier_benign_skipped_and_stain_kept():
    assert damage_findings("bed", IMG, [reg()], EYE, lambda crop: ("benign", 0.9)) == []
    f = damage_findings("bed", IMG, [reg(score=0.7)], EYE, lambda crop: ("stain", 0.9))
    assert f[0].damage_type == "stain" and f[0].severity == S.MEDIUM and 0 < f[0].confidence <= 1


def test_massive_change_not_verifiable():
    f = damage_findings("bed", IMG, [reg(area=0.2), reg(x=600, area=0.1)], EYE, None)
    assert len(f) == 1 and f[0].type == T.NOT_VERIFIABLE and f[0].label == "surface"


def test_box_after_mapped_back():
    H = np.array([[1, 0, 50], [0, 1, 0], [0, 0, 1]], float)  # after -> before +50
    f = damage_findings("bed", IMG, [reg(x=100)], H, None)
    assert f[0].box_before == BBox(100, 100, 150, 150) and f[0].box_after == BBox(50, 100, 100, 150)
