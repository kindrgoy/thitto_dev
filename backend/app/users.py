"""Accounts kept in the hidden _USERS tab. Passwords are stored only as salted scrypt hashes."""
import hashlib
import hmac
import os
import re
from datetime import datetime, timezone

from app import audit

USERS_TAB = "_USERS"
HEADERS = ["username", "password_hash", "role", "active", "created_at"]
ROLES = ("viewer", "editor", "admin")
USERNAME = re.compile(r"^[a-z0-9._-]{3,32}$")
MIN_PASSWORD = 10
SCRYPT = {"n": 2**14, "r": 8, "p": 1}
FRESH_SECONDS = 30  # a new or disabled account takes effect within this time


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, dklen=32, **SCRYPT)
    return f"scrypt${SCRYPT['n']}${SCRYPT['r']}${SCRYPT['p']}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), dklen=32,
                                   n=int(n), r=int(r), p=int(p))
        return hmac.compare_digest(candidate, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


DUMMY_HASH = hash_password("unused-password")  # keeps timing equal for unknown usernames


def load_users(client) -> dict[str, dict]:
    if USERS_TAB not in client.metadata()["worksheets"]:
        return {}
    rows, _ = client.rows(USERS_TAB, max_age=FRESH_SECONDS)
    if not rows:
        return {}
    columns = {str(name).strip().lower(): i for i, name in enumerate(rows[0])}
    if not {"username", "password_hash", "role", "active"} <= columns.keys():
        return {}
    users = {}
    for row in rows[1:]:
        def cell(name):
            i = columns[name]
            return row[i] if i < len(row) else ""
        name = str(cell("username")).strip().lower()
        if name:
            users[name] = {
                "hash": str(cell("password_hash")),
                "role": str(cell("role")).strip().lower(),
                "active": cell("active") in (True, "TRUE", "true", 1),
            }
    return users


def authenticate(client, username: str, password: str) -> dict | None:
    user = load_users(client).get(username.strip().lower())
    ok = verify_password(password, user["hash"] if user else DUMMY_HASH)
    if ok and user and user["active"] and user["role"] in ROLES:
        return {"username": username.strip().lower(), "role": user["role"]}
    return None


def create_user(client, username: str, password: str, role: str) -> None:
    """Raises ValueError with a readable message if the input is not acceptable."""
    username = username.strip().lower()
    if not USERNAME.match(username):
        raise ValueError("Username must be 3-32 characters: letters, digits, dot, dash, underscore.")
    if role not in ROLES:
        raise ValueError(f"Role must be one of: {', '.join(ROLES)}.")
    if len(password) < MIN_PASSWORD or password.lower() == username:
        raise ValueError(f"Password must be at least {MIN_PASSWORD} characters and not the username.")
    client.ensure_tab(USERS_TAB, HEADERS, hidden=True)
    client._cache.pop(f"rows:{USERS_TAB}", None) if hasattr(client, "_cache") else None
    rows, _ = client.rows(USERS_TAB, refresh=True)
    if any(str(r[0]).strip().lower() == username for r in rows[1:] if r):
        raise ValueError("That username already exists.")
    client.append_row(USERS_TAB, [username, hash_password(password), role, True,
                                  datetime.now(timezone.utc).isoformat(timespec="seconds")])
    audit.record(client, "cli", "create_user", USERS_TAB, f"{username} ({role})")
