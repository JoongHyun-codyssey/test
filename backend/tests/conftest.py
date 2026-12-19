import os
import sqlite3

import pytest

# 앱 모듈 import 전에 테스트용 환경 변수를 주입한다 (.env 값보다 우선).
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"
os.environ["JWT_EXPIRE_MINUTES"] = "60"
os.environ["CORS_ORIGINS"] = "http://localhost:5173,http://localhost:3000"

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    get_settings.cache_clear()
    yield path
    get_settings.cache_clear()


@pytest.fixture
def client(db_path):
    with TestClient(create_app()) as c:  # lifespan 실행 -> init_db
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
