from fastapi import APIRouter
from sqlalchemy import text

from app.config import get_settings
from app.database.session import get_engine
from app.services.ai_container import peek_ai_services

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """Liveness plus dependency status. Never exposes secrets; does not load models."""
    settings = get_settings()
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        database = "ok"
    except Exception:  # noqa: BLE001
        database = "unavailable"
    services = peek_ai_services()
    return {
        "status": "healthy" if database == "ok" else "degraded",
        "service": settings.APP_NAME,
        "demo_mode": settings.DEMO_MODE,
        "dependencies": {"database": database, "ai": services.status() if services else "not_loaded_yet"},
    }
