"""Demo data for a brand-new database (only runs when ``events`` is empty)."""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone


def seed_events(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] > 0:
        return
    today = date.today()
    now_iso = datetime.now(timezone.utc).isoformat()
    # Dates are relative to "today" so a fresh install always shows upcoming events.
    rows = [
        (
            "Kathmandu Valley Dev Sprint",
            "Hands-on build sprint with lightning talks, peer code reviews, and mentor booths.",
            "Patan Tech Hub",
            "Lalitpur",
            "Jhamsikhel, Lalitpur",
            "https://maps.google.com/?q=Patan+Tech+Hub+Jhamsikhel+Lalitpur",
            (today + timedelta(days=12)).isoformat(),
            "10:00",
            "16:00",
            "ACIT Community",
            0,
            "volunteer, speaker, participate",
            "WEB, PYTHON, REACT",
            now_iso,
        ),
        (
            "Open Hardware & Microprocessor Expo",
            "Live hardware demos, embedded lab showcases, and student project walkthroughs.",
            "Acme Engineering Hall",
            "Kathmandu",
            "Sitapaila, Kathmandu",
            "https://maps.google.com/?q=Acme+Engineering+Hall+Sitapaila+Kathmandu",
            (today + timedelta(days=30)).isoformat(),
            "11:00",
            "17:00",
            "Acme Tech Club",
            300,
            "volunteer, speaker, host, participate",
            "HARDWARE, IOT, ENGINEERING",
            now_iso,
        ),
    ]
    conn.executemany(
        """INSERT INTO events (title, description, venue, city, address, maps_url,
                               event_date, start_time, end_time, organizer, price,
                               roles, topics, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )
