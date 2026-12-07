"""Shared data types used across every pipeline stage."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import numpy as np


@dataclass(frozen=True)
class BBox:
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass
class Frame:
    index: int
    t: float  # seconds
    image: np.ndarray  # BGR uint8


@dataclass
class Keyframe:
    view_id: str
    frame: Frame
    sharpness: float
    inliers: int


@dataclass
class MatchResult:
    inliers: int
    H: np.ndarray | None  # maps img_a -> img_b, full-resolution pixel coords


@dataclass
class Alignment:
    H: np.ndarray | None  # maps AFTER -> BEFORE
    inliers: int
    warped: np.ndarray | None  # AFTER warped into BEFORE coords
    coverage: np.ndarray | None  # bool mask in BEFORE coords: visible in both
    ok: bool


@dataclass
class Detection:
    label: str
    score: float
    box: BBox
    embedding: np.ndarray | None = None


class FindingType(StrEnum):
    UNCHANGED = "unchanged"
    MOVED = "moved"
    MISSING = "missing"
    NEW_ITEM = "new_item"
    DAMAGE = "damage"
    NOT_VERIFIABLE = "not_verifiable"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class Finding:
    view_id: str
    type: FindingType
    label: str
    confidence: float
    severity: Severity | None = None
    box_before: BBox | None = None
    box_after: BBox | None = None
    damage_type: str | None = None
