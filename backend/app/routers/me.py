"""GET /api/me/chats (CONTRACT.md 4.6)."""

import sqlite3

from fastapi import APIRouter, Depends, Query

from app.database import get_db
from app.deps import get_current_user
from app.schemas.auth import UserInfo
from app.schemas.chat import ChatItem, ChatListResponse
from app.services.chat_service import list_chats

router = APIRouter(prefix="/me", tags=["me"])

CHATS_MAX_LIMIT = 100


@router.get("/chats", response_model=ChatListResponse)
def my_chats(
    limit: int = Query(20, ge=1, le=CHATS_MAX_LIMIT),
    offset: int = Query(0, ge=0),
    current_user: UserInfo = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
) -> ChatListResponse:
    # current_user 의 user_id 로만 조회하므로 다른 사용자의 로그는 절대 포함되지 않는다.
    total, items = list_chats(db, current_user.user_id, limit, offset)
    return ChatListResponse(
        total=total,
        items=[ChatItem(chat_id=i.chat_id, question=i.question, answer=i.answer, created_at=i.created_at) for i in items],
    )
