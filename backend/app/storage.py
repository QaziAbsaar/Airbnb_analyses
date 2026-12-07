"""Files under MEDIA_ROOT. The database stores only paths relative to it."""
import re
from pathlib import Path

from .settings import current

VIEW_ID = re.compile(r"^[a-z0-9_-]{1,40}$")


def root() -> Path:
    r = Path(current().media_root).resolve()
    r.mkdir(parents=True, exist_ok=True)
    return r


def abs_path(rel: str) -> Path:
    """Resolve a stored relative path; refuse anything that escapes MEDIA_ROOT."""
    p = (root() / rel).resolve()
    if not p.is_relative_to(root()) or not p.is_file():
        raise FileNotFoundError(rel)
    return p


def save_bytes(data: bytes, rel: str) -> str:
    p = (root() / rel).resolve()
    if not p.is_relative_to(root()):
        raise ValueError(f"bad path {rel}")
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(p)
    return str(p.relative_to(root()))


def image_ext(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG"):
        return "png"
    if data.startswith(b"\xff\xd8"):
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def url(rel: str) -> str:
    return f"/media/{rel}"
