"""Surface change detection between aligned BEFORE / AFTER images (spec §8.4)."""
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np

from . import config
from .geometry import iou, project_box
from .types import BBox


class ChangeModel(Protocol):
    def __call__(self, before: np.ndarray, after: np.ndarray) -> np.ndarray:
        """Patch-grid change in [0, 1]."""


class PixelChange:
    """No-ML baseline: block-averaged Lab colour distance. Relies on align() having normalised lighting."""

    def __call__(self, before: np.ndarray, after: np.ndarray) -> np.ndarray:
        lb = cv2.cvtColor(before, cv2.COLOR_BGR2LAB).astype(np.float32)
        la = cv2.cvtColor(after, cv2.COLOR_BGR2LAB).astype(np.float32)
        d = np.linalg.norm(lb - la, axis=2)
        p = config.PIXEL_PATCH
        gh, gw = d.shape[0] // p, d.shape[1] // p
        grid = d[: gh * p, : gw * p].reshape(gh, p, gw, p).mean(axis=(1, 3))
        return np.clip(grid / config.PIXEL_SCALE, 0, 1)


class DinoChange:
    """DINOv2 patch-token cosine distance: robust to lighting and small parallax. torch imported lazily."""

    _MEAN = np.array([0.485, 0.456, 0.406], np.float32)
    _STD = np.array([0.229, 0.224, 0.225], np.float32)

    def __init__(self, model: str = "dinov2_vits14", side: int = 644):
        import torch

        self.torch = torch
        self.side = side - side % 14
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = torch.hub.load("facebookresearch/dinov2", model).eval().to(self.device)

    def _tokens(self, img: np.ndarray):
        h, w = img.shape[:2]
        s = self.side / max(h, w)
        th, tw = max(14, int(h * s) // 14 * 14), max(14, int(w * s) // 14 * 14)
        x = cv2.cvtColor(cv2.resize(img, (tw, th)), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
        x = self.torch.from_numpy((x - self._MEAN) / self._STD).permute(2, 0, 1)[None].to(self.device)
        with self.torch.no_grad():
            t = self.model.forward_features(x)["x_norm_patchtokens"][0]
        return self.torch.nn.functional.normalize(t, dim=1), th // 14, tw // 14

    def __call__(self, before: np.ndarray, after: np.ndarray) -> np.ndarray:
        tb, gh, gw = self._tokens(before)
        ta, _, _ = self._tokens(after)
        cos = (tb * ta).sum(dim=1).cpu().numpy().reshape(gh, gw)
        return np.clip(1 - cos, 0, 1)


@dataclass
class Region:
    box: BBox
    score: float  # mean change inside the region
    area_frac: float  # region pixels / image pixels


def change_map(before: np.ndarray, after_warped: np.ndarray, coverage: np.ndarray, model: ChangeModel) -> np.ndarray:
    h, w = before.shape[:2]
    # Outside the shared view the warped image is black; fill it with BEFORE so patch averaging
    # (16 px blocks, 14 px DINO tokens) cannot bleed that border into real pixels.
    after_filled = np.where(coverage[..., None], after_warped, before)
    cmap = cv2.resize(model(before, after_filled).astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    k = 2 * config.COVERAGE_ERODE_PX + 1
    valid = cv2.erode(coverage.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
    cmap[~valid] = 0
    return cmap


def change_regions(cmap: np.ndarray) -> list[Region]:
    mask = (cmap > config.CHANGE_THR).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    total = cmap.shape[0] * cmap.shape[1]
    regions = []
    for i in range(1, n):
        x, y, bw, bh, area = stats[i]
        if area / total < config.MIN_REGION_FRAC:
            continue
        score = float(cmap[labels == i].mean())
        regions.append(Region(BBox(float(x), float(y), float(x + bw), float(y + bh)), score, area / total))
    return regions


_EXPLAINING = {"missing", "moved", "new_item", "not_verifiable"}


def _contained(inner: BBox, outer: BBox) -> float:
    iw = max(0.0, min(inner.x2, outer.x2) - max(inner.x1, outer.x1))
    ih = max(0.0, min(inner.y2, outer.y2) - max(inner.y1, outer.y1))
    area = max(1e-9, (inner.x2 - inner.x1) * (inner.y2 - inner.y1))
    return iw * ih / area


def drop_explained(regions: list[Region], findings, H: np.ndarray) -> list[Region]:
    """Remove change regions that an object finding already accounts for (no double reporting)."""
    boxes = []
    for f in findings:
        if f.type.value not in _EXPLAINING:
            continue
        if f.box_before is not None:
            boxes.append(f.box_before)
        if f.box_after is not None:
            boxes.append(project_box(f.box_after, H))
    return [r for r in regions
            if not any(iou(r.box, b) >= config.EXPLAINED_IOU or _contained(r.box, b) >= 0.5 for b in boxes)]
