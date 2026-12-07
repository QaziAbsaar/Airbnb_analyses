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
