"""FastAPI application factory. Run: uvicorn app.main:app"""
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from . import auth, db
from .routers import comparisons, inspections, media, rooms
from .settings import Settings, get_settings, set_current


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    set_current(settings)
    db.init_db(settings.database_url)
    app = FastAPI(title="RoomCheck API")
    app.state.settings = settings
    app.middleware("http")(auth.require_staff_middleware)
    # Added last = outermost, so the session is decoded before the auth check runs.
    app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, same_site="lax", max_age=12 * 3600)
    for r in (auth.router, rooms.router, inspections.router, comparisons.router, media.router):
        app.include_router(r)

    @app.get("/health")
    def health():
        return {"ok": True}

    return app


def __getattr__(name):  # lazy module-level `app` for uvicorn, so importing tests do not need env vars
    if name == "app":
        return create_app()
    raise AttributeError(name)
