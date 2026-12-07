import shutil
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from .. import jobs, storage
from ..db import get_session
from ..models import Inspection
from .rooms import get_room

router = APIRouter(tags=["inspections"])
DB = Annotated[Session, Depends(get_session)]


def inspection_out(i: Inspection) -> dict:
    return {
        "id": i.id, "room_id": i.room_id, "stage": i.stage, "status": i.status, "error": i.error,
        "missing_views": i.missing_views, "created_at": i.created_at.isoformat(),
        "keyframes": [{"view_id": k.view_id, "url": storage.url(k.image_path), "sharpness": round(k.sharpness, 1)}
                      for k in i.keyframes],
    }


def get_inspection(db: Session, inspection_id: int) -> Inspection:
    i = db.get(Inspection, inspection_id)
    if i is None:
        raise HTTPException(404, "inspection not found")
    return i


@router.post("/rooms/{room_id}/inspections", status_code=202)
def upload_inspection(room_id: int, stage: Annotated[Literal["before", "after"], Form()],
                      video: Annotated[UploadFile, File()], db: DB, background: BackgroundTasks):
    room = get_room(db, room_id)
    if not room.references:
        raise HTTPException(409, "add reference photos to the room first")
    insp = Inspection(room_id=room.id, stage=stage, video_path="")
    db.add(insp)
    db.flush()
    dest = storage.root() / f"inspections/{insp.id}/video.mp4"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as f:
        shutil.copyfileobj(video.file, f, 1024 * 1024)  # stream: phone videos can be hundreds of MB
    insp.video_path = str(dest.relative_to(storage.root()))
    db.commit()
    jobs.submit(background, db, insp, jobs.extract_keyframes)
    return {"id": insp.id, "status": insp.status}


@router.get("/rooms/{room_id}/inspections")
def list_room_inspections(room_id: int, db: DB):
    room = get_room(db, room_id)
    rows = db.query(Inspection).filter_by(room_id=room.id).order_by(Inspection.id.desc())
    return [inspection_out(i) for i in rows]


@router.post("/inspections/{inspection_id}/retry", status_code=202)
def retry_inspection(inspection_id: int, db: DB, background: BackgroundTasks):
    insp = get_inspection(db, inspection_id)
    if insp.status != "failed":
        raise HTTPException(409, "only failed inspections can be retried")
    insp.status, insp.error = "queued", None
    db.commit()
    jobs.submit(background, db, insp, jobs.extract_keyframes)
    return {"id": insp.id, "status": insp.status}


@router.get("/inspections/{inspection_id}")
def read_inspection(inspection_id: int, db: DB):
    return inspection_out(get_inspection(db, inspection_id))
