import re
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import get_settings
from tests.conftest import USER, assert_error

ISO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


# ---------- signup ----------

def test_signup_success(client, db):
    res = client.post("/api/auth/signup", json=USER)
    assert res.status_code == 201
    body = res.json()
    assert set(body) == {"user_id", "username", "created_at"}
    assert body["username"] == USER["username"]
    assert isinstance(body["user_id"], int)
    assert ISO_UTC.match(body["created_at"])

    row = db.execute("SELECT * FROM users WHERE id = ?", (body["user_id"],)).fetchone()
    assert row["password_hash"] != USER["password"]
    assert row["password_hash"].startswith("$2")  # bcrypt


def test_signup_duplicate_username(client, signed_up):
    res = client.post("/api/auth/signup", json={"username": USER["username"], "password": "another-pass"})
    assert_error(res, 409, "USERNAME_EXISTS")


@pytest.mark.parametrize("username", ["abc", "a" * 30, "user_name_01"])
def test_signup_username_boundaries_ok(client, username):
    assert client.post("/api/auth/signup", json={"username": username, "password": "12345678"}).status_code == 201


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "ab", "password": "password1234"},  # 3자 미만
        {"username": "a" * 31, "password": "password1234"},  # 30자 초과
        {"username": "hong 123", "password": "password1234"},  # 공백
        {"username": " hong123", "password": "password1234"},  # 앞 공백
        {"username": "hong-123!", "password": "password1234"},  # 허용되지 않는 문자
        {"username": "hong123", "password": "1234567"},  # 8자 미만
        {"username": "hong123"},  # password 누락
        {"password": "password1234"},  # username 누락
        {"username": 12345, "password": "password1234"},  # 타입 오류
        {},
    ],
)
def test_signup_invalid_input(client, payload):
    assert_error(client.post("/api/auth/signup", json=payload), 400, "INVALID_INPUT")


def test_signup_malformed_json(client):
    res = client.post("/api/auth/signup", content="{not json", headers={"Content-Type": "application/json"})
    assert_error(res, 400, "INVALID_INPUT")


# ---------- login ----------

def test_login_success(client, signed_up):
    res = client.post("/api/auth/login", json=USER)
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["user"] == {"user_id": signed_up["user_id"], "username": USER["username"]}

    s = get_settings()
    payload = jwt.decode(body["access_token"], s.JWT_SECRET_KEY, algorithms=[s.JWT_ALGORITHM])
    assert payload["sub"] == str(signed_up["user_id"])
    assert "exp" in payload


@pytest.mark.parametrize(
    "payload",
    [
        {"username": USER["username"], "password": "wrong-password"},
        {"username": "nobody", "password": USER["password"]},
    ],
)
def test_login_failure_is_401(client, signed_up, payload):
    res = client.post("/api/auth/login", json=payload)
    assert_error(res, 401, "UNAUTHORIZED")


def test_login_failure_messages_do_not_leak_existence(client, signed_up):
    wrong_pw = client.post("/api/auth/login", json={"username": USER["username"], "password": "x" * 8})
    no_user = client.post("/api/auth/login", json={"username": "nobody", "password": "x" * 8})
    assert wrong_pw.json() == no_user.json()


def test_login_missing_field(client):
    assert_error(client.post("/api/auth/login", json={"username": "hong123"}), 400, "INVALID_INPUT")


# ---------- me ----------

def test_me_success(client, signed_up, token):
    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json() == {"user_id": signed_up["user_id"], "username": USER["username"]}


def _token(user_id, *, secret=None, exp_delta=timedelta(minutes=5)):
    s = get_settings()
    payload = {"sub": str(user_id), "exp": datetime.now(timezone.utc) + exp_delta}
    return jwt.encode(payload, secret or s.JWT_SECRET_KEY, algorithm=s.JWT_ALGORITHM)


def test_me_without_token(client):
    res = client.get("/api/auth/me")
    assert_error(res, 401, "UNAUTHORIZED")
    assert res.headers.get("www-authenticate") == "Bearer"


@pytest.mark.parametrize(
    "make_header",
    [
        lambda uid: "Bearer not-a-jwt",
        lambda uid: "Basic dXNlcjpwYXNz",
        lambda uid: "Bearer " + _token(uid, exp_delta=timedelta(minutes=-1)),  # 만료
        lambda uid: "Bearer " + _token(uid, secret="forged-secret-key-0123456789abcdef"),  # 위조
        lambda uid: "Bearer " + _token(uid + 999),  # 존재하지 않는 사용자
    ],
    ids=["garbage", "wrong-scheme", "expired", "forged", "unknown-user"],
)
def test_me_invalid_token(client, signed_up, make_header):
    res = client.get("/api/auth/me", headers={"Authorization": make_header(signed_up["user_id"])})
    assert_error(res, 401, "UNAUTHORIZED")
