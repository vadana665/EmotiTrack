from datetime import date

from fastapi import APIRouter, Query, status
from fastapi.concurrency import run_in_threadpool

from app.api.deps import AI
from app.auth.dependencies import CurrentUser, DbSession, JournalUser
from app.schemas.sharing import InsightsResponse, SharedInsightOut, ShareRequest
from app.services import analysis_service, insight_service

router = APIRouter(tags=["sharing"])


@router.get("/insights", response_model=InsightsResponse)
async def list_insight_candidates(
    user: JournalUser, db: DbSession, ai: AI,
    period_start: date | None = Query(None), period_end: date | None = Query(None),
) -> dict:
    """Preview insights the user could share. Nothing is shared by this call."""
    start, end = analysis_service.period_bounds(period_start, period_end)
    return await run_in_threadpool(insight_service.build_candidates, db, user, ai, start, end)


@router.post("/insights/share", response_model=SharedInsightOut, status_code=status.HTTP_201_CREATED)
async def share_insights(payload: ShareRequest, user: JournalUser, db: DbSession, ai: AI) -> SharedInsightOut:
    insight = await run_in_threadpool(insight_service.share, db, user, ai, payload)
    return insight_service.to_out(insight)


@router.get("/shared-insights", response_model=list[SharedInsightOut])
def list_shared_insights(user: CurrentUser, db: DbSession) -> list[SharedInsightOut]:
    """Therapists: insights shared with them. Users: insights they have shared."""
    return [insight_service.to_out(i) for i in insight_service.list_for(db, user)]


@router.get("/shared-insights/{insight_id}", response_model=SharedInsightOut)
def get_shared_insight(insight_id: int, user: CurrentUser, db: DbSession) -> SharedInsightOut:
    return insight_service.to_out(insight_service.get_visible(db, user, insight_id))


@router.post("/shared-insights/{insight_id}/revoke", response_model=SharedInsightOut)
def revoke_shared_insight(insight_id: int, user: JournalUser, db: DbSession) -> SharedInsightOut:
    return insight_service.to_out(insight_service.revoke(db, user, insight_id))
