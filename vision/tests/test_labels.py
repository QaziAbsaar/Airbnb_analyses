from roomcheck.labels import to_yolo_line, write_data_yaml
from roomcheck.types import BBox


def test_to_yolo_line():
    assert to_yolo_line(2, BBox(0, 0, 640, 360), 1280, 720) == "2 0.250000 0.250000 0.500000 0.500000"


def test_write_data_yaml(tmp_path):
    p = write_data_yaml(tmp_path, ["bed", "tv", "mug"])
    text = p.read_text()
    assert "train: images/train" in text and "val: images/val" in text
    assert text.index("0: bed") < text.index("1: tv") < text.index("2: mug")


def test_from_yolo_line_roundtrip():
    from roomcheck.labels import from_yolo_line
    assert from_yolo_line("2 0.250000 0.250000 0.500000 0.500000", 1280, 720) == (2, BBox(0, 0, 640, 360))
