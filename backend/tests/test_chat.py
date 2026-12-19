import re
import sqlite3
from pathlib import Path

import pytest

from app.ai.claude_client import AiApiError, AiTimeoutError
from tests.conftest import assert_error, signup_and_login

ISO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
CHECK_LOGS_SQL = Path(__file__).resolve().parents[2] / "scripts" / "check_logs.sql"


@pytest.fixture
def auth(client):
    return signup_and_login(client, "hong123")


def _insert_logs(db, user_id, n, prefix="q"):
    for i in range(1, n + 1):
        db.execute(
            "INSERT INTO chat_logs (user_id, question, answer, created_at) VALUES (?, ?, ?, ?)",
            (user_id, f"{prefix}{i}", f"a-{prefix}{i}", f"2026-12-19T08:{i:02d}:00Z"),
        )
    db.commit()


def _user_id(db, username):
    return db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]


# ---------- POST /api/chat: 정상 ----------

def test_chat_success(client, auth, fake_ai, db):
    res = client.post("/api/chat", json={"question": "  배포 방법 알려줘  "}, headers=auth)
    assert res.status_code == 200, res.text
    body = res.json()
    assert set(body) == {"chat_id", "question", "answer", "created_at"}
    assert body["question"] == "배포 방법 알려줘"  # 앞뒤 공백 제거
    assert body["answer"] == "답변: 배포 방법 알려줘"
    assert ISO_UTC.match(body["created_at"])

    row = db.execute("SELECT * FROM chat_logs WHERE id = ?", (body["chat_id"],)).fetchone()
    assert (row["user_id"], row["question"], row["answer"], row["created_at"]) == (
        _user_id(db, "hong123"), body["question"], body["answer"], body["created_at"],
    )
    assert fake_ai.calls == [([], "배포 방법 알려줘")]


def test_chat_requires_login(client, fake_ai):
    assert_error(client.post("/api/chat", json={"question": "hi"}), 401, "UNAUTHORIZED")
    assert fake_ai.calls == []


# ---------- 문맥 유지 ----------

def test_chat_passes_previous_turns_in_order(client, auth, fake_ai):
    client.post("/api/chat", json={"question": "배포 방법"}, headers=auth)
    client.post("/api/chat", json={"question": "도커는?"}, headers=auth)
    client.post("/api/chat", json={"question": "내가 방금 뭘 물어봤지?"}, headers=auth)

    history, question = fake_ai.calls[-1]
    assert question == "내가 방금 뭘 물어봤지?"
    assert [(t.question, t.answer) for t in history] == [
        ("배포 방법", "답변: 배포 방법"),
        ("도커는?", "답변: 도커는?"),
    ]


def test_chat_context_is_latest_n_turns_of_current_user_only(client, auth, fake_ai, db):
    signup_and_login(client, "other_user")
    _insert_logs(db, _user_id(db, "hong123"), 7, prefix="mine")
    _insert_logs(db, _user_id(db, "other_user"), 3, prefix="theirs")

    client.post("/api/chat", json={"question": "new"}, headers=auth)
    history, _ = fake_ai.calls[-1]
    # AI_CONTEXT_TURNS=5: 최근 5개를 시간순으로, 다른 사용자 대화는 제외
    assert [t.question for t in history] == ["mine3", "mine4", "mine5", "mine6", "mine7"]


# ---------- 입력 검증 ----------

@pytest.mark.parametrize(
    "payload",
    [
        {"question": ""},
        {"question": "   "},
        {"question": "\n\t "},
        {"question": "a" * 1001},
        {"question": "  " + "가" * 1001 + "  "},
        {"question": 123},
        {"question": None},
        {},
    ],
    ids=["empty", "spaces", "whitespace", "1001", "1001-after-strip", "int", "null", "missing"],
)
def test_chat_invalid_input(client, auth, fake_ai, db, payload):
    assert_error(client.post("/api/chat", json=payload, headers=auth), 400, "INVALID_INPUT")
    assert fake_ai.calls == []
    assert db.execute("SELECT COUNT(*) FROM chat_logs").fetchone()[0] == 0


def test_chat_accepts_exactly_1000_chars_after_strip(client, auth):
    res = client.post("/api/chat", json={"question": "  " + "가" * 1000 + "  "}, headers=auth)
    assert res.status_code == 200
    assert len(res.json()["question"]) == 1000


# ---------- AI 오류 ----------

def test_chat_ai_timeout_returns_504(client, auth, fake_ai, db, events):
    fake_ai.error = AiTimeoutError("APITimeoutError")
    res = client.post("/api/chat", json={"question": "hi"}, headers=auth)
    assert_error(res, 504, "AI_TIMEOUT")
    assert db.execute("SELECT COUNT(*) FROM chat_logs").fetchone()[0] == 0

    rid = res.headers["x-request-id"]
    assert events.events() == ["request_received", "ai_call_start", "ai_call_fail"]
    assert events.lines[-1] == f'ERROR ai_call_fail request_id={rid} error_code=AI_TIMEOUT detail="APITimeoutError"'


def test_chat_ai_api_error_returns_502(client, auth, fake_ai, db, events):
    fake_ai.error = AiApiError("InternalServerError status=500")
    res = client.post("/api/chat", json={"question": "hi"}, headers=auth)
    assert_error(res, 502, "AI_API_ERROR")
    assert db.execute("SELECT COUNT(*) FROM chat_logs").fetchone()[0] == 0
    assert "error_code=AI_API_ERROR" in events.lines[-1]


def test_chat_server_survives_ai_errors(client, auth, fake_ai):
    fake_ai.error = AiApiError("APIConnectionError")
    assert client.post("/api/chat", json={"question": "1"}, headers=auth).status_code == 502
    fake_ai.error = None
    assert client.post("/api/chat", json={"question": "2"}, headers=auth).status_code == 200
    assert client.get("/api/health").status_code == 200


# ---------- DB 저장 실패 ----------

def test_chat_db_save_error_returns_500(client, auth, monkeypatch, events):
    def broken_save(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr("app.routers.chat.save_chat", broken_save)
    res = client.post("/api/chat", json={"question": "hi"}, headers=auth)
    assert_error(res, 500, "DB_SAVE_ERROR")

    rid = res.headers["x-request-id"]
    assert events.events() == ["request_received", "ai_call_start", "ai_call_success", "db_save_fail"]
    assert events.lines[-1].startswith("ERROR db_save_fail user_id=")
    assert events.lines[-1].endswith(f'request_id={rid} detail="sqlite3.OperationalError"')


# ---------- 로깅 (CONTRACT.md 6장) ----------

def test_chat_success_logs_four_events_with_same_request_id(client, auth, events, db):
    res = client.post("/api/chat", json={"question": "hi"}, headers=auth)
    rid = res.headers["x-request-id"]
    uid = _user_id(db, "hong123")
    chat_id = res.json()["chat_id"]

    assert re.fullmatch(r"req_[0-9a-f]{12}", rid)
    lines = events.lines
    assert lines[0] == f"INFO request_received user_id={uid} path=/api/chat request_id={rid}"
    assert lines[1] == f"INFO ai_call_start user_id={uid} request_id={rid} context_turns=0"
    assert re.fullmatch(rf"INFO ai_call_success request_id={rid} latency_ms=\d+", lines[2])
    assert lines[3] == f"INFO db_save_success user_id={uid} request_id={rid} chat_id={chat_id}"


def test_request_ids_are_unique(client, auth):
    ids = {client.post("/api/chat", json={"question": str(i)}, headers=auth).headers["x-request-id"] for i in range(5)}
    assert len(ids) == 5


# ---------- GET /api/me/chats ----------

def test_my_chats_returns_only_own_logs(client, auth, db):
    other = signup_and_login(client, "other_user")
    for q in ("내 질문1", "내 질문2", "내 질문3"):
        client.post("/api/chat", json={"question": q}, headers=auth)
    for q in ("남의 질문1", "남의 질문2"):
        client.post("/api/chat", json={"question": q}, headers=other)

    body = client.get("/api/me/chats", headers=auth).json()
    assert body["total"] == 3
    assert [i["question"] for i in body["items"]] == ["내 질문3", "내 질문2", "내 질문1"]  # 최신순
    assert set(body["items"][0]) == {"chat_id", "question", "answer", "created_at"}

    other_body = client.get("/api/me/chats", headers=other).json()
    assert other_body["total"] == 2
    assert all(i["question"].startswith("남의") for i in other_body["items"])


def test_my_chats_pagination(client, auth, db):
    _insert_logs(db, _user_id(db, "hong123"), 25)
    first = client.get("/api/me/chats", headers=auth).json()  # 기본 limit=20, offset=0
    assert first["total"] == 25 and len(first["items"]) == 20
    assert first["items"][0]["question"] == "q25"

    page = client.get("/api/me/chats?limit=10&offset=20", headers=auth).json()
    assert page["total"] == 25
    assert [i["question"] for i in page["items"]] == ["q5", "q4", "q3", "q2", "q1"]


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "limit=abc", "offset=-1"])
def test_my_chats_invalid_query(client, auth, query):
    assert_error(client.get(f"/api/me/chats?{query}", headers=auth), 400, "INVALID_INPUT")


def test_my_chats_requires_login(client):
    assert_error(client.get("/api/me/chats"), 401, "UNAUTHORIZED")


# ---------- scripts/check_logs.sql ----------

def test_check_logs_sql(client, db):
    signup_and_login(client, "hong123")
    signup_and_login(client, "other_user")
    _insert_logs(db, _user_id(db, "hong123"), 15, prefix="h")
    _insert_logs(db, _user_id(db, "other_user"), 10, prefix="o")

    cur = db.execute(CHECK_LOGS_SQL.read_text(encoding="utf-8"))
    rows = cur.fetchall()
    assert [d[0] for d in cur.description] == ["chat_id", "username", "question", "answer", "created_at"]
    assert len(rows) == 20
    created = [r["created_at"] for r in rows]
    assert created == sorted(created, reverse=True)
    assert {r["username"] for r in rows} == {"hong123", "other_user"}
