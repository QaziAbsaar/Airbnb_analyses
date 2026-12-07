"""ML models used by background jobs, configured from settings and loaded once per process."""
from dataclasses import dataclass
from functools import lru_cache

from .settings import current


@dataclass
class Models:
    detector: object
    change_model: object | None
    damage_clf: object | None
    embedder: object | None


@lru_cache(maxsize=1)
def get_models() -> Models:
    import json
    from pathlib import Path

    from roomcheck import config
    from roomcheck.detect import YoloDetector
    from roomcheck.surface import DinoChange, PixelChange

    s = current()
    detector = YoloDetector(s.weights, config.OBJECT_CLASSES if s.open_vocab else None)
    change = DinoChange() if s.change == "dino" else PixelChange()
    damage = None
    if s.damage_weights:
        from roomcheck.damage import TimmDamageClassifier

        classes = json.loads((Path(s.damage_weights).parent / "classes.json").read_text())
        damage = TimmDamageClassifier(s.damage_weights, classes)
    embedder = None
    if s.embed:
        from roomcheck.embed import DinoEmbedder

        embedder = DinoEmbedder()
    return Models(detector, change, damage, embedder)
