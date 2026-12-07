"""Single staff login with a signed session cookie. Deny-by-default: every path not in PUBLIC needs a session."""
import secrets
import time

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

PUBLIC = {"/auth/login", "/health", "/docs", "/openapi.json"}

router = APIRouter(prefix="/auth", tags=["auth"])


class Login(BaseModel):
    password: str


async def require_staff_middleware(request: Request, call_next):
    if request.url.path not in PUBLIC and not request.session.get("staff"):
        return JSONResponse({"detail": "login required"}, status_code=401)
    return await call_next(request)


MAX_FAILURES, WINDOW_S = 5, 15 * 60


@router.post("/login")
def login(body: Login, request: Request):
    # ponytail: in-memory per-process counter; move to Redis INCR+TTL if the API runs several processes.
    failures: dict = request.app.state.login_failures
    ip = request.client.host if request.client else "?"
    now = time.monotonic()
    recent = [t for t in failures.get(ip, []) if now - t < WINDOW_S]
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(429, "too many failed logins; try again in 15 minutes")
    if not secrets.compare_digest(body.password.encode(), request.app.state.settings.staff_password.encode()):
        failures[ip] = recent + [now]
        raise HTTPException(401, "wrong password")
    failures.pop(ip, None)
    request.session["staff"] = True
    return {"staff": True}


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"staff": False}


@router.get("/me")
def me():
    return {"staff": True}  # middleware already rejected anonymous requests
