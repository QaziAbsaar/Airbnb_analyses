"""Configuration from environment variables."""
import os
from dataclasses import dataclass


@dataclass
class Settings:
    database_url: str = "sqlite:///./roomcheck.db"
    media_root: str = "./media"
    staff_password: str = ""
    secret_key: str = ""
    redis_url: str | None = None
    weights: str = "yolov8s-worldv2.pt"
    open_vocab: bool = True
    change: str = "dino"
    damage_weights: str | None = None
    embed: bool = False
    frontend_origin: str | None = None  # set when the web app runs on another origin (CORS)


def get_settings() -> Settings:
    env = os.environ
    s = Settings(
        database_url=env.get("DATABASE_URL", Settings.database_url),
        media_root=env.get("MEDIA_ROOT", Settings.media_root),
        staff_password=env.get("STAFF_PASSWORD", ""),
        secret_key=env.get("SECRET_KEY", ""),
        redis_url=env.get("REDIS_URL") or None,
        weights=env.get("RC_WEIGHTS", Settings.weights),
        open_vocab=env.get("RC_OPEN_VOCAB", "1") == "1",
        change=env.get("RC_CHANGE", "dino"),
        damage_weights=env.get("RC_DAMAGE_WEIGHTS") or None,
        embed=env.get("RC_EMBED", "0") == "1",
        frontend_origin=env.get("FRONTEND_ORIGIN") or None,
    )
    if not s.staff_password or len(s.secret_key) < 16:
        raise RuntimeError("Set STAFF_PASSWORD and SECRET_KEY (>= 16 chars) in the environment")
    return s


_current: Settings | None = None


def set_current(s: Settings) -> None:
    global _current
    _current = s


def current() -> Settings:
    """Settings of the running app (also used by background jobs, which have no request)."""
    if _current is None:
        set_current(get_settings())
    return _current
