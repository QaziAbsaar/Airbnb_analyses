"""Single staff login with a signed session cookie. Deny-by-default: every path not in PUBLIC needs a session."""
import secrets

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


@router.post("/login")
def login(body: Login, request: Request):
    if not secrets.compare_digest(body.password.encode(), request.app.state.settings.staff_password.encode()):
        raise HTTPException(401, "wrong password")
    request.session["staff"] = True
    return {"staff": True}


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"staff": False}


@router.get("/me")
def me():
    return {"staff": True}  # middleware already rejected anonymous requests
