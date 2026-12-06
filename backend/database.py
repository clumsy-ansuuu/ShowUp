"""SQLite access, schema and migrations for Showup.

``init_db()`` is the only place that creates or alters tables. It is safe to run
on every start-up and understands three situations:

* fresh database          -> create the current schema, then seed demo events
* current database        -> add any missing columns/indexes (no data touched)
* legacy (v0) database    -> the first prototype used ``users.name``, ``tickets``,
                             ``notifications`` ... ; a backup copy is written to
                             ``showup.db.bak-legacy`` and the data is migrated.
"""
from __future__ import annotations

import json
import re
import secrets
import shutil
import sqlite3
from datetime import datetime, timezone

import config
import seed
from security import hash_password


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(config.db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- #
# Current schema
# --------------------------------------------------------------------------- #
SCHEMA = {
    "users": """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'explorer',      -- 'explorer' | 'host'
            is_admin INTEGER NOT NULL DEFAULT 0,
            pfp_url TEXT NOT NULL DEFAULT '',
            interests TEXT NOT NULL DEFAULT '',
            language TEXT NOT NULL DEFAULT 'en',        -- 'en' | 'ne'
            notify_email TEXT NOT NULL DEFAULT '',      -- where alert emails go ('' = account email)
            google_sub TEXT,
            created_at TEXT NOT NULL
        )""",
    "events": """
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            venue TEXT NOT NULL DEFAULT '',
            city TEXT NOT NULL DEFAULT '',
            address TEXT NOT NULL DEFAULT '',
            maps_url TEXT NOT NULL DEFAULT '',
            event_date TEXT NOT NULL DEFAULT '',        -- YYYY-MM-DD
            start_time TEXT NOT NULL DEFAULT '',        -- HH:MM
            end_time TEXT NOT NULL DEFAULT '',
            organizer TEXT NOT NULL DEFAULT 'Showup Community',
            price INTEGER NOT NULL DEFAULT 0,           -- NPR, 0 = free
            roles TEXT NOT NULL DEFAULT 'volunteer, speaker, participate',
            topics TEXT NOT NULL DEFAULT 'TECH',
            owner_email TEXT NOT NULL DEFAULT '',       -- who may edit/delete ('' = admin only)
            created_at TEXT NOT NULL DEFAULT '',
            -- Optional fields carried over from the v0 prototype. Not exposed by the
            -- API yet; kept so the data is not lost and can be wired up later.
            lat REAL, lng REAL,
            certificate TEXT DEFAULT 'yes',
            food TEXT DEFAULT 'no',
            contact TEXT,
            approved INTEGER DEFAULT 1
        )""",
    "role_claims": """
        CREATE TABLE IF NOT EXISTS role_claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
            event_title TEXT NOT NULL DEFAULT '',
            role_name TEXT NOT NULL,
            user_email TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT ''
        )""",
    "host_history": """
        CREATE TABLE IF NOT EXISTS host_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,                       -- published | updated | deleted
            event_id INTEGER,
            title TEXT NOT NULL,
            venue TEXT NOT NULL DEFAULT '',
            city TEXT NOT NULL DEFAULT '',
            event_date TEXT NOT NULL DEFAULT '',
            payload_json TEXT NOT NULL DEFAULT '{}',
            actor_email TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )""",
    "event_alerts": """
        CREATE TABLE IF NOT EXISTS event_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
            email TEXT NOT NULL DEFAULT '',
            topic TEXT NOT NULL DEFAULT '',
            area TEXT NOT NULL DEFAULT '',
            enabled INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )""",
    "sent_notifications": """
        CREATE TABLE IF NOT EXISTS sent_notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            recipient_email TEXT NOT NULL,
            event_title TEXT NOT NULL,
            topic TEXT NOT NULL DEFAULT '',
            area TEXT NOT NULL DEFAULT '',
            delivery_status TEXT NOT NULL,
            sent_at TEXT NOT NULL
        )""",
}

# Columns that older databases may be missing: table -> {column: DDL fragment}
ADDITIVE_COLUMNS = {
    "users": {
        "notify_email": "TEXT NOT NULL DEFAULT ''",
        "google_sub": "TEXT",
    },
    "events": {
        "maps_url": "TEXT NOT NULL DEFAULT ''",
        "owner_email": "TEXT NOT NULL DEFAULT ''",
        "created_at": "TEXT NOT NULL DEFAULT ''",
    },
    "role_claims": {"event_title": "TEXT NOT NULL DEFAULT ''"},
    "host_history": {"actor_email": "TEXT NOT NULL DEFAULT ''"},
    "event_alerts": {"user_id": "INTEGER"},
    "sent_notifications": {"user_id": "INTEGER"},
}

INDEXES = [
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_google_sub ON users(google_sub) WHERE google_sub IS NOT NULL",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_claims_unique ON role_claims(event_id, lower(user_email), lower(role_name))",
    "CREATE INDEX IF NOT EXISTS idx_claims_user ON role_claims(lower(user_email))",
    "CREATE INDEX IF NOT EXISTS idx_events_date ON events(event_date)",
    "CREATE INDEX IF NOT EXISTS idx_alerts_user ON event_alerts(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_history_actor ON host_history(actor_email)",
]


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
        is not None
    )


def slugify_username(raw: str, fallback: str = "member") -> str:
    """Lower-case handle using only a-z 0-9 _ . (2-30 chars)."""
    cleaned = re.sub(r"[^a-z0-9_.]", "", (raw or "").strip().lstrip("@").lower().replace(" ", "_"))
    cleaned = cleaned[:30]
    return cleaned if len(cleaned) >= 2 else fallback


def unique_username(conn: sqlite3.Connection, base: str) -> str:
    candidate, n = base, 1
    while conn.execute("SELECT 1 FROM users WHERE lower(username)=?", (candidate.lower(),)).fetchone():
        suffix = str(n)
        candidate = f"{base[: 30 - len(suffix)]}{suffix}"
        n += 1
    return candidate


# --------------------------------------------------------------------------- #
# Migrations
# --------------------------------------------------------------------------- #
def _is_legacy(conn: sqlite3.Connection) -> bool:
    if _table_exists(conn, "users") and "username" not in _columns(conn, "users"):
        return True
    if _table_exists(conn, "host_history") and "payload_json" not in _columns(conn, "host_history"):
        return True
    return False


def _migrate_users(conn: sqlite3.Connection) -> None:
    if "username" in _columns(conn, "users"):
        return
    conn.execute("ALTER TABLE users RENAME TO users_legacy")
    conn.execute(SCHEMA["users"])
    legacy = conn.execute("SELECT * FROM users_legacy ORDER BY id").fetchall()
    for index, row in enumerate(legacy):
        keys = row.keys()
        email = str(row["email"]).strip().lower()
        display = row["name"] if "name" in keys else ""
        username = unique_username(conn, slugify_username(display, email.split("@")[0]))
        old_role = (row["role"] if "role" in keys else "") or ""
        role = "host" if old_role.lower() in ("host", "logger") else "explorer"
        # Google-only accounts had no password: give them an unusable random one.
        pw_hash = row["password_hash"] if "password_hash" in keys and row["password_hash"] else None
        conn.execute(
            """INSERT INTO users (id, username, email, password_hash, role, is_admin,
                                  google_sub, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                row["id"],
                username,
                email,
                pw_hash or hash_password(secrets.token_urlsafe(24)),
                role,
                1 if index == 0 else 0,  # same rule as registration: first user is admin
                row["google_sub"] if "google_sub" in keys else None,
                (row["created_at"] if "created_at" in keys else None) or now_iso(),
            ),
        )
    conn.execute("DROP TABLE users_legacy")


def _migrate_host_history(conn: sqlite3.Connection) -> None:
    if "payload_json" in _columns(conn, "host_history"):
        return
    conn.execute("ALTER TABLE host_history RENAME TO host_history_legacy")
    conn.execute(SCHEMA["host_history"])
    for r in conn.execute("SELECT * FROM host_history_legacy ORDER BY id").fetchall():
        d = dict(r)
        try:
            event_id = int(d.get("event_id")) if d.get("event_id") not in (None, "") else None
        except (TypeError, ValueError):
            event_id = None
        conn.execute(
            """INSERT INTO host_history (action, event_id, title, venue, city, event_date,
                                         payload_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                d.get("action") or "published",
                event_id,
                d.get("title") or "Untitled Event",
                d.get("venue") or "",
                d.get("city") or "",
                d.get("event_date") or "",
                json.dumps(d, default=str),
                d.get("created_at") or now_iso(),
            ),
        )
    conn.execute("DROP TABLE host_history_legacy")


def _add_missing_columns(conn: sqlite3.Connection) -> None:
    for table, columns in ADDITIVE_COLUMNS.items():
        existing = _columns(conn, table)
        for name, ddl in columns.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def _backfill_and_dedupe(conn: sqlite3.Connection) -> None:
    now = now_iso()
    conn.execute("UPDATE events SET created_at = ? WHERE created_at = ''", (now,))
    conn.execute("UPDATE role_claims SET created_at = ? WHERE created_at = ''", (now,))
    conn.execute(
        """UPDATE role_claims
           SET event_title = COALESCE((SELECT title FROM events WHERE events.id = role_claims.event_id), '')
           WHERE event_title = ''"""
    )
    # The first version let one person claim the same role repeatedly; keep the earliest.
    conn.execute(
        """DELETE FROM role_claims WHERE id NOT IN (
               SELECT MIN(id) FROM role_claims
               GROUP BY event_id, lower(user_email), lower(role_name))"""
    )
    # Attach alert rules to the account that owns the recipient address.
    conn.execute(
        """UPDATE event_alerts SET user_id = (
               SELECT id FROM users WHERE lower(users.email) = lower(event_alerts.email))
           WHERE user_id IS NULL"""
    )
    conn.execute(
        """UPDATE sent_notifications SET user_id = (
               SELECT id FROM users WHERE lower(users.email) = lower(sent_notifications.recipient_email))
           WHERE user_id IS NULL"""
    )


def init_db() -> None:
    path = config.db_path()
    conn = get_db()
    conn.isolation_level = None  # manual transaction so a failed migration rolls back fully
    try:
        if path.exists() and _table_exists(conn, "users") and _is_legacy(conn):
            backup = path.with_name(path.name + ".bak-legacy")
            if not backup.exists():
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                shutil.copy2(path, backup)

        conn.execute("BEGIN IMMEDIATE")
        try:
            if _table_exists(conn, "users"):
                _migrate_users(conn)
            if _table_exists(conn, "host_history"):
                _migrate_host_history(conn)
            for ddl in SCHEMA.values():
                conn.execute(ddl)
            _add_missing_columns(conn)
            _backfill_and_dedupe(conn)
            for ddl in INDEXES:
                conn.execute(ddl)
            seed.seed_events(conn)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()
