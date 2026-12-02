from fastapi import APIRouter, Query
from fastapi.concurrency import run_in_threadpool

from app.api.deps import AI
from app.auth.dependencies import DbSession, JournalUser
from app.schemas.analysis import (
    AnalyzeRequest,
    AnalyzeResponse,
    EmotionRequest,
    EmotionResponse,
    TriggerClusterOut,
    TriggerResponse,
)
from app.services import analysis_service, journal_service
from triggers.detector import THEME_DESCRIPTION

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/emotion", response_model=EmotionResponse)
async def analyze_emotion(payload: EmotionRequest, user: JournalUser, db: DbSession, ai: AI) -> EmotionResponse:
    """Classify raw text (not stored) or an owned journal entry (result stored)."""
    if payload.journal_entry_id is not None:
        entry = journal_service.get_owned_entry(db, user, payload.journal_entry_id)
        prediction, _ = await run_in_threadpool(analysis_service.classify_entry, db, entry, ai)
        return EmotionResponse(journal_entry_id=entry.id, emotion=prediction.to_dict())
    prediction = await run_in_threadpool(ai.classifier.classify, payload.text or "")
    return EmotionResponse(emotion=prediction.to_dict())


@router.post("/trigger", response_model=TriggerResponse)
async def detect_triggers(user: JournalUser, db: DbSession, ai: AI) -> TriggerResponse:
    """Re-cluster the user's entries into recurring text themes / potential triggers."""
    result = await run_in_threadpool(analysis_service.detect_triggers, db, user, ai)
    return TriggerResponse(**result.to_dict())


@router.get("/triggers", response_model=list[TriggerClusterOut])
def list_triggers(user: JournalUser, db: DbSession) -> list[TriggerClusterOut]:
    """Most recently computed themes (run POST /analysis/trigger to refresh)."""
    return [
        TriggerClusterOut(trigger=c.label, keywords=c.keywords, frequency=c.frequency, entry_ids=c.entry_ids,
                          associated_emotions=c.associated_emotions, cohesion=c.cohesion, description=THEME_DESCRIPTION)
        for c in analysis_service.stored_themes(db, user)
    ]


@router.get("/trends")
def get_trends(user: JournalUser, db: DbSession, days: int = Query(30, ge=1, le=365)) -> dict:
    return {"success": True, **analysis_service.trends(db, user, days)}


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze(payload: AnalyzeRequest, user: JournalUser, db: DbSession, ai: AI) -> dict:
    """Full pipeline: validation -> emotion -> themes -> trends -> RAG -> summary."""
    return await run_in_threadpool(
        analysis_service.analyze, db, user, ai, payload.text, payload.journal_entry_id, payload.save, payload.title
    )
