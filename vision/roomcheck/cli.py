"""Command-line entry points: `roomcheck keyframes --video V --refs DIR --out DIR`."""
import argparse
import sys
from pathlib import Path

import json

import cv2

from . import config
from .align import align
from .frames import sample_frames
from .keyframes import missing_views, select_keyframes
from .objects import compare_objects
from .report_json import findings_to_json
from .types import Alignment

_IMG_EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"}


def _load_images(folder: str) -> tuple[dict, list[str]]:
    """Load <view_id>.<ext> images; return (images, unreadable view ids) and warn about unreadable ones."""
    images, unreadable = {}, []
    for p in sorted(Path(folder).glob("*")):
        if p.suffix.lower() not in _IMG_EXT:
            continue
        img = cv2.imread(str(p))
        if img is None:
            print(f"warning: cannot read image {p.name} (convert HEIC to JPG); view '{p.stem}' counted as missing",
                  file=sys.stderr)
            unreadable.append(p.stem)
        else:
            images[p.stem] = img
    return images, unreadable


def _keyframes(args: argparse.Namespace) -> int:
    refs, unreadable = _load_images(args.refs)
    if not refs and not unreadable:
        print(f"error: no reference images in {args.refs}", file=sys.stderr)
        return 1
    try:
        frames = sample_frames(args.video)
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    sel = select_keyframes(frames, refs)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for view_id, kf in sel.items():
        if kf is not None:
            cv2.imwrite(str(out / f"{view_id}.jpg"), kf.frame.image)
            print(f"{view_id}: frame {kf.frame.index} t={kf.frame.t:.2f}s inliers={kf.inliers} sharpness={kf.sharpness:.0f}")
    missing = sorted(set(missing_views(sel)) | set(unreadable))
    print("missing: " + (",".join(missing) if missing else "none"))
    return 2 if missing else 0


def _load_detector(args: argparse.Namespace):
    from .detect import YoloDetector

    return YoloDetector(args.weights, config.OBJECT_CLASSES if args.open_vocab else None)


def _compare(args: argparse.Namespace) -> int:
    before, _ = _load_images(args.before)
    after, _ = _load_images(args.after)
    detector = _load_detector(args)
    embedder = None
    if args.embed:
        from .embed import DinoEmbedder, attach_embeddings

        embedder = DinoEmbedder()
    findings = []
    for view_id, b_img in before.items():
        if view_id not in after:
            # Never drop a view silently: every BEFORE object in it is reported as not verifiable.
            print(f"warning: view '{view_id}' has no AFTER keyframe; its objects are not verifiable", file=sys.stderr)
            findings += compare_objects(view_id, detector(b_img), [], Alignment(None, 0, None, None, ok=False))
            continue
        a_img = after[view_id]
        b_dets, a_dets = detector(b_img), detector(a_img)
        if embedder:
            b_dets, a_dets = attach_embeddings(b_img, b_dets, embedder), attach_embeddings(a_img, a_dets, embedder)
        findings += compare_objects(view_id, b_dets, a_dets, align(b_img, a_img))
    for f in findings:
        if f.type.value != "unchanged":
            sev = f.severity.value if f.severity else "-"
            print(f"{f.view_id}: {f.type.value} {f.label} (confidence {f.confidence:.2f}, severity {sev})")
    if args.json:
        Path(args.json).write_text(json.dumps(findings_to_json(findings), indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="roomcheck")
    sub = parser.add_subparsers(dest="cmd", required=True)
    kf = sub.add_parser("keyframes", help="pick one keyframe per reference view from a video")
    kf.add_argument("--video", required=True)
    kf.add_argument("--refs", required=True, help="folder of <view_id>.jpg/png reference images")
    kf.add_argument("--out", required=True)
    cmp = sub.add_parser("compare", help="compare BEFORE/AFTER keyframes and report object findings")
    cmp.add_argument("--before", required=True, help="folder of BEFORE keyframes <view_id>.jpg")
    cmp.add_argument("--after", required=True, help="folder of AFTER keyframes <view_id>.jpg")
    cmp.add_argument("--weights", required=True, help="YOLO weights (fine-tuned .pt, or a YOLO-World model)")
    cmp.add_argument("--open-vocab", action="store_true", help="YOLO-World: prompt with the configured room classes")
    cmp.add_argument("--embed", action="store_true", help="use DINOv2 appearance embeddings for pairing")
    cmp.add_argument("--json", help="write all findings to this JSON file")
    args = parser.parse_args(argv)
    return _keyframes(args) if args.cmd == "keyframes" else _compare(args)


if __name__ == "__main__":
    sys.exit(main())
