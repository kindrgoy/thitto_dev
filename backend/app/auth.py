"""Per-person login. Accounts live in a hidden sheet tab. The session is a signed,
stateless cookie (username + expiry, HMAC-SHA256 with SESSION_SECRET), so it works across
serverless instances. Role and active status are re-checked on every request.
Logging out clears the cookie but cannot revoke a copy of it before it expires (8 h);
disabling the account in _USERS does revoke it immediately."""
import base64
import hashlib
import hmac
import json
import logging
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

log = logging.getLogger(__name__)
_PROCESS_SECRET = secrets.token_bytes(32)  # fallback: valid only inside this process
failures: dict[str, list[float]] = {}
router = APIRouter(prefix="/api")


def _secret() -> bytes:
    configured = getattr(get_settings(), "session_secret", None)
    if configured:
        return configured.encode()
    log.warning("SESSION_SECRET is not set: logins only work within one server process.")
    return _PROCESS_SECRET


def _sign(payload: str) -> str:
    return base64.urlsafe_b64encode(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def make_token(username: str, expires: float) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"u": username, "e": int(expires)}).encode()).decode().rstrip("=")
    return f"{payload}.{_sign(payload)}"


def read_token(token: str) -> tuple[str, float]:
    """(username, expires), or ("", 0) when the token is malformed or its signature is wrong."""
    payload, _, signature = token.partition(".")
    if not payload or not hmac.compare_digest(signature, _sign(payload)):
        return "", 0
    try:
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return str(data["u"]), float(data["e"])
    except (ValueError, KeyError, TypeError):
        return "", 0


class Login(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=200)


def require_session(request: Request, client: SheetsClient = Depends(get_client)):
    """App-wide guard. On success the person is available as request.state.user."""
    if request.url.path in PUBLIC_PATHS:
        return
    token = request.cookies.get(COOKIE, "")
    username, expires = read_token(token)
    if expires < time.time():
        raise HTTPException(401, "Please log in.")
    user = load_users(client).get(username)
    if not user or not user["active"]:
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
    token = make_token(user["username"], now + SESSION_SECONDS)
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict",
                        secure=get_settings().cookie_secure)


@router.post("/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(COOKIE)


@router.get("/me")
def me(request: Request):
    return request.state.user
