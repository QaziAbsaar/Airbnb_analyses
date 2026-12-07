"""Fine-tune YOLO11 on the room-object dataset.

Usage: python scripts/train_detector.py --data data/data.yaml --epochs 100
Requires: pip install -e 'vision[ml]'
"""
import argparse

from ultralytics import YOLO


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--model", default="yolo11s.pt")
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--imgsz", type=int, default=960)
    args = ap.parse_args()
    YOLO(args.model).train(data=args.data, epochs=args.epochs, imgsz=args.imgsz, patience=20)


if __name__ == "__main__":
    main()
