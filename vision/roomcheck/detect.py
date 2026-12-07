"""Object detector adapters. Heavy ML deps are imported lazily (pip install -e '.[ml]')."""
from typing import Protocol

import numpy as np

from . import config
from .types import BBox, Detection


class Detector(Protocol):
    def __call__(self, img: np.ndarray) -> list[Detection]: ...


class FakeDetector:
    """Returns fixed detections; for tests and demos."""

    def __init__(self, dets: list[Detection]):
        self.dets = dets

    def __call__(self, img: np.ndarray) -> list[Detection]:
        return list(self.dets)


class YoloDetector:
    """Ultralytics YOLO11 (fine-tuned) or YOLO-World (open vocabulary, when `classes` is given)."""

    def __init__(self, weights: str, classes: list[str] | None = None):
        from ultralytics import YOLO

        self.model = YOLO(weights)
        if classes:
            self.model.set_classes([c.replace("_", " ") for c in classes])  # natural-language prompts

    def __call__(self, img: np.ndarray) -> list[Detection]:
        r = self.model.predict(img, conf=config.DET_SCORE_KEEP, verbose=False)[0]
        names = r.names
        boxes = r.boxes.cpu().numpy()
        return [
            Detection(str(names[int(c)]).replace(" ", "_"), float(s), BBox(*map(float, xyxy)))
            for xyxy, s, c in zip(boxes.xyxy, boxes.conf, boxes.cls)
        ]
