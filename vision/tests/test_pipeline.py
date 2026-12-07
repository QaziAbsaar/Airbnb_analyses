import json

import cv2
import numpy as np

import roomcheck.cli as cli
from roomcheck.detect import FakeDetector
from roomcheck.pipeline import inspect_views
from roomcheck.surface import PixelChange
from roomcheck.synth import add_stain, remove_object
from roomcheck.types import BBox, Detection, FindingType as T


def kinds(res):
    return sorted((f.view_id, f.type.value, f.label) for f in res.findings)


def test_stain_reported_as_damage(scene):
    b = scene(seed=1)
    a, _ = add_stain(b, (640, 360), 40, np.random.default_rng(0))
    res = inspect_views({"bed": b}, {"bed": a}, FakeDetector([]), PixelChange())
    assert kinds(res) == [("bed", "damage", "unknown")] and res.missing_views == []


def test_missing_object_not_double_reported(scene):
    b = scene(seed=1)
    box = BBox(500, 300, 620, 420)
    a = remove_object(b, box)
    det = lambda img: [Detection("bedside_lamp", 0.9, box)] if img is b else []
    res = inspect_views({"bed": b}, {"bed": a}, det, PixelChange())
    assert kinds(res) == [("bed", "missing", "bedside_lamp")]


def test_lighting_change_no_damage(scene):
    b = scene(seed=1)
    a = (b * 0.75).astype(np.uint8)
    assert inspect_views({"bed": b}, {"bed": a}, FakeDetector([]), PixelChange()).findings == []


def test_view_missing_in_after(scene):
    b = scene(seed=2)
    det = FakeDetector([Detection("tv", 0.9, BBox(10, 10, 100, 100))])
    res = inspect_views({"bath": b}, {}, det, PixelChange())
    assert res.missing_views == ["bath"] and kinds(res) == [("bath", "not_verifiable", "tv")]


def test_objects_only_when_no_change_model(scene):
    b = scene(seed=1)
    a, _ = add_stain(b, (640, 360), 40, np.random.default_rng(0))
    assert inspect_views({"bed": b}, {"bed": a}, FakeDetector([]), None).findings == []


def test_cli_inspect_end_to_end(tmp_path, scene, write_video, monkeypatch):
    refs = tmp_path / "refs"; refs.mkdir()
    b = scene(seed=1)
    cv2.imwrite(str(refs / "bed.png"), b)
    cv2.imwrite(str(refs / "desk.png"), scene(seed=5))
    a, _ = add_stain(b, (640, 360), 50, np.random.default_rng(0))
    write_video(tmp_path / "before.mp4", [b] * 30)
    write_video(tmp_path / "after.mp4", [a] * 30)
    monkeypatch.setattr(cli, "_load_detector", lambda args: FakeDetector([]))
    out = tmp_path / "out"
    code = cli.main(["inspect", "--before-video", str(tmp_path / "before.mp4"), "--after-video", str(tmp_path / "after.mp4"),
                     "--refs", str(refs), "--weights", "x.pt", "--change", "pixel", "--out", str(out)])
    data = json.loads((out / "findings.json").read_text())
    assert code == 2 and data["missing_views"] == ["desk"]
    assert [(f["view_id"], f["type"]) for f in data["findings"]] == [("bed", "damage")]
    assert (out / "before" / "bed.jpg").exists() and (out / "after" / "bed.jpg").exists()


def test_massive_change_not_verifiable(scene):
    b = scene(seed=1)
    a = b.copy(); a[100:620, 200:1100] = scene(seed=9)[100:620, 200:1100]  # ~50% of view replaced
    res = inspect_views({"bed": b}, {"bed": a}, FakeDetector([]), PixelChange())
    assert kinds(res) == [("bed", "not_verifiable", "surface")]


def test_suspect_gate_runs_before_explained_regions_are_dropped(scene):
    b = scene(seed=1)
    big = BBox(200, 100, 1100, 620)
    a = b.copy(); a[300:620, 200:1100] = scene(seed=9)[300:620, 200:1100]
    det = lambda img: [Detection("bed", 0.9, big)] if img is b else []
    res = inspect_views({"bed": b}, {"bed": a}, det, PixelChange())
    assert ("bed", "not_verifiable", "surface") in kinds(res) and all(f.type != T.DAMAGE for f in res.findings)


def test_alignment_failure_reports_surface_not_verifiable(scene):
    res = inspect_views({"wall": scene(seed=1)}, {"wall": scene(seed=2)}, FakeDetector([]), PixelChange())
    assert kinds(res) == [("wall", "not_verifiable", "surface")]


def test_cli_missing_ml_libs_friendly_error(tmp_path, scene, write_video, monkeypatch, capsys):
    refs = tmp_path / "refs"; refs.mkdir()
    cv2.imwrite(str(refs / "bed.png"), scene(seed=1))
    write_video(tmp_path / "v.mp4", [scene(seed=1)] * 10)

    def boom(args):
        raise ImportError("No module named 'ultralytics'")
    monkeypatch.setattr(cli, "_load_detector", boom)
    code = cli.main(["inspect", "--before-video", str(tmp_path / "v.mp4"), "--after-video", str(tmp_path / "v.mp4"),
                     "--refs", str(refs), "--weights", "x.pt", "--out", str(tmp_path / "o")])
    assert code == 1 and "pip install" in capsys.readouterr().err
