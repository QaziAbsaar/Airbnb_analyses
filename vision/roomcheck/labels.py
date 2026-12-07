"""Helpers for building a YOLO-format training dataset."""
from pathlib import Path

from .types import BBox


def to_yolo_line(cls_idx: int, box: BBox, w: int, h: int) -> str:
    cx, cy = (box.x1 + box.x2) / 2 / w, (box.y1 + box.y2) / 2 / h
    bw, bh = (box.x2 - box.x1) / w, (box.y2 - box.y1) / h
    return f"{cls_idx} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}"


def write_data_yaml(root: Path, classes: list[str]) -> Path:
    root = Path(root)
    lines = [f"path: {root.resolve()}", "train: images/train", "val: images/val", "names:"]
    lines += [f"  {i}: {c}" for i, c in enumerate(classes)]
    p = root / "data.yaml"
    p.write_text("\n".join(lines) + "\n")
    return p


def from_yolo_line(line: str, w: int, h: int) -> tuple[int, BBox]:
    c, cx, cy, bw, bh = line.split()
    cx, cy, bw, bh = float(cx) * w, float(cy) * h, float(bw) * w, float(bh) * h
    return int(c), BBox(round(cx - bw / 2, 3), round(cy - bh / 2, 3), round(cx + bw / 2, 3), round(cy + bh / 2, 3))
