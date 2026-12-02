"""EmotiTrack FastAPI application entry point.

Run from the ``backend`` directory::

    uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from app.api import analysis, auth, chat, health, journal, sharing
from app.config import get_settings
from app.database.session import init_db
from app.services.ai_container import get_ai_services
from app.utils.exceptions import register_exception_handlers
from app.utils.logging import RequestLoggingMiddleware, setup_logging

logger = logging.getLogger("emotitrack")

DESCRIPTION = """
AI-assisted journaling and emotional trend analysis.

**Not a diagnostic tool.** Emotion labels, themes and chatbot answers are AI
outputs that may be incorrect and are informational only. Results produced in
demo mode are labelled `is_demo` / `mode: demo`.

Authenticate with `POST /auth/login`, then click **Authorize** and paste the `access_token`.
"""


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    setup_logging(settings.LOG_LEVEL)
    logger.info("Starting %s (environment=%s, demo_mode=%s)", settings.APP_NAME, settings.ENVIRONMENT, settings.DEMO_MODE)
    init_db()
    if settings.PRELOAD_MODELS:
        await run_in_threadpool(get_ai_services)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.APP_NAME, version="1.0.0", description=DESCRIPTION, lifespan=lifespan)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_exception_handlers(app)
    for router in (health.router, auth.router, journal.router, analysis.router, chat.router, sharing.router):
        app.include_router(router)
    return app


app = create_app()
