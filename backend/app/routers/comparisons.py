from datetime import datetime, timezone
from typing import Annotated, Literal

import cv2
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import jobs, report, storage
from ..db import get_session
from ..models import Comparison, FindingRow
from .inspections import get_inspection

router = APIRouter(tags=["comparisons"])
DB = Annotated[Session, Depends(get_session)]
_SEV = {"high": 0, "medium": 1, "low": 2, None: 3}
_READY = {"done", "needs_recapture"}


class ComparisonIn(BaseModel):
    before_id: int
    after_id: int


class Review(BaseModel):
    review_status: Literal["confirmed", "rejected"]
    note: str | None = Field(default=None, max_length=2000)


def get_comparison(db: Session, comparison_id: int) -> Comparison:
    c = db.get(Comparison, comparison_id)
    if c is None:
        raise HTTPException(404, "comparison not found")
    return c


def comparison_missing_views(c: Comparison) -> list[str]:
    return sorted(set(c.before.missing_views) | set(c.after.missing_views))


def comparison_out(c: Comparison) -> dict:
    counts = {"pending": 0, "confirmed": 0, "rejected": 0}
    for f in c.findings:
        if f.type != "unchanged":
            counts[f.review_status] += 1
    return {"id": c.id, "before_id": c.before_id, "after_id": c.after_id, "room_id": c.before.room_id,
            "status": c.status, "error": c.error, "missing_views": comparison_missing_views(c), "counts": counts,
            "created_at": c.created_at.isoformat(),
            "reported_at": c.reported_at.isoformat() if c.reported_at else None}


def finding_out(f: FindingRow, before_urls: dict, after_urls: dict) -> dict:
    return {"id": f.id, "view_id": f.view_id, "type": f.type, "label": f.label, "confidence": f.confidence,
            "severity": f.severity, "damage_type": f.damage_type, "box_before": f.box_before, "box_after": f.box_after,
            "review_status": f.review_status, "reviewer_note": f.reviewer_note,
            "reviewed_at": f.reviewed_at.isoformat() if f.reviewed_at else None,
            "before_url": before_urls.get(f.view_id), "after_url": after_urls.get(f.view_id)}


@router.post("/comparisons", status_code=202)
def create_comparison(body: ComparisonIn, db: DB, background: BackgroundTasks):
    b, a = get_inspection(db, body.before_id), get_inspection(db, body.after_id)
    if b.room_id != a.room_id:
        raise HTTPException(409, "inspections belong to different rooms")
    if b.stage != "before" or a.stage != "after":
        raise HTTPException(409, "before_id must be a 'before' inspection and after_id an 'after' inspection")
    if b.status not in _READY or a.status not in _READY:
        raise HTTPException(409, "both inspections must finish processing first")
    if not {k.view_id for k in b.keyframes} & {k.view_id for k in a.keyframes}:
        raise HTTPException(409, "the two inspections have no views in common; re-record the missing views")
    c = Comparison(before_id=b.id, after_id=a.id)
    db.add(c)
    db.commit()
    jobs.submit(background, db, c, jobs.run_comparison)
    return {"id": c.id, "status": c.status}


@router.post("/comparisons/{comparison_id}/retry", status_code=202)
def retry_comparison(comparison_id: int, db: DB, background: BackgroundTasks):
    c = get_comparison(db, comparison_id)
    if c.status != "failed":
        raise HTTPException(409, "only failed comparisons can be retried")
    c.status, c.error = "queued", None
    db.commit()
    jobs.submit(background, db, c, jobs.run_comparison)
    return {"id": c.id, "status": c.status}


@router.get("/rooms/{room_id}/comparisons")
def list_room_comparisons(room_id: int, db: DB):
    from ..models import Inspection

    rows = (db.query(Comparison).join(Inspection, Comparison.before_id == Inspection.id)
            .filter(Inspection.room_id == room_id).order_by(Comparison.id.desc()))
    return [comparison_out(c) for c in rows]


@router.get("/comparisons/{comparison_id}")
def read_comparison(comparison_id: int, db: DB):
    return comparison_out(get_comparison(db, comparison_id))


@router.get("/comparisons/{comparison_id}/findings")
def list_findings(comparison_id: int, db: DB):
    c = get_comparison(db, comparison_id)
    bu = {k.view_id: storage.url(k.image_path) for k in c.before.keyframes}
    au = {k.view_id: storage.url(k.image_path) for k in c.after.keyframes}
    rows = sorted(c.findings, key=lambda f: (f.type == "unchanged", _SEV.get(f.severity, 3), -f.confidence))
    return [finding_out(f, bu, au) for f in rows]


@router.patch("/findings/{finding_id}")
def review_finding(finding_id: int, body: Review, db: DB):
    f = db.get(FindingRow, finding_id)
    if f is None:
        raise HTTPException(404, "finding not found")
    # row lock (PostgreSQL): a decision and the report lock never interleave
    if db.get(Comparison, f.comparison_id, with_for_update=True).reported_at is not None:
        raise HTTPException(409, "a report was already issued for this comparison; findings are locked")
    f.review_status, f.reviewer_note = body.review_status, body.note
    f.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": f.id, "review_status": f.review_status}


@router.get("/comparisons/{comparison_id}/report.pdf")
def comparison_report(comparison_id: int, db: DB):
    c = get_comparison(db, comparison_id)
    if c.status != "done":
        raise HTTPException(409, "comparison has not finished")
    if any(f.review_status == "pending" for f in c.findings):
        raise HTTPException(409, "review every finding before generating the report")

    if c.reported_at is None:  # lock the reviews first: a decision sent while the PDF is built gets 409
        db.get(Comparison, c.id, with_for_update=True)
        c.reported_at = datetime.now(timezone.utc)
        db.commit()
    db.refresh(c, ["findings"])  # build from the decisions as locked

    def imgs(insp):
        return {k.view_id: cv2.imread(str(storage.abs_path(k.image_path))) for k in insp.keyframes}

    confirmed = [finding_out(f, {}, {}) for f in c.findings if f.review_status == "confirmed" and f.type != "unchanged"]
    confirmed.sort(key=lambda f: (_SEV.get(f["severity"], 3), -f["confidence"]))
    pdf = report.build_report(c.before.room.name, comparison_out(c), confirmed,
                              imgs(c.before), imgs(c.after), comparison_missing_views(c))
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="inspection-{c.id}.pdf"'})
