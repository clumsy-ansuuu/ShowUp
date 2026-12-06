"""Password hashing and signed session tokens (stdlib only)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

import config

PBKDF2_ITERATIONS = 600_000
LEGACY_ITERATIONS = 120_000  # format used by the first version: "salt$digest"
TOKEN_TTL_SECONDS = 7 * 24 * 3600


# --------------------------------------------------------------------------- #
# Passwords
# --------------------------------------------------------------------------- #
def _derive(password: str, salt: str, iterations: int) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations
    ).hex()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = _derive(password, salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    parts = stored.split("$")
    try:
        if len(parts) == 4 and parts[0] == "pbkdf2_sha256":
            iterations, salt, expected = int(parts[1]), parts[2], parts[3]
        elif len(parts) == 2:  # legacy "salt$digest"
            iterations, salt, expected = LEGACY_ITERATIONS, parts[0], parts[1]
        else:
            return False
    except ValueError:
        return False
    return hmac.compare_digest(_derive(password, salt, iterations), expected)


def needs_rehash(stored: str | None) -> bool:
    return bool(stored) and not str(stored).startswith(f"pbkdf2_sha256${PBKDF2_ITERATIONS}$")


# A throw-away hash so failed logins for unknown accounts cost the same time.
DUMMY_HASH = hash_password("not-a-real-password")


# --------------------------------------------------------------------------- #
# Session tokens:  base64url(payload) "." base64url(HMAC-SHA256)
# --------------------------------------------------------------------------- #
def _secret() -> bytes:
    configured = config.env("SHOWUP_SECRET")
    if configured:
        return configured.encode("utf-8")
    # No secret configured: create one next to the DB so tokens survive restarts.
    path = config.db_path().with_name(".showup_secret")
    if not path.exists():
        path.write_text(secrets.token_hex(32), encoding="utf-8")
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path.read_text(encoding="utf-8").strip().encode("utf-8")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def create_token(user_id: int, ttl: int = TOKEN_TTL_SECONDS) -> str:
    payload = _b64(json.dumps({"uid": int(user_id), "exp": int(time.time()) + ttl}).encode())
    sig = _b64(hmac.new(_secret(), payload.encode("ascii"), hashlib.sha256).digest())
    return f"{payload}.{sig}"


def verify_token(token: str | None) -> dict[str, Any] | None:
    if not token or token.count(".") != 1:
        return None
    payload_b64, sig = token.split(".")
    expected = _b64(hmac.new(_secret(), payload_b64.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(_unb64(payload_b64))
    except (ValueError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or int(data.get("exp", 0)) < time.time():
        return None
    return data
