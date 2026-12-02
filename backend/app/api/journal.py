from fastapi import APIRouter, Query, status
from fastapi.concurrency import run_in_threadpool

from app.api.deps import AI
from app.auth.dependencies import DbSession, JournalUser
from app.schemas.journal import JournalCreate, JournalList, JournalOut
from app.services import analysis_service, journal_service

router = APIRouter(prefix="/journal", tags=["journal"])


@router.post("", response_model=JournalOut, status_code=status.HTTP_201_CREATED)
async def create_journal_entry(payload: JournalCreate, user: JournalUser, db: DbSession, ai: AI) -> JournalOut:
    entry = await run_in_threadpool(journal_service.create_entry, db, user, payload.content, payload.title)
    if payload.analyze:
        await run_in_threadpool(analysis_service.classify_entry, db, entry, ai)
    return JournalOut.model_validate(entry)


@router.get("", response_model=JournalList)
def list_journal_entries(
    user: JournalUser, db: DbSession, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)
) -> JournalList:
    entries, total = journal_service.list_entries(db, user, limit, offset)
    return JournalList(items=[JournalOut.model_validate(e) for e in entries], total=total)


@router.get("/{entry_id}", response_model=JournalOut)
def get_journal_entry(entry_id: int, user: JournalUser, db: DbSession) -> JournalOut:
    return JournalOut.model_validate(journal_service.get_owned_entry(db, user, entry_id))


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_journal_entry(entry_id: int, user: JournalUser, db: DbSession) -> None:
    journal_service.delete_entry(db, user, entry_id)
