import numpy as np
import pytest
from roomcheck.synth import remove_object
from roomcheck.types import BBox, Detection

from app import db
from app.models import Inspection
from conftest import vision

LAMP = BBox(500, 300, 620, 420)


class LampDetector:
    """Sees the lamp only where the image still looks like the original scene at LAMP."""

    def __init__(self):
        self.ref = vision.make_scene(seed=1)[300:420, 500:620].astype(int)

    def __call__(self, img):
        crop = img[300:420, 500:620].astype(int)
        present = crop.shape == self.ref.shape and np.abs(crop - self.ref).mean() < 15
        return [Detection("bedside_lamp", 0.9, LAMP)] if present else []


@pytest.fixture
def pair(client, make_room, tmp_path, fake_models):
    """Room with ref 'bed'; BEFORE video = scene 1, AFTER video = scene 1 with the lamp removed."""
    import cv2
    fake_models.detector = LampDetector()
    room = make_room(refs=("bed",))
    before = client.post(f"/rooms/{room['id']}/inspections", data={"stage": "before"},
                         files={"video": ("b.mp4", _video(tmp_path, vision.make_scene(seed=1), "b.mp4"), "video/mp4")}).json()
    after_img = remove_object(vision.make_scene(seed=1), LAMP)
    after = client.post(f"/rooms/{room['id']}/inspections", data={"stage": "after"},
                        files={"video": ("a.mp4", _video(tmp_path, after_img, "a.mp4"), "video/mp4")}).json()
    return room, before["id"], after["id"]


def _video(tmp_path, img, name):
    p = tmp_path / name
    vision.write_video_file(p, [img] * 12, fps=12)
    return p.read_bytes()


def test_comparison_happy_path_and_review(client, pair):
    _, b, a = pair
    r = client.post("/comparisons", json={"before_id": b, "after_id": a})
    assert r.status_code == 202
    cid = r.json()["id"]
    comp = client.get(f"/comparisons/{cid}").json()
    assert comp["status"] == "done", comp
    findings = client.get(f"/comparisons/{cid}/findings").json()
    lamp = [f for f in findings if f["label"] == "bedside_lamp"]
    assert lamp and lamp[0]["type"] == "missing" and lamp[0]["severity"] == "high" and lamp[0]["review_status"] == "pending"
    assert findings[0]["before_url"].startswith("/media/") and findings[0]["after_url"].startswith("/media/")
    assert findings[0]["severity"] == "high"  # most severe first

    assert client.patch(f"/findings/{lamp[0]['id']}", json={"review_status": "confirmed", "note": "gone"}).status_code == 200
    counts = client.get(f"/comparisons/{cid}").json()["counts"]
    assert counts["confirmed"] >= 1
    assert client.patch(f"/findings/{lamp[0]['id']}", json={"review_status": "maybe"}).status_code == 422


def test_comparison_validation(client, pair, make_room):
    room, b, a = pair
    assert client.post("/comparisons", json={"before_id": a, "after_id": b}).status_code == 409  # swapped stages
    other = make_room(name="Room 202", refs=("bed",))
    with db.SessionLocal() as s:
        o = Inspection(room_id=other["id"], stage="after", video_path="x", status="done")
        q = Inspection(room_id=room["id"], stage="after", video_path="x", status="queued")
        s.add_all([o, q]); s.commit()
        oid, qid = o.id, q.id
    assert client.post("/comparisons", json={"before_id": b, "after_id": oid}).status_code == 409  # different rooms
    assert client.post("/comparisons", json={"before_id": b, "after_id": qid}).status_code == 409  # not processed
    assert client.post("/comparisons", json={"before_id": b, "after_id": 999}).status_code == 404


def test_comparison_job_failure(client, pair, monkeypatch):
    from app import ml

    def boom():
        raise RuntimeError("model weights not found")
    monkeypatch.setattr(ml, "get_models", boom)
    _, b, a = pair
    cid = client.post("/comparisons", json={"before_id": b, "after_id": a}).json()["id"]
    comp = client.get(f"/comparisons/{cid}").json()
    assert comp["status"] == "failed" and "weights" in comp["error"]


def test_unknown_finding_404(client):
    assert client.patch("/findings/999", json={"review_status": "confirmed"}).status_code == 404
