"""Authentication helpers: PBKDF2-HMAC-SHA256 passwords, sessions, PATs, and HTTP Basic Auth."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from typing import Any

from .db import Database

PBKDF2_ITERATIONS = 200_000
SESSION_COOKIE_NAME = "achilleshub_session"
SESSION_TTL_DAYS = 14


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iter_s, salt_hex, hash_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_s)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except Exception:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_pat() -> tuple[str, str, str]:
    """Return `(raw_token, token_hash, token_prefix)`."""
    raw = "ach_" + secrets.token_hex(20)
    return raw, hash_token(raw), raw[:12]


def create_user_session(db: Database, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    db.create_session(token, user_id, expires)
    return token


def get_session_token_from_headers(headers: Any) -> str | None:
    cookie_header = headers.get("Cookie")
    if not cookie_header:
        return None
    cookie = SimpleCookie()
    try:
        cookie.load(cookie_header)
    except Exception:
        return None
    morsel = cookie.get(SESSION_COOKIE_NAME)
    return morsel.value if morsel else None


def authenticate_basic_or_bearer(db: Database, auth_header: str | None) -> dict[str, Any] | None:
    """Authenticate an HTTP Authorization header (Basic username:password/PAT or Bearer PAT)."""
    if not auth_header:
        return None
    parts = auth_header.strip().split(" ", 1)
    if len(parts) != 2:
        return None
    scheme, value = parts[0].lower(), parts[1].strip()

    if scheme == "bearer":
        return db.get_user_by_token_hash(hash_token(value))

    if scheme == "basic":
        try:
            decoded = base64.b64decode(value).decode("utf-8")
        except Exception:
            return None
        if ":" not in decoded:
            return None
        username, secret = decoded.split(":", 1)

        # 1. Check Personal Access Token in password slot (or username slot when password is empty)
        if secret:
            tok_user = db.get_user_by_token_hash(hash_token(secret))
            if tok_user is not None:
                if not username or username.lower() in (tok_user["username"].lower(), "x-access-token", "token", "oauth2"):
                    return tok_user
        if username and not secret:
            tok_user = db.get_user_by_token_hash(hash_token(username))
            if tok_user is not None:
                return tok_user

        # 2. Check username + password
        user = db.get_user_by_username(username)
        if user and verify_password(secret, user["password_hash"]):
            return user

    return None


def get_current_user(db: Database, headers: Any) -> dict[str, Any] | None:
    """Resolve authenticated user from session cookie or Authorization header."""
    tok = get_session_token_from_headers(headers)
    if tok:
        user = db.get_user_by_session(tok)
        if user:
            return user
    return authenticate_basic_or_bearer(db, headers.get("Authorization"))
