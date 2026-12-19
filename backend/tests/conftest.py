import logging
import os
import sqlite3

import pytest

# 앱 모듈 import 전에 테스트용 환경 변수를 주입한다 (.env 값보다 우선).
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"
os.environ["JWT_EXPIRE_MINUTES"] = "60"
os.environ["CORS_ORIGINS"] = "http://localhost:5173,http://localhost:3000"
# 테스트는 실제 Claude API 를 호출하지 않는다 (get_ai_client 를 FakeAI 로 교체).
os.environ["AI_API_KEY"] = "test-ai-key"
os.environ["AI_MODEL"] = "claude-haiku-4-5"
os.environ["AI_TIMEOUT_SECONDS"] = "15"
os.environ["AI_CONTEXT_TURNS"] = "5"

from fastapi.testclient import TestClient  # noqa: E402

from app.ai.claude_client import get_ai_client  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402


class FakeAI:
    """ClaudeClient 대역. 호출 인자를 기록하고, error 가 설정되면 그 예외를 던진다."""

    def __init__(self):
        self.calls: list[tuple[list, str]] = []
        self.error: Exception | None = None

    def generate(self, history, question):
        self.calls.append((list(history), question))
        if self.error is not None:
            raise self.error
        return f"답변: {question}"


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    get_settings.cache_clear()
    yield path
    get_settings.cache_clear()


@pytest.fixture
def fake_ai():
    return FakeAI()


@pytest.fixture
def client(db_path, fake_ai):
    app = create_app()
    app.dependency_overrides[get_ai_client] = lambda: fake_ai
    with TestClient(app) as c:  # lifespan 실행 -> init_db
        yield c


@pytest.fixture
def db(db_path, client):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()


USER = {"username": "hong123", "password": "password1234"}


@pytest.fixture
def signed_up(client):
    res = client.post("/api/auth/signup", json=USER)
    assert res.status_code == 201
    return res.json()


@pytest.fixture
def token(client, signed_up):
    res = client.post("/api/auth/login", json=USER)
    assert res.status_code == 200
    return res.json()["access_token"]


def assert_error(res, status_code: int, error_code: str):
    assert res.status_code == status_code, res.text
    body = res.json()
    assert set(body) == {"error_code", "message"}
    assert body["error_code"] == error_code
    assert isinstance(body["message"], str) and body["message"]


def signup_and_login(client, username: str, password: str = "password1234") -> dict:
    """가입 + 로그인 후 Authorization 헤더를 반환한다."""
    assert client.post("/api/auth/signup", json={"username": username, "password": password}).status_code == 201
    token = client.post("/api/auth/login", json={"username": username, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class EventCollector(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record):
        self.records.append(record)

    @property
    def lines(self) -> list[str]:
        return [f"{r.levelname} {r.getMessage()}" for r in self.records]

    def events(self) -> list[str]:
        return [r.getMessage().split(" ", 1)[0] for r in self.records]


@pytest.fixture
def events():
    collector = EventCollector()
    logger = logging.getLogger("app.events")
    logger.addHandler(collector)
    yield collector
    logger.removeHandler(collector)
