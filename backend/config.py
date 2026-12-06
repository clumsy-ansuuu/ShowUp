"""Runtime configuration for the Showup backend.

Values come from real environment variables first, then from an optional
``backend/.env`` file (simple KEY=VALUE lines). No third-party dependency needed.
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def db_path() -> Path:
    """Absolute DB path. Read on every call so tests can point at a temp file."""
    override = env("SHOWUP_DB")
    return Path(override) if override else BASE_DIR / "showup.db"


def google_client_id() -> str:
    return env("GOOGLE_CLIENT_ID")


def cors_origins() -> list[str]:
    return [o.strip() for o in env("CORS_ORIGINS").split(",") if o.strip()]


# Dev convenience: any localhost / private-LAN origin may call the API, so the
# Vite dev server works from a phone on the same Wi-Fi. Add real domains via
# CORS_ORIGINS for deployment.
CORS_DEV_ORIGIN_REGEX = (
    r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}"
    r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(:\d+)?$"
)
