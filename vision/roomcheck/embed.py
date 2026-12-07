"""Appearance embeddings for detected objects (DINOv2). torch is imported lazily."""
from dataclasses import replace
from typing import Protocol

import cv2
import numpy as np

from .types import BBox, Detection


class Embedder(Protocol):
    def __call__(self, img: np.ndarray, boxes: list[BBox]) -> np.ndarray: ...


def attach_embeddings(img: np.ndarray, dets: list[Detection], embedder: Embedder) -> list[Detection]:
    if not dets:
        return []
    embs = embedder(img, [d.box for d in dets])
    return [replace(d, embedding=e) for d, e in zip(dets, embs)]


def crop_box(img: np.ndarray, b: BBox) -> np.ndarray:
    """Crop clipped to the image; always at least 1x1 even for degenerate or out-of-frame boxes."""
    h, w = img.shape[:2]
    x1, y1 = min(max(0, int(b.x1)), w - 1), min(max(0, int(b.y1)), h - 1)
    x2, y2 = min(w, max(x1 + 1, int(b.x2))), min(h, max(y1 + 1, int(b.y2)))
    return img[y1:y2, x1:x2]


class DinoEmbedder:
    """L2-normalised DINOv2 CLS embedding of each box crop."""

    _MEAN = np.array([0.485, 0.456, 0.406], np.float32)
    _STD = np.array([0.229, 0.224, 0.225], np.float32)

    def __init__(self, model: str = "dinov2_vits14"):
        import torch

        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = torch.hub.load("facebookresearch/dinov2", model).eval().to(self.device)

    def __call__(self, img: np.ndarray, boxes: list[BBox]) -> np.ndarray:
        crops = []
        for b in boxes:
            crop = cv2.cvtColor(cv2.resize(crop_box(img, b), (224, 224)), cv2.COLOR_BGR2RGB)
            crops.append((crop.astype(np.float32) / 255 - self._MEAN) / self._STD)
        x = self.torch.from_numpy(np.stack(crops)).permute(0, 3, 1, 2).to(self.device)
        with self.torch.no_grad():
            e = self.model(x).cpu().numpy()
        return e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-9)
