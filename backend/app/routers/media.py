from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from .. import storage

router = APIRouter(tags=["media"])


@router.get("/media/{path:path}")
def media(path: str):
    try:
        return FileResponse(storage.abs_path(path))
    except FileNotFoundError:
        raise HTTPException(404, "not found")
