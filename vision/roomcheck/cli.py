"""Command-line entry points: keyframes, compare, inspect (run `roomcheck -h`)."""
import argparse
import json
import sys
from pathlib import Path

import cv2

from . import config
from .frames import sample_frames
from .keyframes import missing_views, select_keyframes
from .pipeline import inspect_views, run_inspection
from .report_json import findings_to_json
from .surface import PixelChange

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


def _load_embedder(args: argparse.Namespace):
    if not args.embed:
        return None
    from .embed import DinoEmbedder

    return DinoEmbedder()


def _print_findings(findings) -> None:
    for f in findings:
        if f.type.value != "unchanged":
            sev = f.severity.value if f.severity else "-"
            print(f"{f.view_id}: {f.type.value} {f.label} (confidence {f.confidence:.2f}, severity {sev})")


def _compare(args: argparse.Namespace) -> int:
    before, _ = _load_images(args.before)
    after, _ = _load_images(args.after)
    for view_id in before:
        if view_id not in after:
            print(f"warning: view '{view_id}' has no AFTER keyframe; its objects are not verifiable", file=sys.stderr)
    try:
        detector, embedder = _load_detector(args), _load_embedder(args)
    except ImportError as e:
        print(f"error: {e}. Install the ML libraries: pip install -e 'vision[ml]'", file=sys.stderr)
        return 1
    res = inspect_views(before, after, detector, None, embedder=embedder)
    _print_findings(res.findings)
    if args.json:
        Path(args.json).write_text(json.dumps(findings_to_json(res.findings), indent=2))
    return 0


def _load_change_model(args: argparse.Namespace):
    if args.change == "pixel":
        return PixelChange()
    from .surface import DinoChange

    return DinoChange()


def _load_damage_clf(args: argparse.Namespace):
    if not args.damage_weights:
        return None
    from .damage import TimmDamageClassifier

    classes = json.loads((Path(args.damage_weights).parent / "classes.json").read_text())
    return TimmDamageClassifier(args.damage_weights, classes)


def _inspect(args: argparse.Namespace) -> int:
    refs, unreadable = _load_images(args.refs)
    if not refs:
        print(f"error: no readable reference images in {args.refs}", file=sys.stderr)
        return 1
    try:
        models = (_load_detector(args), _load_change_model(args), _load_damage_clf(args), _load_embedder(args))
    except ImportError as e:
        print(f"error: {e}. Install the ML libraries: pip install -e 'vision[ml]'", file=sys.stderr)
        return 1
    try:
        res = run_inspection(args.before_video, args.after_video, refs, *models)
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    out = Path(args.out)
    for stage, images in (("before", res.before), ("after", res.after)):
        (out / stage).mkdir(parents=True, exist_ok=True)
        for view_id, img in images.items():
            cv2.imwrite(str(out / stage / f"{view_id}.jpg"), img)
    missing = sorted(set(res.missing_views) | set(unreadable))
    (out / "findings.json").write_text(json.dumps(
        {"missing_views": missing, "findings": findings_to_json(res.findings)}, indent=2))
    _print_findings(res.findings)
    print("missing: " + (",".join(missing) if missing else "none"))
    return 2 if missing else 0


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
    ins = sub.add_parser("inspect", help="full inspection: two videos + reference photos -> findings.json")
    ins.add_argument("--before-video", required=True)
    ins.add_argument("--after-video", required=True)
    ins.add_argument("--refs", required=True, help="folder of <view_id>.jpg reference images")
    ins.add_argument("--weights", required=True, help="YOLO weights (fine-tuned .pt, or a YOLO-World model)")
    ins.add_argument("--open-vocab", action="store_true")
    ins.add_argument("--embed", action="store_true")
    ins.add_argument("--change", choices=["pixel", "dino"], default="dino", help="change model for damage: dino (default, robust) or pixel (no-ML baseline for ablations; NOT robust to lamps/shadows)")
    ins.add_argument("--damage-weights", help="damage classifier .pt (classes.json next to it); omit = 'unknown' type")
    ins.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    return {"keyframes": _keyframes, "compare": _compare, "inspect": _inspect}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
