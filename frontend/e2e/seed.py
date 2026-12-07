"""Seed a throwaway backend DB for the Playwright run: one room, before/after keyframes, a finished comparison."""
import os
import sys
from pathlib import Path

import cv2
import numpy as np

run = Path(sys.argv[1]).resolve()
os.environ.update(DATABASE_URL=f"sqlite:///{run}/e2e.db", MEDIA_ROOT=str(run / "media"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app import db, storage  # noqa: E402
from app.models import Comparison, FindingRow, Inspection, Keyframe, ReferenceView, Room  # noqa: E402
from app.settings import Settings, set_current  # noqa: E402

set_current(Settings(database_url=os.environ["DATABASE_URL"], media_root=os.environ["MEDIA_ROOT"],
                     staff_password="e2e-pass", secret_key="e2e-secret-key-0123456789"))
db.init_db(os.environ["DATABASE_URL"])


def scene(view: str, lamp: bool, stain: bool) -> bytes:
    rng = np.random.default_rng(len(view))
    img = np.full((720, 960, 3), (215, 225, 230), np.uint8)
    img[480:] = (120, 140, 160)                                     # floor
    cv2.rectangle(img, (180, 330), (700, 560), (240, 240, 245), -1)  # bed
    cv2.rectangle(img, (180, 300), (700, 340), (90, 60, 40), -1)     # headboard
    for _ in range(40):  # texture so the picture is not flat
        x, y = rng.integers(0, 960), rng.integers(0, 300)
        cv2.circle(img, (int(x), int(y)), int(rng.integers(3, 12)), tuple(int(c) for c in rng.integers(100, 200, 3)), -1)
    if lamp:
        cv2.rectangle(img, (760, 330), (800, 470), (60, 60, 60), -1)
        cv2.ellipse(img, (780, 320), (50, 35), 0, 180, 360, (80, 190, 230), -1)
    if stain:
        cv2.ellipse(img, (430, 450), (45, 28), 20, 0, 360, (70, 110, 150), -1)
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tobytes()


def seed_room(s, name: str) -> None:
    room = Room(name=name)
    s.add(room)
    s.flush()
    for view in ("bed", "desk"):
        rel = f"rooms/{room.id}/refs/{view}.jpg"
        storage.save_bytes(scene(view, True, False), rel)
        s.add(ReferenceView(room_id=room.id, view_id=view, image_path=rel))
    before = Inspection(room_id=room.id, stage="before", video_path="x", status="done", missing_views=[])
    after = Inspection(room_id=room.id, stage="after", video_path="x", status="done", missing_views=[])
    s.add_all([before, after])
    s.flush()
    for insp, lamp, stain in ((before, True, False), (after, False, True)):
        for view in ("bed", "desk"):
            rel = f"inspections/{insp.id}/{view}.jpg"
            storage.save_bytes(scene(view, lamp if view == "bed" else True, stain if view == "bed" else False), rel)
            s.add(Keyframe(inspection_id=insp.id, view_id=view, image_path=rel, sharpness=300.0))
    c = Comparison(before_id=before.id, after_id=after.id, status="done")
    s.add(c)
    s.flush()
    lamp_box = {"x1": 725, "y1": 280, "x2": 835, "y2": 475}
    s.add_all([
        FindingRow(comparison_id=c.id, view_id="bed", type="missing", label="bedside_lamp", confidence=0.91, severity="high",
                   box_before=lamp_box, box_after=lamp_box),
        FindingRow(comparison_id=c.id, view_id="bed", type="damage", label="damage", damage_type="stain", confidence=0.74,
                   severity="medium", box_before={"x1": 380, "y1": 415, "x2": 480, "y2": 485},
                   box_after={"x1": 380, "y1": 415, "x2": 480, "y2": 485}),
        FindingRow(comparison_id=c.id, view_id="desk", type="unchanged", label="desk_chair", confidence=0.88,
                   review_status="confirmed"),
    ])


with db.SessionLocal() as s:
    for name in ("204", "205"):  # one per Playwright project (desktop, phone): reviews lock after the report
        seed_room(s, name)
    s.commit()
print("seeded")
