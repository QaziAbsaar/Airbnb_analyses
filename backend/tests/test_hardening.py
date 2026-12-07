from datetime import datetime, timedelta, timezone

from app import db, jobs
from app.main import create_app
from app.models import Comparison, FindingRow, Inspection, Keyframe
from test_comparisons import pair  # noqa: F401


def _review_all(client, cid):
    for f in client.get(f"/comparisons/{cid}/findings").json():
        if f["review_status"] == "pending":
            client.patch(f"/findings/{f['id']}", json={"review_status": "confirmed", "note": "<font size=40>x</font> a<b"})


def test_report_escapes_free_text(client, pair):
    room, b, a = pair
    with db.SessionLocal() as s:
        from app.models import Room
        s.get(Room, room["id"]).name = "Suite <b>1"
        s.commit()
    cid = client.post("/comparisons", json={"before_id": b, "after_id": a}).json()["id"]
    _review_all(client, cid)
    r = client.get(f"/comparisons/{cid}/report.pdf")
    # ReportLab splits runs at "<"; the tag text appearing at all proves it was printed, not interpreted
    assert r.status_code == 200 and b"font size=40" in r.content and b"Suite <" in r.content


def test_reviews_locked_after_report(client, pair):
    _, b, a = pair
    cid = client.post("/comparisons", json={"before_id": b, "after_id": a}).json()["id"]
    _review_all(client, cid)
    assert client.get(f"/comparisons/{cid}/report.pdf").status_code == 200
    fid = client.get(f"/comparisons/{cid}/findings").json()[0]["id"]
    assert client.patch(f"/findings/{fid}", json={"review_status": "rejected"}).status_code == 409
    assert client.get(f"/comparisons/{cid}").json()["reported_at"]


def test_stale_jobs_marked_failed_on_startup(settings, app):
    old = datetime.now(timezone.utc) - timedelta(hours=3)
    with db.SessionLocal() as s:
        from app.models import Room
        room = Room(name="r"); s.add(room); s.flush()
        stale = Inspection(room_id=room.id, stage="before", video_path="x", status="processing", created_at=old)
        fresh = Inspection(room_id=room.id, stage="before", video_path="x", status="queued")
        s.add_all([stale, fresh]); s.commit()
        sid, fid = stale.id, fresh.id
    create_app(settings)  # restart
    with db.SessionLocal() as s:
        assert s.get(Inspection, sid).status == "failed" and "interrupted" in s.get(Inspection, sid).error
        assert s.get(Inspection, fid).status == "queued"


def test_enqueue_failure_marks_failed_and_503(client, pair, monkeypatch):
    _, b, a = pair

    def down(*args):
        raise ConnectionError("redis down")
    monkeypatch.setattr(jobs, "enqueue", down)
    r = client.post("/comparisons", json={"before_id": b, "after_id": a})
    assert r.status_code == 503
    with db.SessionLocal() as s:
        assert {c.status for c in s.query(Comparison)} == {"failed"}


def test_retry_failed_comparison(client, pair, monkeypatch):
    from app import ml
    real = ml.get_models
    monkeypatch.setattr(ml, "get_models", lambda: (_ for _ in ()).throw(RuntimeError("no weights")))
    _, b, a = pair
    cid = client.post("/comparisons", json={"before_id": b, "after_id": a}).json()["id"]
    assert client.get(f"/comparisons/{cid}").json()["status"] == "failed"
    monkeypatch.setattr(ml, "get_models", real)
    assert client.post(f"/comparisons/{cid}/retry").status_code == 202
    assert client.get(f"/comparisons/{cid}").json()["status"] == "done"
    assert client.post(f"/comparisons/{cid}/retry").status_code == 409  # only failed jobs can be retried


def test_login_rate_limited(anon):
    for _ in range(5):
        assert anon.post("/auth/login", json={"password": "wrong"}).status_code == 401
    assert anon.post("/auth/login", json={"password": "pw"}).status_code == 429


def test_room_lists_inspections_and_comparisons(client, pair):
    room, b, a = pair
    cid = client.post("/comparisons", json={"before_id": b, "after_id": a}).json()["id"]
    ins = client.get(f"/rooms/{room['id']}/inspections").json()
    assert [(i["id"], i["stage"]) for i in ins] == [(a, "after"), (b, "before")]  # newest first
    assert [c["id"] for c in client.get(f"/rooms/{room['id']}/comparisons").json()] == [cid]


def test_cors_preflight_when_frontend_origin_set(settings):
    from fastapi.testclient import TestClient
    settings.frontend_origin = "http://localhost:3000"
    c = TestClient(create_app(settings))
    r = c.options("/rooms", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert r.headers["access-control-allow-credentials"] == "true"


def test_comparison_without_common_views_409(client, make_room):
    room = make_room(refs=("bed", "desk"))
    with db.SessionLocal() as s:
        b = Inspection(room_id=room["id"], stage="before", video_path="x", status="needs_recapture", missing_views=["desk"])
        a = Inspection(room_id=room["id"], stage="after", video_path="x", status="needs_recapture", missing_views=["bed"])
        s.add_all([b, a]); s.flush()
        s.add_all([Keyframe(inspection_id=b.id, view_id="bed", image_path="x", sharpness=1),
                   Keyframe(inspection_id=a.id, view_id="desk", image_path="y", sharpness=1)])
        s.commit()
        bid, aid = b.id, a.id
    r = client.post("/comparisons", json={"before_id": bid, "after_id": aid})
    assert r.status_code == 409 and "no views" in r.json()["detail"]


def test_reviews_locked_before_report_is_built(client, pair, monkeypatch):
    """A decision sent while the PDF is being built must be refused, not silently left out of the report."""
    from app import report
    _, b, a = pair
    cid = client.post("/comparisons", json={"before_id": b, "after_id": a}).json()["id"]
    _review_all(client, cid)
    fid = client.get(f"/comparisons/{cid}/findings").json()[0]["id"]
    real, seen = report.build_report, {}

    def build(*args, **kw):
        seen["patch"] = client.patch(f"/findings/{fid}", json={"review_status": "rejected"}).status_code
        return real(*args, **kw)
    monkeypatch.setattr(report, "build_report", build)
    assert client.get(f"/comparisons/{cid}/report.pdf").status_code == 200
    assert seen["patch"] == 409
