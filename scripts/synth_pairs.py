"""Generate labelled synthetic before/after pairs from labelled room photos.

Each pair applies one random edit to a photo: remove an object (missing), move it (moved), add a stain (damage),
or nothing (unchanged control). Labels use the Phase 7 format.

Usage: python scripts/synth_pairs.py --images data/images/train --labels data/labels/train --out data/synth --n 500
"""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

import cv2
import numpy as np

from roomcheck import config
from roomcheck.labels import from_yolo_line
from roomcheck.synth import add_stain, move_object, remove_object


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    photos = sorted(p for p in Path(args.images).iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if not photos:
        raise SystemExit(f"no images in {args.images}")

    for k in range(args.n):
        p = photos[int(rng.integers(len(photos)))]
        img = cv2.imread(str(p))
        if img is None:
            continue
        h, w = img.shape[:2]
        lab = Path(args.labels) / f"{p.stem}.txt"
        objs = [from_yolo_line(l, w, h) for l in lab.read_text().splitlines() if l.strip()] if lab.exists() else []
        op = rng.choice(["missing", "moved", "damage", "none"] if objs else ["damage", "none"])
        after, findings = img.copy(), []
        if op in ("missing", "moved"):
            cls, box = objs[int(rng.integers(len(objs)))]
            label = config.OBJECT_CLASSES[cls]
            if op == "missing":
                after = remove_object(img, box)
                findings.append({"type": "missing", "label": label, "box_before": asdict(box), "box_after": None})
            else:
                dx, dy = (int(v) for v in rng.integers(-0.2 * w, 0.2 * w, 2))
                after, new_box = move_object(img, box, dx, dy)
                findings.append({"type": "moved", "label": label, "box_before": asdict(box), "box_after": asdict(new_box)})
        elif op == "damage":
            c = (int(rng.integers(0.1 * w, 0.9 * w)), int(rng.integers(0.1 * h, 0.9 * h)))
            after, box = add_stain(img, c, int(rng.integers(15, 60)), rng)
            findings.append({"type": "damage", "label": "stain", "damage_type": "stain",
                             "box_before": asdict(box), "box_after": asdict(box)})
        stem = f"pair_{k:04d}"
        cv2.imwrite(str(out / f"{stem}_before.jpg"), img)
        cv2.imwrite(str(out / f"{stem}_after.jpg"), after)
        (out / f"{stem}.json").write_text(json.dumps({"source": p.name, "findings": findings}, indent=2))
    print(f"wrote {args.n} pairs to {out}")


if __name__ == "__main__":
    main()
