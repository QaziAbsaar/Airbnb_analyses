import json

import cv2
import numpy as np

import roomcheck.cli as cli
from roomcheck.report_json import findings_to_json
from roomcheck.types import BBox, Detection, Finding, FindingType, Severity


def test_findings_to_json_roundtrip():
    f = Finding("bed", FindingType.MISSING, "tv", 0.9, Severity.HIGH, BBox(1, 2, 3, 4))
    out = json.loads(json.dumps(findings_to_json([f])))
    assert out[0]["type"] == "missing" and out[0]["severity"] == "high"
    assert out[0]["box_before"] == {"x1": 1, "y1": 2, "x2": 3, "y2": 4} and out[0]["box_after"] is None


class MarkerDetector:
    """Sees a lamp only where the image has a pure red pixel at (0, 0)."""

    def __call__(self, img):
        if tuple(img[0, 0]) == (0, 0, 255):
            return [Detection("bedside_lamp", 0.9, BBox(300, 200, 400, 300))]
        return []


def test_cli_compare_reports_missing(tmp_path, scene, monkeypatch, capsys):
    before, after = tmp_path / "before", tmp_path / "after"
    before.mkdir(); after.mkdir()
    img = scene(seed=1)
    marked = img.copy(); marked[0, 0] = (0, 0, 255)
    cv2.imwrite(str(before / "bed.png"), marked)
    cv2.imwrite(str(after / "bed.png"), img)
    cv2.imwrite(str(before / "bath.png"), scene(seed=2))  # no after view -> warning only
    monkeypatch.setattr(cli, "_load_detector", lambda args: MarkerDetector())
    out_json = tmp_path / "f.json"
    code = cli.main(["compare", "--before", str(before), "--after", str(after), "--weights", "x.pt",
                     "--json", str(out_json)])
    data = json.loads(out_json.read_text())
    assert code == 0
    assert [(d["view_id"], d["type"], d["label"], d["severity"]) for d in data] == [("bed", "missing", "bedside_lamp", "high")]
    out, err = capsys.readouterr()
    assert "bath" in err and "missing" in out


def test_cli_view_without_after_is_not_verifiable(tmp_path, scene, monkeypatch):
    before, after = tmp_path / "before", tmp_path / "after"
    before.mkdir(); after.mkdir()
    marked = scene(seed=2); marked[0, 0] = (0, 0, 255)
    cv2.imwrite(str(before / "bath.png"), marked)
    monkeypatch.setattr(cli, "_load_detector", lambda args: MarkerDetector())
    out_json = tmp_path / "f.json"
    cli.main(["compare", "--before", str(before), "--after", str(after), "--weights", "x.pt", "--json", str(out_json)])
    data = json.loads(out_json.read_text())
    assert [(d["view_id"], d["type"]) for d in data] == [("bath", "not_verifiable")]
