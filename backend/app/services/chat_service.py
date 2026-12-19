"""chat_logs 조회/저장 (CONTRACT.md 3.2, 4.5, 4.6)."""

import sqlite3
from dataclasses import dataclass

from app.ai.claude_client import Turn
from app.database import utc_now_iso


@dataclass(frozen=True)
class ChatLog:
    chat_id: int
    question: str
    answer: str
    created_at: str


def fetch_recent_turns(db: sqlite3.Connection, user_id: int, limit: int) -> list[Turn]:
    """현재 사용자의 최근 `limit` 개 대화를 **오래된 것부터(시간순)** 반환한다."""
    if limit <= 0:
        return []
    rows = db.execute(
        """
        SELECT question, answer FROM chat_logs
        WHERE user_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT ?
        """,
        (user_id, limit),
    ).fetchall()
    return [Turn(question=r["question"], answer=r["answer"]) for r in reversed(rows)]


def save_chat(db: sqlite3.Connection, user_id: int, question: str, answer: str) -> ChatLog:
    """대화를 저장한다. 실패 시 sqlite3.Error 를 그대로 올린다 (호출 측에서 DB_SAVE_ERROR 처리)."""
    created_at = utc_now_iso()
    try:
        cur = db.execute(
            "INSERT INTO chat_logs (user_id, question, answer, created_at) VALUES (?, ?, ?, ?)",
            (user_id, question, answer, created_at),
        )
        db.commit()
    except sqlite3.Error:
        db.rollback()
        raise
    return ChatLog(chat_id=cur.lastrowid, question=question, answer=answer, created_at=created_at)


def list_chats(db: sqlite3.Connection, user_id: int, limit: int, offset: int) -> tuple[int, list[ChatLog]]:
    """본인 대화만 최신순으로 페이지 조회한다. (total, items)"""
    total = db.execute("SELECT COUNT(*) FROM chat_logs WHERE user_id = ?", (user_id,)).fetchone()[0]
    rows = db.execute(
        """
        SELECT id, question, answer, created_at FROM chat_logs
        WHERE user_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT ? OFFSET ?
        """,
        (user_id, limit, offset),
    ).fetchall()
    items = [ChatLog(chat_id=r["id"], question=r["question"], answer=r["answer"], created_at=r["created_at"]) for r in rows]
    return total, items
