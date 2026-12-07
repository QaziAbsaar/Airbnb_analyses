"""Command-line entry points: `roomcheck keyframes --video V --refs DIR --out DIR`."""
import argparse
import sys
from pathlib import Path

import cv2

from .frames import sample_frames
from .keyframes import missing_views, select_keyframes

_IMG_EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"}


def _keyframes(args: argparse.Namespace) -> int:
    refs, unreadable = {}, []
    for p in sorted(Path(args.refs).glob("*")):
        if p.suffix.lower() not in _IMG_EXT:
            continue
        img = cv2.imread(str(p))
        if img is None:
            print(f"warning: cannot read reference {p.name} (convert HEIC to JPG); view '{p.stem}' counted as missing",
                  file=sys.stderr)
            unreadable.append(p.stem)
        else:
            refs[p.stem] = img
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="roomcheck")
    sub = parser.add_subparsers(dest="cmd", required=True)
    kf = sub.add_parser("keyframes", help="pick one keyframe per reference view from a video")
    kf.add_argument("--video", required=True)
    kf.add_argument("--refs", required=True, help="folder of <view_id>.jpg/png reference images")
    kf.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    return _keyframes(args)


if __name__ == "__main__":
    sys.exit(main())
