import numpy as np

from roomcheck.types import Finding, FindingType, Severity


def test_finding_defaults():
    f = Finding(view_id="bed", type=FindingType.MISSING, label="lamp", confidence=0.9)
    assert f.severity is None and f.box_before is None
    assert FindingType.NEW_ITEM.value == "new_item" and Severity.HIGH.value == "high"


def test_scene_is_deterministic_and_textured(scene):
    a, b = scene(seed=1), scene(seed=1)
    assert a.shape == (720, 1280, 3) and a.dtype == np.uint8
    assert np.array_equal(a, b) and not np.array_equal(a, scene(seed=2))
