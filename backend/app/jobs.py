"""Background jobs. Each opens its own DB session; any exception marks the record failed (never stuck)."""
import cv2
from fastapi import BackgroundTasks
from roomcheck.frames import sample_frames
from roomcheck.keyframes import missing_views, select_keyframes

from . import db, storage
from .models import Inspection, Keyframe, ReferenceView
from .settings import current


def enqueue(background: BackgroundTasks, fn, *args) -> None:
    """RQ when REDIS_URL is set (separate GPU worker); otherwise run after the response in this process."""
    url = current().redis_url
    if url:
        from redis import Redis
        from rq import Queue

        Queue("roomcheck", connection=Redis.from_url(url)).enqueue(fn, *args, job_timeout=3600)
    else:
        background.add_task(fn, *args)


STALE_AFTER_H = 2  # > RQ job_timeout (1 h): anything older still queued/processing was interrupted


def fail_stale_jobs() -> None:
    """On startup: jobs whose process died (OOM, restart) would otherwise stay queued/processing forever."""
    from datetime import datetime, timedelta, timezone

    from .models import Comparison

    cutoff = datetime.now(timezone.utc) - timedelta(hours=STALE_AFTER_H)
    with db.SessionLocal() as s:
        for model in (Inspection, Comparison):
            for row in s.query(model).filter(model.status.in_(["queued", "processing"])):
                created = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=timezone.utc)
                if created < cutoff:
                    row.status, row.error = "failed", "interrupted (worker stopped); use retry"
        s.commit()


def submit(background: BackgroundTasks, s, record, fn) -> None:
    """Enqueue fn(record.id); if the queue is unreachable mark the record failed and answer 503."""
    from fastapi import HTTPException

    try:
        enqueue(background, fn, record.id)
    except Exception as e:  # noqa: BLE001
        record.status, record.error = "failed", f"could not queue job: {e}"
        s.commit()
        raise HTTPException(503, "job queue unavailable; retry later")


def _ensure_db() -> None:
    if db.SessionLocal.kw.get("bind") is None:  # RQ worker process
        db.init_db(current().database_url)


def extract_keyframes(inspection_id: int) -> None:
    _ensure_db()
    with db.SessionLocal() as s:
        insp = s.get(Inspection, inspection_id)
        insp.status, insp.error = "processing", None
        s.commit()
        try:
            refs, unreadable = {}, []
            for ref in s.query(ReferenceView).filter_by(room_id=insp.room_id).order_by(ReferenceView.view_id):
                img = cv2.imread(str(storage.abs_path(ref.image_path)))
                if img is None:
                    unreadable.append(ref.view_id)
                else:
                    refs[ref.view_id] = img
            sel = select_keyframes(sample_frames(storage.abs_path(insp.video_path)), refs)
            s.query(Keyframe).filter_by(inspection_id=insp.id).delete()
            for view_id, kf in sel.items():
                if kf is None:
                    continue
                data = cv2.imencode(".jpg", kf.frame.image, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()
                rel = storage.save_bytes(data, f"inspections/{insp.id}/{view_id}.jpg")
                s.add(Keyframe(inspection_id=insp.id, view_id=view_id, image_path=rel, sharpness=kf.sharpness))
            insp.missing_views = sorted(set(missing_views(sel)) | set(unreadable))
            insp.status = "needs_recapture" if insp.missing_views else "done"
        except Exception as e:  # noqa: BLE001 — record any failure for the user instead of leaving 'processing'
            s.rollback()
            insp = s.get(Inspection, inspection_id)
            insp.status, insp.error = "failed", f"{type(e).__name__}: {e}"
        s.commit()


def run_comparison(comparison_id: int) -> None:
    from roomcheck.pipeline import inspect_views
    from roomcheck.report_json import findings_to_json

    from . import ml
    from .models import Comparison, FindingRow

    _ensure_db()
    with db.SessionLocal() as s:
        comp = s.get(Comparison, comparison_id)
        comp.status, comp.error = "processing", None
        s.commit()
        try:
            def load(insp):
                return {k.view_id: cv2.imread(str(storage.abs_path(k.image_path))) for k in insp.keyframes}

            m = ml.get_models()
            res = inspect_views(load(comp.before), load(comp.after), m.detector, m.change_model, m.damage_clf, m.embedder)
            s.query(FindingRow).filter_by(comparison_id=comp.id).delete()
            for f in findings_to_json(res.findings):
                s.add(FindingRow(
                    comparison_id=comp.id, view_id=f["view_id"], type=f["type"], label=f["label"],
                    confidence=f["confidence"], severity=f["severity"], damage_type=f["damage_type"],
                    box_before=f["box_before"], box_after=f["box_after"],
                    # 'unchanged' needs no human decision; everything else waits for review
                    review_status="confirmed" if f["type"] == "unchanged" else "pending",
                ))
            comp.status = "done"
        except Exception as e:  # noqa: BLE001
            s.rollback()
            comp = s.get(Comparison, comparison_id)
            comp.status, comp.error = "failed", f"{type(e).__name__}: {e}"
        s.commit()
