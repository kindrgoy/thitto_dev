"""Per-person login. Accounts live in a hidden sheet tab; sessions live in memory
(a restart logs everyone out). Role and active status are re-checked on every request."""
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.config import get_settings
from app.deps import get_client
from app.sheets import SheetsClient
from app.users import authenticate, load_users

COOKIE = "hmpm_session"
SESSION_SECONDS = 8 * 3600
MAX_FAILURES = 5
LOCK_SECONDS = 300
PUBLIC_PATHS = {"/api/login", "/api/logout", "/api/health"}

sessions: dict[str, tuple[str, float]] = {}  # token -> (username, expires)
failures: dict[str, list[float]] = {}
router = APIRouter(prefix="/api")


class Login(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=200)


def require_session(request: Request, client: SheetsClient = Depends(get_client)):
    """App-wide guard. On success the person is available as request.state.user."""
    if request.url.path in PUBLIC_PATHS:
        return
    token = request.cookies.get(COOKIE, "")
    username, expires = sessions.get(token, ("", 0))
    if expires < time.time():
        raise HTTPException(401, "Please log in.")
    user = load_users(client).get(username)
    if not user or not user["active"]:
        sessions.pop(token, None)
        raise HTTPException(401, "Please log in.")
    request.state.user = {"username": username, "role": user["role"]}


def require_role(*roles: str):
    def check(request: Request):
        if request.state.user["role"] not in roles:
            raise HTTPException(403, "Your role is not allowed to do this.")
    return check


@router.post("/login", status_code=204)
def login(body: Login, request: Request, response: Response,
          client: SheetsClient = Depends(get_client)):
    now = time.time()
    ip = request.client.host if request.client else "unknown"
    recent = [t for t in failures.get(ip, []) if now - t < LOCK_SECONDS]
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(429, "Too many attempts. Wait 5 minutes.")
    user = authenticate(client, body.username, body.password)
    if not user:
        failures[ip] = recent + [now]
        raise HTTPException(401, "Wrong username or password.")
    failures.pop(ip, None)
    for token in [t for t, (_, expires) in sessions.items() if expires < now]:
        del sessions[token]
    token = secrets.token_urlsafe(32)
    sessions[token] = (user["username"], now + SESSION_SECONDS)
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict",
                        secure=get_settings().cookie_secure)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    sessions.pop(request.cookies.get(COOKIE, ""), None)
    response.delete_cookie(COOKIE)


@router.get("/me")
def me(request: Request):
    return request.state.user
