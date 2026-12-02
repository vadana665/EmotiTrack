"""Seed the database with clearly labelled DEMO DATA.

    cd backend
    python -m scripts.seed_demo

Creates a demo journaling user and a demo therapist (credentials below, override
with DEMO_USER_PASSWORD / DEMO_THERAPIST_PASSWORD), then inserts synthetic
entries spread over the last month and runs the analysis pipeline on them.
The entries are fictional and do not describe any real person.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import timedelta

from sqlalchemy import select

import app  # noqa: F401 - sets up sys.path
from app import PROJECT_ROOT
from app.auth.security import hash_password
from app.database.session import get_session_factory, init_db
from app.models import JournalEntry, User
from app.services import analysis_service
from app.services.ai_container import get_ai_services
from app.utils.time import utcnow

logger = logging.getLogger("seed_demo")

DEMO_USER = ("demo_user", "demo_user@example.com", os.getenv("DEMO_USER_PASSWORD", "DemoPass123"))
DEMO_THERAPIST = ("demo_therapist", "demo_therapist@example.com", os.getenv("DEMO_THERAPIST_PASSWORD", "DemoPass123"))


def _get_or_create(db, username: str, email: str, password: str, role: str) -> User:  # type: ignore[no-untyped-def]
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        user = User(username=username, email=email, password_hash=hash_password(password), role=role)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    init_db()
    ai = get_ai_services()
    data = json.loads((PROJECT_ROOT / "data" / "demo" / "demo_journal_entries.json").read_text(encoding="utf-8"))
    db = get_session_factory()()
    try:
        user = _get_or_create(db, *DEMO_USER, role="user")
        _get_or_create(db, *DEMO_THERAPIST, role="therapist")
        if db.scalar(select(JournalEntry.id).where(JournalEntry.user_id == user.id)) is not None:
            print("Demo user already has entries; skipping.")
            return
        now = utcnow()
        for item in data["entries"]:
            entry = JournalEntry(user_id=user.id, title="DEMO DATA", content=item["content"],
                                 created_at=now - timedelta(days=item["days_ago"], hours=2))
            db.add(entry)
            db.commit()
            db.refresh(entry)
            analysis_service.classify_entry(db, entry, ai)
        result = analysis_service.detect_triggers(db, user, ai)
        print(f"Seeded {len(data['entries'])} DEMO DATA entries and {len(result.clusters)} recurring themes.")
        print(f"Log in as '{DEMO_USER[0]}' or '{DEMO_THERAPIST[0]}' with password '{DEMO_USER[2]}' (demo only).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
