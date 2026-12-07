"""Confidence and severity rules for findings (spec §8.5)."""
from . import config
from .types import Detection, FindingType, Severity


def severity(type: FindingType, label: str) -> Severity | None:
    if type in (FindingType.MOVED, FindingType.NEW_ITEM):
        return Severity.LOW
    if type == FindingType.MISSING:
        return Severity.HIGH if config.VALUE_TIER.get(label) == "high" else Severity.MEDIUM
    return None  # unchanged / not_verifiable; damage is scored in Phase 3


def confidence(type: FindingType, before: Detection | None, after: Detection | None, cover: float) -> float:
    if type == FindingType.MISSING:
        return before.score * cover
    if type == FindingType.NEW_ITEM:
        return after.score
    if type in (FindingType.MOVED, FindingType.UNCHANGED):
        return min(before.score, after.score)
    return before.score  # not_verifiable


def damage_severity(damage_type: str, area_frac: float) -> Severity:
    if damage_type == "wall_mark":
        return Severity.LOW
    if damage_type == "crack_broken":
        return Severity.HIGH
    if damage_type in ("tear", "hole_dent", "burn"):
        return Severity.HIGH if area_frac >= config.DAMAGE_LARGE_FRAC else Severity.MEDIUM
    return Severity.MEDIUM  # stain, unknown
