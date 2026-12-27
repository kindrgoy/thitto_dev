import pytest

from app.users import HEADERS, authenticate, create_user, hash_password, verify_password
from tests.fakes import FakeClient


def client():
    return FakeClient([
        HEADERS,
        ["alice", hash_password("correct-password-1"), "editor", True, "t"],
        ["bob", hash_password("other-password-22"), "viewer", False, "t"],
    ])


def test_hash_roundtrip_and_salt():
    a, b = hash_password("secret-password-1"), hash_password("secret-password-1")
    assert a != b and a.startswith("scrypt$")
    assert verify_password("secret-password-1", a) and not verify_password("nope", a)
    assert not verify_password("x", "garbage")


def test_authenticate_cases():
    c = client()
    assert authenticate(c, " Alice ", "correct-password-1") == {"username": "alice", "role": "editor"}
    assert authenticate(c, "alice", "wrong-password") is None
    assert authenticate(c, "bob", "other-password-22") is None  # disabled
    assert authenticate(c, "nobody", "whatever-password") is None


def test_create_user_stores_hash_hidden_and_audits():
    c = FakeClient(tabs=())
    create_user(c, "Dewi", "a-long-password", "editor")
    row = c.data["_USERS"][1]
    assert row[0] == "dewi" and row[2] == "editor" and row[3] is True
    assert "a-long-password" not in str(c.data) and row[1].startswith("scrypt$")
    assert "_USERS" in c.hidden and c.data["_AUDIT"][-1][1:4] == ["cli", "create_user", "_USERS"]
    assert authenticate(c, "dewi", "a-long-password")


@pytest.mark.parametrize("name,password,role", [
    ("Dewi", "short", "editor"), ("ab", "a-long-password", "editor"),
    ("dewi", "a-long-password", "owner"), ("a b c", "a-long-password", "viewer"),
])
def test_create_user_rejects_bad_input(name, password, role):
    with pytest.raises(ValueError):
        create_user(FakeClient(tabs=()), name, password, role)


def test_duplicate_username_rejected():
    with pytest.raises(ValueError, match="exists"):
        create_user(client(), "ALICE", "a-long-password", "viewer")
