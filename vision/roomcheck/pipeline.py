"""End-to-end inspection: keyframes -> alignment -> objects -> surface damage (spec §7)."""
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .align import align
from .damage import DamageClassifier, damage_findings
from .detect import Detector
from .frames import sample_frames
from .keyframes import missing_views, select_keyframes
from .objects import compare_objects
from .surface import ChangeModel, change_map, change_regions, drop_explained, surface_suspect
from .types import Alignment, Finding, FindingType

_FAILED = Alignment(None, 0, None, None, ok=False)


@dataclass
class InspectionResult:
    findings: list[Finding]
    alignments: dict[str, Alignment]
    missing_views: list[str]
    before: dict[str, np.ndarray] = field(default_factory=dict)  # keyframe images used
    after: dict[str, np.ndarray] = field(default_factory=dict)


def inspect_views(before: dict[str, np.ndarray], after: dict[str, np.ndarray], detector: Detector,
                  change_model: ChangeModel | None, damage_clf: DamageClassifier | None = None,
                  embedder=None) -> InspectionResult:
    findings: list[Finding] = []
    alignments: dict[str, Alignment] = {}
    missing: list[str] = []
    for view_id, b_img in before.items():
        if view_id not in after:
            missing.append(view_id)
            findings += compare_objects(view_id, detector(b_img), [], _FAILED)
            continue
        a_img = after[view_id]
        al = alignments[view_id] = align(b_img, a_img)
        b_dets, a_dets = detector(b_img), detector(a_img)
        if embedder is not None:
            from .embed import attach_embeddings

            b_dets, a_dets = attach_embeddings(b_img, b_dets, embedder), attach_embeddings(a_img, a_dets, embedder)
        obj = compare_objects(view_id, b_dets, a_dets, al)
        findings += obj
        if change_model is None:
            continue
        if not al.ok:  # surface could not be compared: say so instead of returning a clean view
            findings.append(Finding(view_id, FindingType.NOT_VERIFIABLE, "surface", 1.0))
            continue
        regions = change_regions(change_map(b_img, al.warped, al.coverage, change_model))
        if surface_suspect(regions, al.coverage):  # checked BEFORE object boxes remove any area
            findings.append(Finding(view_id, FindingType.NOT_VERIFIABLE, "surface", 1.0))
            continue
        regions = drop_explained(regions, obj, al.H)
        findings += damage_findings(view_id, al.warped, regions, al.H, damage_clf)
    return InspectionResult(findings, alignments, missing, dict(before), dict(after))


def run_inspection(before_video: str | Path, after_video: str | Path, refs: dict[str, np.ndarray],
                   detector: Detector, change_model: ChangeModel | None,
                   damage_clf: DamageClassifier | None = None, embedder=None) -> InspectionResult:
    sel_b = select_keyframes(sample_frames(before_video), refs)
    sel_a = select_keyframes(sample_frames(after_video), refs)
    before = {v: k.frame.image for v, k in sel_b.items() if k is not None}
    after = {v: k.frame.image for v, k in sel_a.items() if k is not None}
    res = inspect_views(before, after, detector, change_model, damage_clf, embedder)
    res.missing_views = sorted(set(missing_views(sel_b)) | set(missing_views(sel_a)) | set(res.missing_views))
    return res
