"""API tests. Run from backend/:  pip install pytest httpx && pytest -q"""
import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

GOOD_EVENT = {
    "title": "Robotics Night",
    "description": "Demos",
    "venue": "Lab 3",
    "city": "Kirtipur",
    "address": "Campus Rd",
    "maps_url": "https://maps.google.com/?q=Kirtipur",
    "event_date": "2027-02-01",
    "start_time": "10:00",
    "end_time": "12:00",
    "price": 0,
    "roles": "Volunteer, speaker",
    "topics": "robotics, tech",
}


def new_client():
    """Fresh temp DB + fresh app state for every test."""
    os.environ["SHOWUP_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
    os.environ["SHOWUP_SECRET"] = "test-secret"
    os.environ["GOOGLE_CLIENT_ID"] = "client-123"
    import database
    import main

    database.init_db()
    main._login_failures.clear()
    return TestClient(main.app), main


def signup(c, email, role="explorer", username=None):
    r = c.post("/api/auth/register", json={"email": email, "password": "secret1", "role": role,
                                           "username": username or email.split("@")[0]})
    assert r.status_code == 200, r.json()
    d = r.json()
    return d["user"], {"Authorization": f"Bearer {d['token']}"}


def test_register_login_me():
    c, _ = new_client()
    user, h = signup(c, "a@x.com", "host", "Alice Doe")
    assert user["username"] == "alice_doe" and user["is_admin"] is True and user["role"] == "host"
    assert c.post("/api/auth/register", json={"email": "A@x.com", "password": "secret1"}).status_code == 409
    assert c.post("/api/auth/register", json={"email": "bad", "password": "secret1"}).status_code == 400
    assert c.post("/api/auth/register", json={"email": "b@x.com", "password": "123"}).status_code == 400
    r = c.post("/api/auth/login", json={"identifier": "@Alice_Doe", "password": "secret1"})
    assert r.status_code == 200 and r.json()["token"]
    assert c.post("/api/auth/login", json={"identifier": "a@x.com", "password": "nope"}).status_code == 401
    assert c.get("/api/auth/me", headers=h).json()["user"]["email"] == "a@x.com"
    assert c.get("/api/auth/me").status_code == 401
    assert c.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    user2, _ = signup(c, "b@x.com")
    assert user2["is_admin"] is False and user2["role"] == "explorer"


def test_login_throttle():
    c, main = new_client()
    signup(c, "a@x.com")
    for _ in range(main._FAIL_LIMIT):
        assert c.post("/api/auth/login", json={"identifier": "a@x.com", "password": "bad"}).status_code == 401
    assert c.post("/api/auth/login", json={"identifier": "a@x.com", "password": "secret1"}).status_code == 429


def test_event_permissions_and_validation():
    c, _ = new_client()
    _, admin = signup(c, "admin@x.com")           # first user = admin
    _, host = signup(c, "host@x.com", "host")
    _, host2 = signup(c, "host2@x.com", "host")
    _, explorer = signup(c, "ex@x.com")

    assert c.post("/api/events", json=GOOD_EVENT).status_code == 401
    assert c.post("/api/events", json=GOOD_EVENT, headers=explorer).status_code == 403
    for bad in ({"maps_url": "javascript:alert(1)"}, {"maps_url": ""}, {"title": ""},
                {"event_date": "tomorrow"}, {"start_time": "25:99"}, {"price": "abc"}, {"price": -5}):
        assert c.post("/api/events", json={**GOOD_EVENT, **bad}, headers=host).status_code == 400, bad

    r = c.post("/api/events", json=GOOD_EVENT, headers=host)
    assert r.status_code == 200
    ev = r.json()
    assert ev["can_edit"] is True and ev["organizer"] == "host" and ev["roles"] == "volunteer, speaker"
    assert ev["topics"] == "ROBOTICS, TECH" and "owner_email" not in ev

    listing = c.get("/api/events").json()
    mine = next(e for e in listing if e["id"] == ev["id"])
    assert mine["can_edit"] is False and "owner_email" not in mine and "contact" not in mine
    assert next(e for e in c.get("/api/events", headers=host).json() if e["id"] == ev["id"])["can_edit"] is True

    url = f"/api/events/{ev['id']}"
    assert c.put(url, json={"title": "Hax"}, headers=host2).status_code == 403
    assert c.put(url, json={"title": "Hax"}, headers=explorer).status_code == 403
    assert c.delete(url, headers=host2).status_code == 403
    r = c.put(url, json={"title": "Renamed", "price": "150"}, headers=host)
    assert r.json()["title"] == "Renamed" and r.json()["price"] == 150
    assert c.put(url, json={"maps_url": "ftp://x"}, headers=host).status_code == 400
    assert c.put("/api/events/9999", json={"title": "x"}, headers=admin).status_code == 404

    # history is private to the actor (admin sees all)
    assert [h["action"] for h in c.get("/api/history", headers=host).json()] == ["updated", "published"]
    assert c.get("/api/history", headers=host2).json() == []
    assert c.get("/api/history", headers=explorer).status_code == 403
    assert len(c.get("/api/history", headers=admin).json()) >= 2

    assert c.delete(url, headers=admin).json()["deleted"] is True      # admin override
    assert all(e["id"] != ev["id"] for e in c.get("/api/events").json())


def test_claims():
    c, _ = new_client()
    signup(c, "admin@x.com")  # first account is admin; keep it out of the way
    _, host = signup(c, "host@x.com", "host")
    _, ex = signup(c, "ex@x.com")
    ev = c.post("/api/events", json=GOOD_EVENT, headers=host).json()
    claim = {"event_id": ev["id"], "role_name": "Speaker", "user_email": "spoof@evil.com"}
    assert c.post("/api/roles/claim", json=claim).status_code == 401
    r = c.post("/api/roles/claim", json=claim, headers=ex)
    assert r.status_code == 200 and r.json()["user_email"] == "ex@x.com"      # email comes from token
    assert c.post("/api/roles/claim", json=claim, headers=ex).status_code == 409   # no duplicates
    assert c.post("/api/roles/claim", json={**claim, "role_name": "dj"}, headers=ex).status_code == 400
    assert c.post("/api/roles/claim", json={**claim, "event_id": 999}, headers=ex).status_code == 404
    assert len(c.get("/api/roles/claims", headers=ex).json()) == 1
    assert c.get("/api/roles/claims", headers=host).json() == []
    # deleting the event removes its claims instead of erroring
    assert c.delete(f"/api/events/{ev['id']}", headers=host).status_code == 200
    assert c.get("/api/roles/claims", headers=ex).json() == []


def test_profile_alerts_are_per_user_and_dispatch():
    c, main = new_client()
    signup(c, "admin@x.com")
    _, host = signup(c, "host@x.com", "host")
    _, a = signup(c, "a@x.com", username="alice")
    _, b = signup(c, "b@x.com", username="bob")

    rules = [{"topic": "tech", "area": "Kirtipur", "enabled": True}, {"topic": "", "area": "", "enabled": True}]
    r = c.post("/api/profile-alerts", headers=a, json={
        "profile": {"username": "Alice2", "email": "alerts@x.com", "interests": "AI", "language": "ne"},
        "alerts": rules})
    d = r.json()
    assert r.status_code == 200 and d["user"]["username"] == "alice2"
    assert d["profile"]["email"] == "alerts@x.com" and d["profile"]["language"] == "ne"
    assert [x["topic"] for x in d["alerts"]] == ["tech"]

    # Bob saving must NOT wipe Alice's rules (the old singleton bug)
    c.post("/api/profile-alerts", headers=b, json={"profile": {}, "alerts": []})
    assert len(c.get("/api/profile-alerts", headers=a).json()["alerts"]) == 1
    assert c.get("/api/profile-alerts").status_code == 401
    assert c.post("/api/profile-alerts", headers=b, json={"profile": {"username": "alice2"}, "alerts": []}).status_code == 409
    assert c.post("/api/profile-alerts", headers=b, json={"profile": {"pfp_url": "javascript:x"}, "alerts": []}).status_code == 400
    assert c.post("/api/profile-alerts", headers=b, json={"profile": {"email": "nope"}, "alerts": []}).status_code == 400

    c.post("/api/events", json=GOOD_EVENT, headers=host)       # topics include TECH + Kirtipur -> match
    logs = c.get("/api/profile-alerts", headers=a).json()["notifications"]
    assert len(logs) == 1 and logs[0]["recipient_email"] == "alerts@x.com"
    assert logs[0]["delivery_status"] == "logged_no_smtp"
    assert c.get("/api/profile-alerts", headers=b).json()["notifications"] == []


def test_alert_matching_is_not_substring():
    _, main = new_client()
    ev = {"topics": "MAIL, TRAINING", "title": "Hello", "description": "", "city": "Kirtipur"}
    assert main.alert_matches("AI", "", ev) is False       # "AI" inside "MAIL" must not match
    assert main.alert_matches("mail", "kirti", ev) is True
    assert main.alert_matches("", "pokhara", ev) is False


def test_google_login_fails_closed_and_checks_audience():
    c, main = new_client()
    assert c.post("/api/auth/google", json={}).status_code == 400
    os.environ["GOOGLE_CLIENT_ID"] = ""
    assert c.post("/api/auth/google", json={"access_token": "t"}).status_code == 503
    os.environ["GOOGLE_CLIENT_ID"] = "client-123"

    calls = {}

    def fake(url, headers=None):
        calls[url.split("?")[0]] = 1
        if "tokeninfo" in url:
            return {"aud": calls.get("aud", "other-app"), "email": "g@x.com", "email_verified": "true", "sub": "S1"}
        return {"name": "Gee Whiz", "picture": "https://pic/x.png", "email": "g@x.com", "sub": "S1"}

    main._http_json = fake
    r = c.post("/api/auth/google", json={"access_token": "t", "role": "host"})
    assert r.status_code == 401 and "different app" in r.json()["detail"]    # token for another app
    calls["aud"] = "client-123"
    r = c.post("/api/auth/google", json={"access_token": "t", "role": "host"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "host" and r.json()["token"]
    again = c.post("/api/auth/google", json={"access_token": "t", "role": "explorer"}).json()
    assert again["user"]["id"] == r.json()["user"]["id"] and again["user"]["role"] == "host"   # no duplicate / role kept


def test_legacy_database_migrates():
    legacy = os.environ.get("SHOWUP_LEGACY_DB")
    if not legacy or not os.path.exists(legacy):
        return  # optional: point SHOWUP_LEGACY_DB at the v0 showup.db to run this
    import shutil
    d = tempfile.mkdtemp()
    shutil.copy(legacy, os.path.join(d, "showup.db"))
    os.environ["SHOWUP_DB"] = os.path.join(d, "showup.db")
    import database
    database.init_db()
    database.init_db()
    conn = sqlite3.connect(os.environ["SHOWUP_DB"])
    assert conn.execute("select count(*) from users").fetchone()[0] >= 1
    assert os.path.exists(os.path.join(d, "showup.db.bak-legacy"))
    dupes = conn.execute("select count(*) from (select 1 from role_claims group by event_id, lower(user_email), role_name having count(*)>1)").fetchone()[0]
    assert dupes == 0
