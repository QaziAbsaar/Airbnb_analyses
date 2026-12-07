"""Compare detected objects between aligned BEFORE and AFTER keyframes (spec §8.3)."""
import math

import numpy as np
from scipy.optimize import linear_sum_assignment

from . import config
from .geometry import center, coverage_frac, iou, project_box
from .scoring import confidence, severity
from .types import Alignment, Detection, Finding, FindingType

_BIG = 1e6


def _finding(view_id, type, before, after, cover=1.0, box_after=None) -> Finding:
    label = (before or after).label
    return Finding(
        view_id=view_id, type=type, label=label,
        confidence=round(confidence(type, before, after, cover), 4),
        severity=severity(type, label),
        box_before=before.box if before else None,
        box_after=box_after,
    )


def _cost(b: Detection, a_proj_center, a: Detection, scale: float) -> float:
    if b.label != a.label:
        return _BIG
    bc = center(b.box)
    pos = min(1.0, math.dist(bc, a_proj_center) / scale)
    if b.embedding is None or a.embedding is None:
        return pos
    cos = float(np.dot(b.embedding, a.embedding) / (np.linalg.norm(b.embedding) * np.linalg.norm(a.embedding) + 1e-9))
    return config.W_POS * pos + config.W_EMB * (1 - cos)


def compare_objects(view_id: str, before: list[Detection], after: list[Detection], align: Alignment) -> list[Finding]:
    # Both sides keep weak detections for PAIRING (flicker either way must not create findings);
    # only strong detections may become missing / new_item / not_verifiable on their own.
    before = [d for d in before if d.score >= config.DET_SCORE_KEEP]
    after = [d for d in after if d.score >= config.DET_SCORE_KEEP]
    if not align.ok:
        return [_finding(view_id, FindingType.NOT_VERIFIABLE, b, None) for b in before if b.score >= config.DET_SCORE_MIN]

    h, w = align.coverage.shape[:2]
    diag = math.hypot(w, h)
    proj = [project_box(a.box, align.H) for a in after]
    H_inv = np.linalg.inv(align.H)
    proj_c = [center(p) for p in proj]

    pairs: list[tuple[int, int]] = []
    if before and after:
        cost = np.array([[_cost(b, proj_c[j], a, config.MAX_MOVE_FRAC * diag) for j, a in enumerate(after)]
                         for b in before])
        rows, cols = linear_sum_assignment(cost)
        pairs = [(i, j) for i, j in zip(rows, cols) if cost[i, j] < config.MATCH_COST_MAX]

    findings: list[Finding] = []
    for i, j in pairs:
        moved = math.dist(center(before[i].box), proj_c[j]) > config.MOVE_FRAC * diag
        t = FindingType.MOVED if moved else FindingType.UNCHANGED
        findings.append(_finding(view_id, t, before[i], after[j], box_after=after[j].box))

    paired_b = {i for i, _ in pairs}
    paired_a = {j for _, j in pairs}
    for i, b in enumerate(before):
        if i in paired_b or b.score < config.DET_SCORE_MIN:
            continue
        # Something still sits on the same spot under another label: likely a detector relabel, not a removal.
        relabel = next((j for j in range(len(after))
                        if j not in paired_a and iou(b.box, proj[j]) >= config.RELABEL_IOU), None)
        if relabel is not None:
            paired_a.add(relabel)
            findings.append(_finding(view_id, FindingType.NOT_VERIFIABLE, b, None))
            continue
        cover = coverage_frac(b.box, align.coverage)
        t = FindingType.MISSING if cover >= config.COVER_MIN else FindingType.NOT_VERIFIABLE
        # box_after = where the item should appear in the AFTER frame (evidence crop of the empty spot)
        findings.append(_finding(view_id, t, b, None, cover=cover, box_after=project_box(b.box, H_inv)))
    for j, a in enumerate(after):
        # Only "new" if BEFORE actually showed that spot; otherwise it cannot be verified, so skip it.
        if j not in paired_a and a.score >= config.DET_SCORE_MIN and coverage_frac(proj[j], align.coverage) >= config.COVER_MIN:
            f = _finding(view_id, FindingType.NEW_ITEM, None, a, box_after=a.box)
            f.box_before = proj[j]  # where the item now sits, in BEFORE coords (spot was empty then)
            findings.append(f)
    return findings
