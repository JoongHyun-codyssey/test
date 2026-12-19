"""공통 의존성: JWT Bearer 인증."""

import sqlite3

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database import get_db
from app.errors import unauthorized
from app.schemas.auth import UserInfo
from app.security import decode_access_token

# auto_error=False: 헤더 누락 시 FastAPI 기본 403 대신 계약의 401 UNAUTHORIZED 를 직접 반환한다.
_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: sqlite3.Connection = Depends(get_db),
) -> UserInfo:
    """Authorization: Bearer <token> 을 검증하고 현재 사용자를 반환한다.

    토큰 누락, 형식 오류, 만료, 위조, 탈퇴(존재하지 않는) 사용자 모두 401.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized("로그인이 필요합니다.")

    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise unauthorized("인증이 만료되었거나 유효하지 않습니다. 다시 로그인해 주세요.")

    row = db.execute("SELECT id, username FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise unauthorized("인증이 만료되었거나 유효하지 않습니다. 다시 로그인해 주세요.")

    return UserInfo(user_id=row["id"], username=row["username"])
