import sqlite3

from fastapi import APIRouter, Depends, status

from app.database import get_db, utc_now_iso
from app.deps import get_current_user
from app.errors import AppError, ErrorCode, unauthorized
from app.schemas.auth import LoginRequest, LoginResponse, SignupRequest, SignupResponse, UserInfo
from app.security import DUMMY_PASSWORD_HASH, create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", status_code=status.HTTP_201_CREATED, response_model=SignupResponse)
def signup(body: SignupRequest, db: sqlite3.Connection = Depends(get_db)) -> SignupResponse:
    created_at = utc_now_iso()
    try:
        cur = db.execute(
            "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
            (body.username, hash_password(body.password), created_at),
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise AppError(409, ErrorCode.USERNAME_EXISTS, "이미 사용 중인 아이디입니다.")
    return SignupResponse(user_id=cur.lastrowid, username=body.username, created_at=created_at)


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: sqlite3.Connection = Depends(get_db)) -> LoginResponse:
    row = db.execute(
        "SELECT id, username, password_hash FROM users WHERE username = ?",
        (body.username,),
    ).fetchone()

    password_hash = row["password_hash"] if row else DUMMY_PASSWORD_HASH
    if not verify_password(body.password, password_hash) or row is None:
        raise unauthorized("아이디 또는 비밀번호가 올바르지 않습니다.")

    return LoginResponse(
        access_token=create_access_token(row["id"]),
        user=UserInfo(user_id=row["id"], username=row["username"]),
    )


@router.get("/me", response_model=UserInfo)
def me(current_user: UserInfo = Depends(get_current_user)) -> UserInfo:
    return current_user
