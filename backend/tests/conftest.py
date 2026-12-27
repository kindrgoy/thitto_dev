import pytest
from fastapi import Request

from app.auth import require_session
from app.main import app


@pytest.fixture(autouse=True)
def logged_in(request):
    """Data tests skip the login; test_auth.py checks it for real."""
    if request.module.__name__.endswith("test_auth"):
        yield
        return

    def fake_session(request: Request):
        request.state.user = {"username": "tester", "role": "admin"}

    app.dependency_overrides[require_session] = fake_session
    yield
    app.dependency_overrides.clear()
