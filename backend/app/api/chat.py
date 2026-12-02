from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from app.api.deps import AI
from app.auth.dependencies import DbSession, JournalUser
from app.schemas.chat import ChatRequest, ChatResponseOut
from app.services import chat_service

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponseOut)
async def chat(payload: ChatRequest, user: JournalUser, db: DbSession, ai: AI) -> dict:
    """RAG chatbot with input and output safety checks."""
    return await run_in_threadpool(chat_service.chat, db, user, ai, payload)
