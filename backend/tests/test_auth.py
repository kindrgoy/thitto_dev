from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app import auth
from app.auth import require_role, require_session
from app.main import app, get_client
from app.users import HEADERS, hash_password
from tests.fakes import FakeClient

PASSWORD = "correct-password-1"


@pytest.fixture
def fake():
    return FakeClient([
        HEADERS,
        ["alice", hash_password(PASSWORD), "editor", True, "t"],
        ["viewer1", hash_password(PASSWORD), "viewer", True, "t"],
    ])


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setattr(auth, "get_settings", lambda: SimpleNamespace(cookie_secure=False, session_secret="s" * 32))


@pytest.fixture
def api(fake):
    app.dependency_overrides[get_client] = lambda: fake
    auth.failures.clear()
    yield TestClient(app)
    app.dependency_overrides.clear()


def login(api, username="alice", password=PASSWORD):
    return api.post("/api/login", json={"username": username, "password": password})


@pytest.mark.parametrize("path", ["/api/worksheets", "/api/dashboard", "/api/jobs", "/api/me"])
def test_data_needs_login(api, path):
    assert api.get(path).status_code == 401


def test_health_is_public(api):
    assert api.get("/api/health").json() == {"status": "ok"}


def test_login_me_logout(api):
    response = login(api)
    assert response.status_code == 204 and "HttpOnly" in response.headers["set-cookie"]
    assert api.get("/api/me").json() == {"username": "alice", "role": "editor"}
    api.post("/api/logout")
    assert api.get("/api/me").status_code == 401


def test_same_message_for_unknown_user_and_wrong_password(api):
    a, b = login(api, "nobody"), login(api, "alice", "wrong-password")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_lock_after_five_failures(api):
    assert [login(api, password="bad-password").status_code for _ in range(5)] == [401] * 5
    assert login(api).status_code == 429


def test_disabled_account_loses_session(api, fake):
    login(api)
    assert api.get("/api/me").status_code == 200
    fake.data["_USERS"][1][3] = False
    assert api.get("/api/me").status_code == 401


def test_forged_tampered_and_expired_cookies_are_rejected(api):
    import time
    api.cookies.set(auth.COOKIE, auth.make_token("alice", time.time() + 100)[:-2] + "xx")
    assert api.get("/api/me").status_code == 401
    api.cookies.set(auth.COOKIE, auth.make_token("alice", time.time() - 1))
    assert api.get("/api/me").status_code == 401
    api.cookies.set(auth.COOKIE, "garbage")
    assert api.get("/api/me").status_code == 401
    api.cookies.set(auth.COOKIE, auth.make_token("alice", time.time() + 100))
    assert api.get("/api/me").status_code == 200


def test_token_signed_with_another_secret_is_rejected(api, monkeypatch):
    import time
    token = auth.make_token("alice", time.time() + 100)
    monkeypatch.setattr(auth, "get_settings", lambda: SimpleNamespace(cookie_secure=False, session_secret="t" * 32))
    api.cookies.set(auth.COOKIE, token)
    assert api.get("/api/me").status_code == 401


def test_role_guard(fake):
    mini = FastAPI(dependencies=[Depends(require_session)])

    @mini.get("/api/write", dependencies=[Depends(require_role("editor", "admin"))])
    def write():
        return {"ok": True}

    mini.dependency_overrides[get_client] = lambda: fake
    mini.include_router(auth.router)
    http = TestClient(mini)
    http.post("/api/login", json={"username": "viewer1", "password": PASSWORD})
    assert http.get("/api/write").status_code == 403
    http.post("/api/login", json={"username": "alice", "password": PASSWORD})
    assert http.get("/api/write").status_code == 200
