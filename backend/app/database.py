"""SQLite 연결 및 스키마 초기화 (CONTRACT.md 3장)."""

import sqlite3
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    question   TEXT    NOT NULL,
    answer     TEXT    NOT NULL,
    created_at TEXT    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE INDEX IF NOT EXISTS idx_chat_logs_user_created
    ON chat_logs (user_id, created_at);
"""


def utc_now_iso() -> str:
    """ISO 8601 UTC 문자열 (예: 2026-12-19T08:00:00Z)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or get_settings().sqlite_path
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    # FastAPI는 의존성과 엔드포인트를 서로 다른 스레드에서 실행할 수 있으므로
    # check_same_thread=False 로 연다 (커넥션은 요청 단위로만 사용, 공유하지 않음).
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str | None = None) -> None:
    """users, chat_logs 테이블이 없으면 생성한다 (멱등)."""
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


def get_db() -> Iterator[sqlite3.Connection]:
    """요청 단위 DB 커넥션 의존성."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
