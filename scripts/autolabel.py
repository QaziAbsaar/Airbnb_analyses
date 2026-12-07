"""Pre-label room photos with YOLO-World so a human only has to correct boxes.

Usage: python scripts/autolabel.py --images data/images/train --out data/labels/train [--weights yolov8s-worldv2.pt]
Requires: pip install -e 'vision[ml]'
"""
import argparse
from pathlib import Path

import cv2

from roomcheck import config
from roomcheck.detect import YoloDetector
from roomcheck.labels import to_yolo_line, write_data_yaml


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--weights", default="yolov8s-worldv2.pt")
    ap.add_argument("--min-score", type=float, default=config.DET_SCORE_MIN)
    args = ap.parse_args()

    det = YoloDetector(args.weights, config.OBJECT_CLASSES)
    idx = {c: i for i, c in enumerate(config.OBJECT_CLASSES)}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    images = sorted(p for p in Path(args.images).iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    for p in images:
        img = cv2.imread(str(p))
        if img is None:
            print(f"skip unreadable {p.name}")
            continue
        h, w = img.shape[:2]
        lines = [to_yolo_line(idx[d.label], d.box, w, h) for d in det(img) if d.label in idx and d.score >= args.min_score]
        (out / f"{p.stem}.txt").write_text("\n".join(lines) + ("\n" if lines else ""))
        print(f"{p.name}: {len(lines)} boxes")
    # data.yaml goes at the dataset root (two levels above images/<split>)
    print("wrote", write_data_yaml(Path(args.images).parent.parent, config.OBJECT_CLASSES))


if __name__ == "__main__":
    main()
