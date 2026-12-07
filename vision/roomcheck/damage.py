"""Turn change regions into damage findings (spec §8.4, §8.5). timm/torch are imported lazily."""
from typing import Protocol

import cv2
import numpy as np

from . import config
from .embed import crop_box
from .geometry import project_box
from .scoring import damage_severity
from .surface import Region
from .types import Finding, FindingType


class DamageClassifier(Protocol):
    def __call__(self, crop: np.ndarray) -> tuple[str, float]: ...


class TimmDamageClassifier:
    """EfficientNet-B0 fine-tuned by scripts/train_damage.py (classes = damage types + 'benign')."""

    _MEAN = np.array([0.485, 0.456, 0.406], np.float32)
    _STD = np.array([0.229, 0.224, 0.225], np.float32)

    def __init__(self, weights: str, classes: list[str]):
        import timm
        import torch

        self.torch, self.classes = torch, classes
        self.model = timm.create_model("efficientnet_b0", num_classes=len(classes))
        self.model.load_state_dict(torch.load(weights, map_location="cpu"))
        self.model.eval()

    def __call__(self, crop: np.ndarray) -> tuple[str, float]:
        x = cv2.cvtColor(cv2.resize(crop, (224, 224)), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
        x = self.torch.from_numpy((x - self._MEAN) / self._STD).permute(2, 0, 1)[None]
        with self.torch.no_grad():
            p = self.torch.softmax(self.model(x), dim=1)[0]
        i = int(p.argmax())
        return self.classes[i], float(p[i])


def damage_findings(view_id: str, after_warped: np.ndarray, regions: list[Region], H: np.ndarray,
                    classifier: DamageClassifier | None) -> list[Finding]:
    if sum(r.area_frac for r in regions) > config.MAX_CHANGED_FRAC:
        # Too much of the view changed: alignment or capture is suspect, so do not guess at damage.
        return [Finding(view_id, FindingType.NOT_VERIFIABLE, "surface", 1.0)]
    H_inv = np.linalg.inv(H)
    findings = []
    for r in regions:
        if classifier is None:
            dtype, conf = "unknown", r.score
        else:
            dtype, prob = classifier(crop_box(after_warped, r.box))
            if dtype == "benign":
                continue
            conf = prob * min(1.0, r.score / config.CHANGE_THR)
        findings.append(Finding(
            view_id=view_id, type=FindingType.DAMAGE, label=dtype, confidence=round(min(1.0, conf), 4),
            severity=damage_severity(dtype, r.area_frac), box_before=r.box,
            box_after=project_box(r.box, H_inv), damage_type=dtype,
        ))
    return findings
