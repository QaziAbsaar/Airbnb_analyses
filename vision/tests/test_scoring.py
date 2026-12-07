import pytest

from roomcheck.scoring import confidence, severity
from roomcheck.types import BBox, Detection, FindingType as T, Severity as S


def test_severity_rules():
    assert severity(T.MISSING, "tv") == S.HIGH
    assert severity(T.MISSING, "towel") == S.MEDIUM
    assert severity(T.MOVED, "tv") == S.LOW
    assert severity(T.NEW_ITEM, "x") == S.LOW
    assert severity(T.UNCHANGED, "tv") is None
    assert severity(T.NOT_VERIFIABLE, "tv") is None


def test_unknown_label_severity():
    assert severity(T.MISSING, "suitcase") == S.MEDIUM


def test_confidence_formulas():
    b = Detection("tv", 0.9, BBox(0, 0, 1, 1))
    a = Detection("tv", 0.6, BBox(0, 0, 1, 1))
    assert confidence(T.MISSING, b, None, 0.95) == pytest.approx(0.855)
    assert confidence(T.NEW_ITEM, None, a, 1.0) == pytest.approx(0.6)
    assert confidence(T.MOVED, b, a, 1.0) == pytest.approx(0.6)
    assert confidence(T.UNCHANGED, b, a, 1.0) == pytest.approx(0.6)
    assert confidence(T.NOT_VERIFIABLE, b, None, 0.2) == pytest.approx(0.9)
