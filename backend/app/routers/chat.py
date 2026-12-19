"""POST /api/chat (CONTRACT.md 4.5, 6장 로깅)."""

import logging
import sqlite3
import time

from fastapi import APIRouter, Depends, Request

from app.ai.claude_client import AiApiError, AiTimeoutError, ClaudeClient, get_ai_client
from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user
from app.errors import AppError, ErrorCode
from app.logging_config import log_event
from app.schemas.auth import UserInfo
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import fetch_recent_turns, save_chat

router = APIRouter(tags=["chat"])

MSG_AI_TIMEOUT = "현재 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요."
MSG_AI_API_ERROR = "AI 서비스와 통신 중 문제가 발생했어요. 잠시 후 다시 시도해 주세요."
MSG_DB_SAVE_ERROR = "대화 기록을 저장하지 못했어요. 잠시 후 다시 시도해 주세요."


@router.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    request: Request,
    current_user: UserInfo = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
    ai: ClaudeClient = Depends(get_ai_client),
) -> ChatResponse:
    request_id = request.state.request_id
    user_id = current_user.user_id
    log_event("request_received", user_id=user_id, path=request.url.path, request_id=request_id)

    # 1) 문맥: 최근 AI_CONTEXT_TURNS 개 대화를 시간순으로
    history = fetch_recent_turns(db, user_id, get_settings().AI_CONTEXT_TURNS)

    # 2) AI 호출
    log_event("ai_call_start", user_id=user_id, request_id=request_id, context_turns=len(history))
    started = time.perf_counter()
    try:
        answer = ai.generate(history, body.question)
    except AiTimeoutError as e:
        log_event("ai_call_fail", logging.ERROR, request_id=request_id, error_code=ErrorCode.AI_TIMEOUT, detail=e.detail)
        raise AppError(504, ErrorCode.AI_TIMEOUT, MSG_AI_TIMEOUT)
    except AiApiError as e:
        log_event("ai_call_fail", logging.ERROR, request_id=request_id, error_code=ErrorCode.AI_API_ERROR, detail=e.detail)
        raise AppError(502, ErrorCode.AI_API_ERROR, MSG_AI_API_ERROR)
    log_event("ai_call_success", request_id=request_id, latency_ms=round((time.perf_counter() - started) * 1000))

    # 3) DB 저장
    try:
        saved = save_chat(db, user_id, body.question, answer)
    except sqlite3.Error as e:
        log_event(
            "db_save_fail",
            logging.ERROR,
            user_id=user_id,
            request_id=request_id,
            detail=f"{type(e).__module__}.{type(e).__name__}",
        )
        raise AppError(500, ErrorCode.DB_SAVE_ERROR, MSG_DB_SAVE_ERROR)
    log_event("db_save_success", user_id=user_id, request_id=request_id, chat_id=saved.chat_id)

    return ChatResponse(
        chat_id=saved.chat_id, question=saved.question, answer=saved.answer, created_at=saved.created_at
    )
