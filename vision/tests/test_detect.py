import numpy as np
import pytest

from roomcheck.detect import FakeDetector
from roomcheck.embed import attach_embeddings
from roomcheck.types import BBox, Detection


def test_fake_detector_returns_copy():
    d = [Detection("tv", 0.9, BBox(0, 0, 10, 10))]
    fd = FakeDetector(d)
    out = fd(np.zeros((10, 10, 3), np.uint8))
    assert out == d and out is not d


def test_attach_embeddings():
    dets = [Detection("tv", 0.9, BBox(0, 0, 10, 10)), Detection("mug", 0.8, BBox(5, 5, 9, 9))]
    out = attach_embeddings(np.zeros((20, 20, 3), np.uint8), dets, lambda img, boxes: np.eye(len(boxes), 4))
    assert np.array_equal(out[1].embedding, [0, 1, 0, 0]) and out[0].label == "tv"
    assert dets[0].embedding is None  # input untouched


def test_attach_embeddings_empty():
    assert attach_embeddings(np.zeros((5, 5, 3), np.uint8), [], lambda img, boxes: np.zeros((0, 4))) == []


def test_yolo_detector_smoke():
    pytest.importorskip("ultralytics")
    from roomcheck.detect import YoloDetector
    dets = YoloDetector("yolo11n.pt")(np.zeros((640, 640, 3), np.uint8))
    assert isinstance(dets, list)


def test_crop_box_on_edge_is_not_empty():
    from roomcheck.embed import crop_box
    img = np.zeros((100, 200, 3), np.uint8)
    for b in [BBox(200, 50, 200, 60), BBox(250, 150, 260, 160), BBox(-5, -5, 0, 0)]:
        c = crop_box(img, b)
        assert c.shape[0] >= 1 and c.shape[1] >= 1
