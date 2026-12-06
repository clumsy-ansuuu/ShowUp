"""Showup API (FastAPI + SQLite).

Auth model: register/login/google return ``{"user": ..., "token": ...}``. The token
is sent back as ``Authorization: Bearer <token>`` on protected routes.
"""

import json
import secrets
import smtplib
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime
from email.message import EmailMessage
from typing import Any
from urllib.parse import urlencode, urlparse
from urllib.request import Request as UrlRequest
from urllib.request import urlopen

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

import config
import security
from database import get_db, init_db, now_iso, slugify_username, unique_username


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Showup API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins(),
    allow_origin_regex=config.CORS_DEV_ORIGIN_REGEX,
    allow_credentials=False,  # bearer tokens, no cookies
    allow_methods=["*"],
    allow_headers=["*"],
)

ROLES_ALLOWED_USER = ("explorer", "host")
ROLE_ALIASES = {
    "explorer": "explorer",
    "finder": "explorer",
    "host": "host",
    "organizer": "host",
}


def normalize_user_role(raw: Any, default: str = "explorer") -> str:
    val = str(raw or "").strip().lower()
    if val in ROLE_ALIASES:
        return ROLE_ALIASES[val]
    return ROLE_ALIASES.get(default, "explorer")
PUBLIC_EVENT_FIELDS = (
    "id", "title", "description", "venue", "city", "address", "maps_url",
    "event_date", "start_time", "end_time", "organizer", "price", "roles",
    "topics", "created_at",
)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=400, detail=detail)


def public_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "username": row["username"],
        "email": row["email"],
        "role": row["role"],
        "is_admin": bool(row["is_admin"]),
        "pfp_url": row["pfp_url"],
        "interests": row["interests"],
        "language": row["language"],
    }


def auth_response(row: sqlite3.Row) -> dict[str, Any]:
    return {"user": public_user(row), "token": security.create_token(row["id"])}


def optional_user(authorization: str | None = Header(default=None)) -> sqlite3.Row | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    data = security.verify_token(authorization[7:].strip())
    if not data:
        return None
    conn = get_db()
    try:
        return conn.execute("SELECT * FROM users WHERE id = ?", (data["uid"],)).fetchone()
    finally:
        conn.close()


def current_user(user: sqlite3.Row | None = Depends(optional_user)) -> sqlite3.Row:
    if user is None:
        raise HTTPException(status_code=401, detail="Please log in to continue.")
    return user


def host_user(user: sqlite3.Row = Depends(current_user)) -> sqlite3.Row:
    if user["role"] != "host" and not user["is_admin"]:
        raise HTTPException(status_code=403, detail="Only host accounts can do this.")
    return user


def can_edit_event(user: sqlite3.Row | None, event: sqlite3.Row | dict[str, Any]) -> bool:
    if user is None:
        return False
    if user["is_admin"]:
        return True
    owner = (event["owner_email"] or "").strip().lower()
    return bool(owner) and owner == user["email"].lower()


def event_out(row: sqlite3.Row, user: sqlite3.Row | None) -> dict[str, Any]:
    out = {k: row[k] for k in PUBLIC_EVENT_FIELDS}
    out["can_edit"] = can_edit_event(user, row)
    return out


# --- login throttling (in-memory; resets on restart) ------------------------ #
_FAIL_LIMIT, _FAIL_WINDOW = 8, 15 * 60
_login_failures: dict[str, list[float]] = {}


def _throttle_key(request: Request, identifier: str) -> str:
    host = request.client.host if getattr(request, "client", None) else "?"
    return f"{host}|{identifier}"


def _check_throttle(key: str) -> None:
    cutoff = time.time() - _FAIL_WINDOW
    hits = [t for t in _login_failures.get(key, []) if t > cutoff]
    _login_failures[key] = hits
    if len(hits) >= _FAIL_LIMIT:
        raise HTTPException(status_code=429, detail="Too many failed attempts. Try again in a few minutes.")


# --- validation ------------------------------------------------------------- #
def _text(payload: dict[str, Any], key: str, max_len: int) -> str:
    value = str(payload.get(key) or "").strip()
    if len(value) > max_len:
        raise bad_request(f"{key.replace('_', ' ').capitalize()} is too long (max {max_len} characters).")
    return value


def _valid_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _tag_list(raw: str, *, upper: bool, max_items: int, max_len: int, label: str) -> str:
    seen: list[str] = []
    for part in raw.replace(";", ",").split(","):
        tag = " ".join(part.split())
        tag = tag.upper() if upper else tag.lower()
        if not tag:
            continue
        if len(tag) > max_len:
            raise bad_request(f"Each {label} must be at most {max_len} characters.")
        if tag not in seen:
            seen.append(tag)
    if len(seen) > max_items:
        raise bad_request(f"Please list at most {max_items} {label}s.")
    return ", ".join(seen)


def clean_event_fields(payload: dict[str, Any], *, partial: bool) -> dict[str, Any]:
    """Validate event input. With partial=True only the supplied keys are checked."""
    out: dict[str, Any] = {}

    def has(key: str) -> bool:
        return (not partial) or (key in payload and payload[key] is not None)

    if has("title"):
        out["title"] = _text(payload, "title", 120)
        if not out["title"]:
            raise bad_request("Please enter an event title.")
    for key, limit in (("description", 2000), ("venue", 120), ("city", 80),
                       ("address", 200), ("organizer", 80)):
        if has(key):
            out[key] = _text(payload, key, limit)
    if has("maps_url"):
        out["maps_url"] = _text(payload, "maps_url", 500)
        if not out["maps_url"]:
            raise bad_request("A Google Maps link is required.")
        if not _valid_http_url(out["maps_url"]):
            raise bad_request("The map link must start with http:// or https://.")
    if has("event_date"):
        out["event_date"] = _text(payload, "event_date", 10)
        try:
            datetime.strptime(out["event_date"], "%Y-%m-%d")
        except ValueError:
            raise bad_request("Please enter the event date as YYYY-MM-DD.") from None
    for key in ("start_time", "end_time"):
        if has(key):
            out[key] = _text(payload, key, 5)
            if out[key]:
                try:
                    datetime.strptime(out[key], "%H:%M")
                except ValueError:
                    raise bad_request("Times must look like HH:MM (24-hour).") from None
    if has("price"):
        try:
            price = int(float(payload.get("price") or 0))
        except (TypeError, ValueError):
            raise bad_request("Fee must be a number (0 means free).") from None
        if not 0 <= price <= 1_000_000:
            raise bad_request("Fee must be between 0 and 1,000,000 NPR.")
        out["price"] = price
    if has("roles"):
        out["roles"] = _tag_list(str(payload.get("roles") or ""), upper=False, max_items=8,
                                 max_len=30, label="role") or "volunteer, speaker, participate"
    if has("topics"):
        out["topics"] = _tag_list(str(payload.get("topics") or ""), upper=True, max_items=8,
                                  max_len=24, label="topic") or "TECH"
    return out


def _valid_email(value: str) -> bool:
    return 3 <= len(value) <= 254 and "@" in value and " " not in value


def _valid_pfp(value: str) -> bool:
    if not value:
        return True
    if len(value) > 300_000:
        return False
    return value.startswith("data:image/") or _valid_http_url(value)


# --------------------------------------------------------------------------- #
# Alerts (email notifications when a matching event is published)
# --------------------------------------------------------------------------- #
def _send_alert_mail(to_email: str, subject: str, body: str) -> str:
    smtp_host = config.env("SMTP_HOST")
    smtp_user = config.env("SMTP_USER")
    smtp_pass = config.env("SMTP_PASS")
    if not smtp_host or not to_email:
        return "logged_no_smtp"
    try:
        msg = EmailMessage()
        msg["Subject"] = " ".join(subject.split())
        msg["From"] = config.env("SMTP_FROM") or smtp_user or "noreply@showup.local"
        msg["To"] = to_email
        msg.set_content(body)
        with smtplib.SMTP(smtp_host, int(config.env("SMTP_PORT", "587")), timeout=10) as server:
            server.starttls()
            if smtp_user and smtp_pass:
                server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return "sent_smtp"
    except Exception as exc:  # never let a mail problem break the request
        return f"failed_{type(exc).__name__}"


def alert_matches(topic: str, area: str, ev: dict[str, Any]) -> bool:
    topic, area = topic.strip().lower(), area.strip().lower()
    tags = {t.strip().lower() for t in str(ev.get("topics") or "").split(",")}
    words = set(
        "".join(c if c.isalnum() else " " for c in f"{ev.get('title', '')} {ev.get('description', '')}".lower()).split()
    )
    topic_ok = (not topic) or topic in tags or topic in words
    place = f"{ev.get('venue', '')} {ev.get('address', '')} {ev.get('city', '')}".lower()
    area_ok = (not area) or area in place
    return topic_ok and area_ok


def dispatch_alerts(ev: dict[str, Any]) -> None:
    """Runs in a background task after the event is saved."""
    conn = get_db()
    try:
        rules = conn.execute(
            """SELECT a.*, u.email AS account_email, u.notify_email
               FROM event_alerts a JOIN users u ON u.id = a.user_id
               WHERE a.enabled = 1"""
        ).fetchall()
        owner = str(ev.get("owner_email") or "").lower()
        title = str(ev.get("title") or "New event")
        for r in rules:
            recipient = (r["notify_email"] or r["account_email"]).strip()
            if not recipient or r["account_email"].lower() == owner:
                continue
            if not alert_matches(r["topic"], r["area"], ev):
                continue
            status = _send_alert_mail(
                recipient,
                f"Showup alert: {title}",
                f"New event '{title}' at {ev.get('venue', '')}, {ev.get('city', '')} ({ev.get('event_date', '')}).",
            )
            conn.execute(
                """INSERT INTO sent_notifications
                   (user_id, recipient_email, event_title, topic, area, delivery_status, sent_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (r["user_id"], recipient, title, r["topic"], r["area"], status, now_iso()),
            )
        conn.commit()
    finally:
        conn.close()


def record_history(conn: sqlite3.Connection, action: str, ev: dict[str, Any], actor: str) -> None:
    conn.execute(
        """INSERT INTO host_history (action, event_id, title, venue, city, event_date,
                                     payload_json, actor_email, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (action, ev.get("id"), ev.get("title") or "Untitled Event", ev.get("venue") or "",
         ev.get("city") or "", ev.get("event_date") or "",
         json.dumps({k: ev.get(k) for k in PUBLIC_EVENT_FIELDS}, default=str), actor, now_iso()),
    )


# --------------------------------------------------------------------------- #
# Google sign-in
# --------------------------------------------------------------------------- #
def _http_json(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    with urlopen(UrlRequest(url, headers=headers or {}), timeout=8) as resp:
        return json.loads(resp.read().decode("utf-8"))


def verify_google(credential: str, access_token: str) -> dict[str, str]:
    client_id = config.google_client_id()
    if not client_id:
        raise HTTPException(
            status_code=503,
            detail="Google sign-in is not configured on the server (set GOOGLE_CLIENT_ID in backend/.env).",
        )
    try:
        if credential:
            info = _http_json("https://oauth2.googleapis.com/tokeninfo?" + urlencode({"id_token": credential}))
            audience = info.get("aud")
        elif access_token:
            # tokeninfo tells us which app the token was issued to; userinfo alone would not.
            info = _http_json("https://oauth2.googleapis.com/tokeninfo?" + urlencode({"access_token": access_token}))
            audience = info.get("aud") or info.get("azp")
            profile = _http_json("https://www.googleapis.com/oauth2/v3/userinfo",
                                 {"Authorization": f"Bearer {access_token}"})
            info = {**info, **{k: v for k, v in profile.items() if v}}
        else:
            raise bad_request("Google token is required.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Google could not verify this sign-in.") from None

    if audience != client_id:
        raise HTTPException(status_code=401, detail="Google token was issued for a different app.")
    email = str(info.get("email") or "").strip().lower()
    if not _valid_email(email):
        raise HTTPException(status_code=401, detail="Google account did not return an email.")
    if str(info.get("email_verified", "false")).lower() != "true":
        raise HTTPException(status_code=401, detail="Google account email is not verified.")
    return {
        "sub": str(info.get("sub") or ""),
        "email": email,
        "name": str(info.get("name") or email.split("@")[0]).strip(),
        "picture": str(info.get("picture") or "").strip(),
    }


def upsert_google_user(info: dict[str, str], role: str) -> sqlite3.Row:
    role = role if role in ROLES_ALLOWED_USER else "explorer"
    conn = get_db()
    try:
        user = None
        if info["sub"]:
            user = conn.execute("SELECT * FROM users WHERE google_sub = ?", (info["sub"],)).fetchone()
        if user is None:
            user = conn.execute("SELECT * FROM users WHERE lower(email) = ?", (info["email"],)).fetchone()
        if user:
            if info["sub"] and not user["google_sub"]:
                conn.execute("UPDATE users SET google_sub = ? WHERE id = ?", (info["sub"], user["id"]))
            if not user["pfp_url"] and _valid_pfp(info["picture"]):
                conn.execute("UPDATE users SET pfp_url = ? WHERE id = ?", (info["picture"], user["id"]))
        else:
            username = unique_username(conn, slugify_username(info["name"], info["email"].split("@")[0]))
            first = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
            pfp = info["picture"] if _valid_pfp(info["picture"]) else ""
            cur = conn.execute(
                """INSERT INTO users (username, email, password_hash, role, is_admin, pfp_url, google_sub, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (username, info["email"], security.hash_password(secrets.token_urlsafe(24)),
                 role, 1 if first else 0, pfp, info["sub"] or None, now_iso()),
            )
            user = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
            conn.commit()
            return user
        conn.commit()
        return conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Routes: auth
# --------------------------------------------------------------------------- #
@app.get("/api/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.post("/api/auth/register")
def register_user(payload: dict[str, Any]) -> dict[str, Any]:
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    role = normalize_user_role(payload.get("role"), "explorer")
    if not _valid_email(email):
        raise bad_request("Please enter a valid email address.")
    if not 6 <= len(password) <= 200:
        raise bad_request("Password must be between 6 and 200 characters.")
    raw_name = str(payload.get("username") or payload.get("name") or "").strip()

    conn = get_db()
    try:
        if conn.execute("SELECT 1 FROM users WHERE lower(email) = ?", (email,)).fetchone():
            raise HTTPException(status_code=409, detail="An account with this email already exists. Please log in instead.")
        username = unique_username(conn, slugify_username(raw_name, slugify_username(email.split("@")[0], "member")))
        first = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        try:
            cur = conn.execute(
                """INSERT INTO users (username, email, password_hash, role, is_admin, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (username, email, security.hash_password(password), role, 1 if first else 0, now_iso()),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="That account already exists. Please log in instead.") from None
        return auth_response(conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@app.post("/api/auth/login")
def login_user(payload: dict[str, Any], request: Request) -> dict[str, Any]:
    identifier = str(payload.get("identifier") or payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    if not identifier or not password:
        raise HTTPException(status_code=401, detail="Please enter both your email or username and password.")
    key = _throttle_key(request, identifier)
    _check_throttle(key)

    conn = get_db()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE lower(email) = ? OR lower(username) = ?",
            (identifier, identifier.lstrip("@")),
        ).fetchone()
        ok = security.verify_password(password, user["password_hash"] if user else security.DUMMY_HASH)
        if not user or not ok:
            _login_failures.setdefault(key, []).append(time.time())
            raise HTTPException(status_code=401, detail="Account not found or password is incorrect.")
        _login_failures.pop(key, None)
        requested_role = str(payload.get("role") or "").strip().lower()
        role_updated = False
        if requested_role in ROLE_ALIASES:
            mapped_role = ROLE_ALIASES[requested_role]
            if user["role"] != mapped_role:
                conn.execute("UPDATE users SET role = ? WHERE id = ?", (mapped_role, user["id"]))
                role_updated = True
        if security.needs_rehash(user["password_hash"]):
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                         (security.hash_password(password), user["id"]))
            role_updated = True
        if role_updated:
            conn.commit()
            user = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        return auth_response(user)
    finally:
        conn.close()


@app.post("/api/auth/google")
def google_login(payload: dict[str, Any]) -> dict[str, Any]:
    info = verify_google(str(payload.get("credential") or "").strip(),
                         str(payload.get("access_token") or "").strip())
    user = upsert_google_user(info, normalize_user_role(payload.get("role"), "explorer"))
    return auth_response(user)


@app.get("/api/auth/me")
def me(user: sqlite3.Row = Depends(current_user)) -> dict[str, Any]:
    return {"user": public_user(user)}


# --------------------------------------------------------------------------- #
# Routes: events
# --------------------------------------------------------------------------- #
@app.get("/api/events")
def list_events(user: sqlite3.Row | None = Depends(optional_user)) -> list[dict[str, Any]]:
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM events ORDER BY id DESC").fetchall()
        return [event_out(r, user) for r in rows]
    finally:
        conn.close()


@app.post("/api/events")
def create_event(payload: dict[str, Any], background: BackgroundTasks,
                 user: sqlite3.Row = Depends(host_user)) -> dict[str, Any]:
    fields = clean_event_fields(payload, partial=False)
    if not fields.get("event_date"):
        raise bad_request("Please enter the event date as YYYY-MM-DD.")
    fields["organizer"] = fields.get("organizer") or user["username"]
    fields["owner_email"] = user["email"]
    fields["created_at"] = now_iso()

    names = ", ".join(fields)
    marks = ", ".join("?" for _ in fields)
    conn = get_db()
    try:
        cur = conn.execute(f"INSERT INTO events ({names}) VALUES ({marks})", tuple(fields.values()))
        row = conn.execute("SELECT * FROM events WHERE id = ?", (cur.lastrowid,)).fetchone()
        record_history(conn, "published", dict(row), user["email"])
        conn.commit()
        created = dict(row)
    finally:
        conn.close()
    background.add_task(dispatch_alerts, created)
    return event_out(row, user)


def _load_editable(conn: sqlite3.Connection, event_id: int, user: sqlite3.Row) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Event not found.")
    if not can_edit_event(user, row):
        raise HTTPException(status_code=403, detail="You can only change events you published.")
    return row


@app.put("/api/events/{event_id}")
def update_event(event_id: int, payload: dict[str, Any],
                 user: sqlite3.Row = Depends(current_user)) -> dict[str, Any]:
    fields = clean_event_fields(payload, partial=True)
    conn = get_db()
    try:
        _load_editable(conn, event_id, user)
        if fields:
            sets = ", ".join(f"{k} = ?" for k in fields)
            conn.execute(f"UPDATE events SET {sets} WHERE id = ?", (*fields.values(), event_id))
            if "title" in fields:
                conn.execute("UPDATE role_claims SET event_title = ? WHERE event_id = ?",
                             (fields["title"], event_id))
        row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        record_history(conn, "updated", dict(row), user["email"])
        conn.commit()
        return event_out(row, user)
    finally:
        conn.close()


@app.delete("/api/events/{event_id}")
def delete_event(event_id: int, user: sqlite3.Row = Depends(current_user)) -> dict[str, Any]:
    conn = get_db()
    try:
        row = _load_editable(conn, event_id, user)
        try:
            conn.execute("DELETE FROM role_claims WHERE event_id = ?", (event_id,))
            conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
        except sqlite3.IntegrityError:
            conn.rollback()
            raise HTTPException(status_code=409, detail="This event has linked records and cannot be deleted.") from None
        record_history(conn, "deleted", dict(row), user["email"])
        conn.commit()
        return {"deleted": True, "id": event_id}
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Routes: role claims, history
# --------------------------------------------------------------------------- #
@app.get("/api/roles/claims")
def list_claims(user: sqlite3.Row = Depends(current_user)) -> list[dict[str, Any]]:
    conn = get_db()
    try:
        if user["is_admin"]:
            rows = conn.execute("SELECT * FROM role_claims ORDER BY id DESC").fetchall()
        else:
            rows = conn.execute("SELECT * FROM role_claims WHERE lower(user_email) = ? ORDER BY id DESC",
                                (user["email"].lower(),)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/roles/claim")
def create_claim(payload: dict[str, Any], user: sqlite3.Row = Depends(current_user)) -> dict[str, Any]:
    try:
        event_id = int(payload.get("event_id") or 0)
    except (TypeError, ValueError):
        event_id = 0
    role_name = str(payload.get("role_name") or "").strip().lower()
    if not event_id or not role_name:
        raise bad_request("Event and role are required.")

    conn = get_db()
    try:
        ev = conn.execute("SELECT title, roles FROM events WHERE id = ?", (event_id,)).fetchone()
        if not ev:
            raise HTTPException(status_code=404, detail="Event not found.")
        offered = {r.strip().lower() for r in ev["roles"].split(",")}
        if role_name not in offered:
            raise bad_request(f"This event does not offer the role '{role_name}'.")
        try:
            cur = conn.execute(
                """INSERT INTO role_claims (event_id, event_title, role_name, user_email, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (event_id, ev["title"], role_name, user["email"], now_iso()),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409,
                                detail=f"You already applied as {role_name} for this event.") from None
        return dict(conn.execute("SELECT * FROM role_claims WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@app.get("/api/history")
def get_history(user: sqlite3.Row = Depends(host_user)) -> list[dict[str, Any]]:
    conn = get_db()
    try:
        if user["is_admin"]:
            rows = conn.execute("SELECT * FROM host_history ORDER BY id DESC LIMIT 100").fetchall()
        else:
            rows = conn.execute("SELECT * FROM host_history WHERE lower(actor_email) = ? ORDER BY id DESC LIMIT 100",
                                (user["email"].lower(),)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d.pop("payload_json", None)
            out.append(d)
        return out
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Routes: profile + alert rules (per user)
# --------------------------------------------------------------------------- #
def _profile_bundle(conn: sqlite3.Connection, user_id: int) -> dict[str, Any]:
    u = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    alerts = conn.execute("SELECT id, topic, area, enabled FROM event_alerts WHERE user_id = ? ORDER BY id",
                          (user_id,)).fetchall()
    logs = conn.execute("SELECT * FROM sent_notifications WHERE user_id = ? ORDER BY id DESC LIMIT 30",
                        (user_id,)).fetchall()
    return {
        "user": public_user(u),
        "profile": {
            "username": u["username"],
            "email": u["notify_email"] or u["email"],
            "account_email": u["email"],
            "pfp_url": u["pfp_url"],
            "interests": u["interests"],
            "language": u["language"],
        },
        "alerts": [dict(a) for a in alerts],
        "notifications": [dict(n) for n in logs],
    }


@app.get("/api/profile-alerts")
def get_profile_alerts(user: sqlite3.Row = Depends(current_user)) -> dict[str, Any]:
    conn = get_db()
    try:
        return _profile_bundle(conn, user["id"])
    finally:
        conn.close()


@app.post("/api/profile-alerts")
def post_profile_alerts(body: dict[str, Any], user: sqlite3.Row = Depends(current_user)) -> dict[str, Any]:
    prof = body.get("profile") or {}
    alerts = body.get("alerts") or []
    if not isinstance(prof, dict) or not isinstance(alerts, list):
        raise bad_request("Invalid profile or alert data.")
    if len(alerts) > 20:
        raise bad_request("You can keep at most 20 alert rules.")

    conn = get_db()
    try:
        new = {}
        if "username" in prof and str(prof["username"] or "").strip():
            wanted = slugify_username(str(prof["username"]), "")
            if not wanted:
                raise bad_request("Username must be 2-30 letters, numbers, dots or underscores.")
            if wanted != user["username"]:
                if conn.execute("SELECT 1 FROM users WHERE lower(username) = ? AND id != ?",
                                (wanted, user["id"])).fetchone():
                    raise HTTPException(status_code=409, detail="That username is already taken.")
                new["username"] = wanted
        if "email" in prof:
            notify = str(prof["email"] or "").strip().lower()
            if notify and not _valid_email(notify):
                raise bad_request("Please enter a valid notification email.")
            new["notify_email"] = "" if notify == user["email"].lower() else notify
        if "pfp_url" in prof:
            pfp = str(prof["pfp_url"] or "").strip()
            if not _valid_pfp(pfp):
                raise bad_request("Profile picture is too large or not a valid image.")
            new["pfp_url"] = pfp
        if "interests" in prof:
            new["interests"] = _text(prof, "interests", 200)
        if "language" in prof:
            new["language"] = "ne" if str(prof["language"]).strip() == "ne" else "en"
        if new:
            sets = ", ".join(f"{k} = ?" for k in new)
            conn.execute(f"UPDATE users SET {sets} WHERE id = ?", (*new.values(), user["id"]))

        recipient = new.get("notify_email", user["notify_email"]) or user["email"]
        conn.execute("DELETE FROM event_alerts WHERE user_id = ?", (user["id"],))
        for rule in alerts:
            if not isinstance(rule, dict):
                continue
            topic = _text(rule, "topic", 40)
            area = _text(rule, "area", 60)
            if topic or area:
                conn.execute(
                    "INSERT INTO event_alerts (user_id, email, topic, area, enabled, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (user["id"], recipient, topic, area, 1 if rule.get("enabled", True) else 0, now_iso()),
                )
        conn.commit()
        return _profile_bundle(conn, user["id"])
    finally:
        conn.close()

# PAID_EVENTS_SEED_HELPER
PAID_SAMPLE_EVENTS = [{'title': 'DevFest Nepal 2026 — AI & Cloud Track', 'venue': 'Kathmandu Valley Tech Hub', 'city': 'Kathmandu', 'event_date': '2026-12-18', 'event_time': '09:00 AM', 'price_npr': 800, 'is_free': 0, 'has_certificate': 1, 'has_food': 1, 'topic': 'TECH', 'roles_open': 'volunteer,speaker,host', 'description': 'Hands-on sessions, live demos, and builder networking across AI, cloud, and modern web engineering.'}, {'title': 'U-TEC Hackathon Gamma (36-Hr Build)', 'venue': 'United Technical College', 'city': 'Bharatpur', 'event_date': '2026-12-17', 'event_time': '10:00 AM', 'price_npr': 4500, 'is_free': 0, 'has_certificate': 1, 'has_food': 1, 'topic': 'HACK', 'roles_open': 'volunteer,host', 'description': '36-hour team engineering sprint covering web, mobile, embedded systems, and rapid prototyping.'}, {'title': 'HackFest 2026 — Student Engineering Sprint', 'venue': 'Lumbini Technological University', 'city': 'Nepalgunj', 'event_date': '2026-12-24', 'event_time': '09:30 AM', 'price_npr': 2500, 'is_free': 0, 'has_certificate': 1, 'has_food': 1, 'topic': 'COMPUTER', 'roles_open': 'volunteer,speaker,host', 'description': 'Beginner-friendly student hackathon focused on practical software, automation, and real-world builds.'}, {'title': 'Codeavour 8.0 — AI & Robotics Showcase', 'venue': 'Patan Innovation Center', 'city': 'Lalitpur', 'event_date': '2027-01-09', 'event_time': '10:00 AM', 'price_npr': 1500, 'is_free': 0, 'has_certificate': 1, 'has_food': 0, 'topic': 'TECH', 'roles_open': 'volunteer,speaker', 'description': 'Student project showcase and mentorship day featuring AI, coding, and hardware/robotics builds.'}]

# DIVERSE_EVENTS_SEED_HELPER
DIVERSE_SAMPLE_EVENTS = [{'title': 'Kirtipur Systems & SQLite Workshop', 'venue': 'Pulchowk & Kirtipur Tech Commons', 'city': 'Kathmandu', 'event_date': '2026-12-10', 'event_time': '10:30 AM', 'price_npr': 0, 'is_free': 1, 'has_certificate': 1, 'has_food': 1, 'topic': 'COMPUTER', 'roles_open': 'volunteer,speaker,host', 'description': 'Hands-on session on relational databases, indexing, and backend APIs with lunch and e-certificates.'}, {'title': 'Patan Weekend Open-Source Hackathon', 'venue': 'Patan Innovation Hub', 'city': 'Lalitpur', 'event_date': '2026-12-12', 'event_time': '09:00 AM', 'price_npr': 0, 'is_free': 1, 'has_certificate': 1, 'has_food': 0, 'topic': 'HACK', 'roles_open': 'volunteer,host', 'description': 'Rapid student build sprint focused on civic tools, developer utilities, and team demos.'}, {'title': 'Kirtipur Campus Lightning Talks & Tea', 'venue': 'TU Engineering Block Hall', 'city': 'Kirtipur', 'event_date': '2026-12-14', 'event_time': '02:00 PM', 'price_npr': 0, 'is_free': 1, 'has_certificate': 0, 'has_food': 1, 'topic': 'TECH', 'roles_open': 'speaker,host', 'description': 'Short 10-minute student talks on Linux, compilers, and product design over snacks and chiya.'}, {'title': 'DevFest Nepal 2026 — AI & Cloud Track', 'venue': 'Kathmandu Valley Tech Hub', 'city': 'Kathmandu', 'event_date': '2026-12-18', 'event_time': '09:00 AM', 'price_npr': 800, 'is_free': 0, 'has_certificate': 1, 'has_food': 1, 'topic': 'TECH', 'roles_open': 'volunteer,speaker,host', 'description': 'Hands-on sessions, live demos, and builder networking across AI, cloud, and modern web engineering.'}, {'title': 'U-TEC Hackathon Gamma (36-Hr Build)', 'venue': 'United Technical College', 'city': 'Bharatpur', 'event_date': '2026-12-17', 'event_time': '10:00 AM', 'price_npr': 4500, 'is_free': 0, 'has_certificate': 1, 'has_food': 1, 'topic': 'HACK', 'roles_open': 'volunteer,host', 'description': '36-hour team engineering sprint covering web, mobile, embedded systems, and rapid prototyping.'}, {'title': 'HackFest 2026 — Student Engineering Sprint', 'venue': 'Lumbini Technological University', 'city': 'Nepalgunj', 'event_date': '2026-12-24', 'event_time': '09:30 AM', 'price_npr': 2500, 'is_free': 0, 'has_certificate': 1, 'has_food': 1, 'topic': 'COMPUTER', 'roles_open': 'volunteer,speaker,host', 'description': 'Beginner-friendly student hackathon focused on practical software, automation, and real-world builds.'}, {'title': 'Codeavour 8.0 — AI & Robotics Showcase', 'venue': 'Patan Innovation Center', 'city': 'Lalitpur', 'event_date': '2027-01-09', 'event_time': '10:00 AM', 'price_npr': 1500, 'is_free': 0, 'has_certificate': 1, 'has_food': 0, 'topic': 'TECH', 'roles_open': 'volunteer,speaker', 'description': 'Student project showcase and mentorship day featuring AI, coding, and hardware/robotics builds.'}, {'title': 'Pokhara Lakeside Code & Algorithms Meetup', 'venue': 'Lakeside Community Makerspace', 'city': 'Pokhara', 'event_date': '2026-12-20', 'event_time': '11:00 AM', 'price_npr': 0, 'is_free': 1, 'has_certificate': 0, 'has_food': 0, 'topic': 'COMPUTER', 'roles_open': 'volunteer,speaker,host', 'description': 'Peer problem-solving, graph/DP walkthroughs, and collaborative coding for engineering students.'}, {'title': 'Pokhara Cloud & Security CTF Jam', 'venue': 'Gandaki Tech Auditorium', 'city': 'Pokhara', 'event_date': '2027-01-04', 'event_time': '09:30 AM', 'price_npr': 1000, 'is_free': 0, 'has_certificate': 0, 'has_food': 1, 'topic': 'HACK', 'roles_open': 'speaker,host', 'description': 'Practical web security challenges, capture-the-flag labs, and afternoon refreshments.'}, {'title': 'Kathmandu AI Agents & Hack Night', 'venue': 'Thamel Builder Loft', 'city': 'Kathmandu', 'event_date': '2026-12-28', 'event_time': '04:00 PM', 'price_npr': 0, 'is_free': 1, 'has_certificate': 1, 'has_food': 1, 'topic': 'HACK', 'roles_open': 'volunteer,speaker', 'description': 'Evening build session creating practical Python and web automations with mentors and snacks.'}, {'title': 'Kirtipur Microprocessors & Embedded Lab', 'venue': 'Kirtipur Electronics & CS Lab', 'city': 'Kirtipur', 'event_date': '2027-01-12', 'event_time': '10:00 AM', 'price_npr': 600, 'is_free': 0, 'has_certificate': 1, 'has_food': 1, 'topic': 'COMPUTER', 'roles_open': 'volunteer,speaker,host', 'description': 'Assembly, bus architecture, and microcontroller lab session with certificates and meals.'}, {'title': 'Bharatpur Student Dev & Git Clinic', 'venue': 'Chitwan Tech Collective', 'city': 'Bharatpur', 'event_date': '2026-12-22', 'event_time': '01:00 PM', 'price_npr': 0, 'is_free': 1, 'has_certificate': 1, 'has_food': 0, 'topic': 'TECH', 'roles_open': 'volunteer,host', 'description': 'Hands-on Git workflows, pull request reviews, and portfolio building for first-time contributors.'}, {'title': 'Lalitpur Data & ML Study Circle', 'venue': 'Jawalakhel Study Lounge', 'city': 'Lalitpur', 'event_date': '2026-12-26', 'event_time': '02:30 PM', 'price_npr': 0, 'is_free': 1, 'has_certificate': 0, 'has_food': 1, 'topic': 'COMPUTER', 'roles_open': 'volunteer,speaker', 'description': 'Interactive session on probability, regression, and NumPy/Scikit-learn workflows with snacks.'}, {'title': 'Nepalgunj Rapid Product & Pitch Sprint', 'venue': 'Bheri Innovation Space', 'city': 'Nepalgunj', 'event_date': '2027-01-15', 'event_time': '10:30 AM', 'price_npr': 1200, 'is_free': 0, 'has_certificate': 1, 'has_food': 0, 'topic': 'HACK', 'roles_open': 'speaker,host', 'description': 'Full-day student prototyping and live demo sprint with certificates for participants and speakers.'}]
