from test_comparisons import pair  # noqa: F401  (fixture)


def _run(client, pair):
    _, b, a = pair
    cid = client.post("/comparisons", json={"before_id": b, "after_id": a}).json()["id"]
    return cid, client.get(f"/comparisons/{cid}/findings").json()


def test_report_blocked_while_pending(client, pair):
    cid, findings = _run(client, pair)
    assert any(f["review_status"] == "pending" for f in findings)
    assert client.get(f"/comparisons/{cid}/report.pdf").status_code == 409


def test_report_contains_only_confirmed(client, pair):
    from app import db
    from app.models import FindingRow

    cid, _ = _run(client, pair)
    with db.SessionLocal() as s:  # a finding the reviewer will reject
        s.add(FindingRow(comparison_id=cid, view_id="bed", type="new_item", label="phantom_chair", confidence=0.5,
                         severity="low", box_after={"x1": 10, "y1": 10, "x2": 60, "y2": 60}))
        s.commit()
    findings = client.get(f"/comparisons/{cid}/findings").json()
    pending = [f for f in findings if f["review_status"] == "pending"]
    for f in pending:
        status = "confirmed" if f["label"] == "bedside_lamp" else "rejected"
        client.patch(f"/findings/{f['id']}", json={"review_status": status, "note": "checked on site"})
    rejected_labels = {f["label"] for f in pending if f["label"] != "bedside_lamp"}
    r = client.get(f"/comparisons/{cid}/report.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    pdf = r.content
    assert pdf.startswith(b"%PDF") and b"bedside_lamp" in pdf and b"decision support" in pdf
    assert b"checked on site" in pdf
    assert "phantom_chair" in rejected_labels
    for label in rejected_labels - {"bedside_lamp"}:
        assert label.encode() not in pdf
