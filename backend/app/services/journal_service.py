"""Journal CRUD with ownership enforcement."""

from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import JournalEntry, TriggerCluster, User
from app.utils.exceptions import NotFoundError

logger = logging.getLogger(__name__)


def create_entry(db: Session, user: User, content: str, title: str | None = None) -> JournalEntry:
    entry = JournalEntry(user_id=user.id, content=content, title=title)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    logger.info("Journal entry %d created for user %d (%d chars)", entry.id, user.id, len(content))
    return entry


def list_entries(db: Session, user: User, limit: int = 50, offset: int = 0) -> tuple[list[JournalEntry], int]:
    base = select(JournalEntry).where(JournalEntry.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    entries = db.scalars(
        base.options(selectinload(JournalEntry.analysis))
        .order_by(JournalEntry.created_at.desc(), JournalEntry.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(entries), int(total)


def get_owned_entry(db: Session, user: User, entry_id: int) -> JournalEntry:
    """Return the entry if it belongs to the user.

    Missing and not-owned entries both return 404 so the API does not reveal
    whether another user's entry exists.
    """
    entry = db.scalar(
        select(JournalEntry)
        .options(selectinload(JournalEntry.analysis))
        .where(JournalEntry.id == entry_id, JournalEntry.user_id == user.id)
    )
    if entry is None:
        raise NotFoundError("Journal entry not found.")
    return entry


def delete_entry(db: Session, user: User, entry_id: int) -> None:
    entry = get_owned_entry(db, user, entry_id)
    db.delete(entry)
    # Remove the entry from stored theme clusters; drop clusters that no longer recur.
    for cluster in db.scalars(select(TriggerCluster).where(TriggerCluster.user_id == user.id)).all():
        if entry_id in (cluster.entry_ids or []):
            remaining = [i for i in cluster.entry_ids if i != entry_id]
            if len(remaining) < 2:
                db.delete(cluster)
            else:
                cluster.entry_ids = remaining
                cluster.frequency = len(remaining)
    db.commit()
    logger.info("Journal entry %d deleted by user %d", entry_id, user.id)
