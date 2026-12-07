"""Serialise findings to plain JSON-ready dicts."""
from dataclasses import asdict
from enum import Enum

from .types import Finding


def findings_to_json(findings: list[Finding]) -> list[dict]:
    out = []
    for f in findings:
        d = asdict(f)  # BBox -> dict via asdict recursion
        out.append({k: (v.value if isinstance(v, Enum) else v) for k, v in d.items()})
    return out
