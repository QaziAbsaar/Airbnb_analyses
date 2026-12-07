"""FastAPI application factory. Run: uvicorn --factory app.main:create_app"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from . import auth, db, jobs
from .routers import comparisons, inspections, media, rooms
from .settings import Settings, get_settings, set_current


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    set_current(settings)
    db.init_db(settings.database_url)
    jobs.fail_stale_jobs()
    app = FastAPI(title="RoomCheck API")
    app.state.settings = settings
    app.state.login_failures = {}
    app.middleware("http")(auth.require_staff_middleware)
    # Added last = outermost, so the session is decoded before the auth check runs.
    app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, same_site="lax", max_age=12 * 3600)
    if settings.frontend_origin:  # outermost: CORS preflights must not hit the auth check
        app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_credentials=True,
                           allow_methods=["*"], allow_headers=["*"])
    for r in (auth.router, rooms.router, inspections.router, comparisons.router, media.router):
        app.include_router(r)

    @app.get("/health")
    def health():
        return {"ok": True}

    return app

