import numpy as np

from roomcheck.objects import compare_objects
from roomcheck.types import Alignment, BBox, Detection, FindingType as T, Severity as S


def ok_align(H=None, coverage=None):
    cov = np.ones((720, 1280), bool) if coverage is None else coverage
    return Alignment(np.eye(3) if H is None else H, 100, None, cov, ok=True)


def det(label, x, y, score=0.9, w=100, h=100, emb=None):
    return Detection(label, score, BBox(x, y, x + w, y + h), emb)


def types(findings):
    return sorted((f.label, f.type.value) for f in findings)


def test_all_unchanged():
    b = [det("tv", 100, 100), det("kettle", 600, 300)]
    a = [det("tv", 102, 101), det("kettle", 598, 303)]
    assert types(compare_objects("v", b, a, ok_align())) == [("kettle", "unchanged"), ("tv", "unchanged")]


def test_missing_with_severity():
    f = compare_objects("v", [det("tv", 100, 100)], [], ok_align())
    assert f[0].type == T.MISSING and f[0].severity == S.HIGH and f[0].box_before is not None
    assert f[0].confidence > 0.8


def test_moved_and_small_shift():
    f = compare_objects("v", [det("chair", 100, 100), det("mug", 800, 400)],
                        [det("chair", 300, 100), det("mug", 810, 400)], ok_align())
    assert types(f) == [("chair", "moved"), ("mug", "unchanged")]
    moved = next(x for x in f if x.type == T.MOVED)
    assert moved.severity == S.LOW and moved.box_after == BBox(300, 100, 400, 200)


def test_new_item():
    f = compare_objects("v", [], [det("towel", 100, 100)], ok_align())
    assert types(f) == [("towel", "new_item")] and f[0].severity == S.LOW


def test_label_mismatch_not_paired():
    f = compare_objects("v", [det("tv", 100, 100)], [det("mirror", 600, 300)], ok_align())
    assert types(f) == [("mirror", "new_item"), ("tv", "missing")]


def test_failed_alignment_all_not_verifiable():
    bad = Alignment(None, 3, None, None, ok=False)
    f = compare_objects("v", [det("tv", 100, 100), det("lamp", 500, 100)], [], bad)
    assert {x.type for x in f} == {T.NOT_VERIFIABLE} and len(f) == 2


def test_identical_twins_not_swapped():
    b = [det("pillow", 100, 100), det("pillow", 400, 100)]
    a = [det("pillow", 405, 102), det("pillow", 98, 99)]  # listed in swapped order
    assert types(compare_objects("v", b, a, ok_align())) == [("pillow", "unchanged")] * 2


def test_low_score_after_still_matches():
    f = compare_objects("v", [det("kettle", 100, 100, score=0.5)], [det("kettle", 100, 100, score=0.2)], ok_align())
    assert types(f) == [("kettle", "unchanged")]


def test_weak_unmatched_after_is_dropped():
    assert compare_objects("v", [], [det("mug", 100, 100, score=0.2)], ok_align()) == []


def test_partly_uncovered_is_not_verifiable():
    cov = np.ones((720, 1280), bool)
    cov[:, 1200:] = False
    f = compare_objects("v", [det("tv", 1150, 100)], [], ok_align(coverage=cov))
    assert f[0].type == T.NOT_VERIFIABLE and f[0].severity is None


def test_projection_used():
    H = np.array([[1, 0, 50], [0, 1, 0], [0, 0, 1]], float)  # after -> before: +50 px
    f = compare_objects("v", [det("tv", 400, 100)], [det("tv", 350, 100)], ok_align(H=H))
    assert types(f) == [("tv", "unchanged")]


def test_embedding_supports_far_move():
    e = np.array([1.0, 0.0, 0.0])
    e2 = np.array([0.95, np.sqrt(1 - 0.95 ** 2), 0.0])
    f = compare_objects("v", [det("chair", 100, 100, emb=e)], [det("chair", 1100, 500, emb=e2)], ok_align())
    assert types(f) == [("chair", "moved")]


def test_far_move_without_embedding_splits():
    f = compare_objects("v", [det("chair", 100, 100)], [det("chair", 1100, 500)], ok_align())
    assert types(f) == [("chair", "missing"), ("chair", "new_item")]


def test_new_item_outside_before_view_not_reported():
    H = np.array([[1, 0, 1000], [0, 1, 0], [0, 0, 1]], float)  # after x=400 -> before x=1400 (off-frame)
    cov = np.ones((720, 1280), bool)
    f = compare_objects("v", [], [det("towel", 400, 100)], ok_align(H=H, coverage=cov))
    assert f == []


def test_low_score_before_not_new_item():
    f = compare_objects("v", [det("tv", 100, 100, score=0.30)], [det("tv", 100, 100, score=0.60)], ok_align())
    assert all(x.type != T.NEW_ITEM for x in f)


def test_weak_before_unpaired_is_dropped():
    assert compare_objects("v", [det("tv", 100, 100, score=0.30)], [], ok_align()) == []


def test_label_swap_same_place_not_missing():
    f = compare_objects("v", [det("kettle", 100, 100)], [det("mug", 105, 100)], ok_align())
    assert types(f) == [("kettle", "not_verifiable")]


def test_missing_and_new_get_expected_location_on_other_frame():
    H = np.array([[1, 0, 50], [0, 1, 0], [0, 0, 1]], float)  # after -> before: +50 px
    f = compare_objects("v", [det("tv", 400, 100)], [det("towel", 700, 300)], ok_align(H=H))
    missing = next(x for x in f if x.type == T.MISSING)
    new = next(x for x in f if x.type == T.NEW_ITEM)
    assert missing.box_after == BBox(350, 100, 450, 200)   # where the tv should be in the AFTER frame
    assert new.box_before == BBox(750, 300, 850, 400)      # where the towel would be in the BEFORE frame
