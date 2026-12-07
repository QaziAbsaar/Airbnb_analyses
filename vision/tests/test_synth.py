import numpy as np

from roomcheck.synth import add_stain, move_object, remove_object
from roomcheck.types import BBox


def changed(a, b):
    return np.abs(a.astype(int) - b.astype(int)).sum(axis=2) > 0


def test_remove_object_changes_only_box_area(scene):
    img = scene(seed=1)
    out = remove_object(img, BBox(500, 300, 600, 400))
    ch = changed(img, out)
    assert ch[300:400, 500:600].mean() > 0.5
    assert not ch[:250, :].any() and not ch[:, :450].any()


def test_move_object(scene):
    img = scene(seed=1)
    out, box = move_object(img, BBox(500, 300, 600, 400), 200, 50)
    assert box == BBox(700, 350, 800, 450)
    assert np.array_equal(out[350:450, 700:800], img[300:400, 500:600])


def test_move_object_clipped_to_image(scene):
    img = scene(seed=1)
    out, box = move_object(img, BBox(1200, 300, 1270, 400), 100, 0)
    assert box.x2 <= 1280 and out.shape == img.shape


def test_add_stain(scene):
    img = scene(seed=1)
    out, box = add_stain(img, (640, 360), 40, np.random.default_rng(0))
    ch = changed(img, out)
    ys, xs = np.nonzero(ch)
    assert ch.any() and xs.min() >= box.x1 and xs.max() < box.x2 and ys.min() >= box.y1 and ys.max() < box.y2
    out2, box2 = add_stain(img, (640, 360), 40, np.random.default_rng(0))
    assert np.array_equal(out, out2) and box == box2
    _, edge = add_stain(img, (5, 5), 40, np.random.default_rng(1))
    assert edge.x1 >= 0 and edge.y1 >= 0
