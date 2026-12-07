from typing import Annotated

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, Path, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import storage
from ..db import get_session
from ..models import ReferenceView, Room

router = APIRouter(prefix="/rooms", tags=["rooms"])
DB = Annotated[Session, Depends(get_session)]
ViewId = Annotated[str, Path(pattern=storage.VIEW_ID.pattern)]


class RoomIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    inventory: list[str] = []


def room_out(room: Room) -> dict:
    return {
        "id": room.id, "name": room.name, "inventory": room.inventory, "created_at": room.created_at.isoformat(),
        "references": [{"view_id": r.view_id, "url": storage.url(r.image_path)} for r in room.references],
    }


def get_room(db: Session, room_id: int) -> Room:
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(404, "room not found")
    return room


@router.post("", status_code=201)
def create_room(body: RoomIn, db: DB):
    room = Room(name=body.name, inventory=body.inventory)
    db.add(room)
    db.commit()
    return room_out(room)


@router.get("")
def list_rooms(db: DB):
    return [room_out(r) for r in db.scalars(select(Room).order_by(Room.id))]


@router.get("/{room_id}")
def read_room(room_id: int, db: DB):
    return room_out(get_room(db, room_id))


@router.put("/{room_id}/references/{view_id}")
def put_reference(room_id: int, view_id: ViewId, image: Annotated[UploadFile, File()], db: DB):
    room = get_room(db, room_id)
    data = image.file.read()
    ext = storage.image_ext(data)
    if ext is None or cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) is None:
        raise HTTPException(422, "upload a JPG, PNG or WebP image (convert HEIC first)")
    rel = storage.save_bytes(data, f"rooms/{room.id}/refs/{view_id}.{ext}")
    ref = db.scalar(select(ReferenceView).where(ReferenceView.room_id == room.id, ReferenceView.view_id == view_id))
    if ref is None:
        db.add(ReferenceView(room_id=room.id, view_id=view_id, image_path=rel))
    else:
        if ref.image_path != rel:
            storage.root().joinpath(ref.image_path).unlink(missing_ok=True)
        ref.image_path = rel
    db.commit()
    db.refresh(room)
    return room_out(room)
