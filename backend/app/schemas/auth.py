import re

from pydantic import BaseModel, field_validator

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,30}$")
PASSWORD_MIN_LENGTH = 8


class SignupRequest(BaseModel):
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def _check_username(cls, v: str) -> str:
        if not USERNAME_PATTERN.fullmatch(v):
            raise ValueError("아이디는 공백 없이 영문, 숫자, 밑줄(_)로 3~30자여야 합니다.")
        return v

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str) -> str:
        if len(v) < PASSWORD_MIN_LENGTH:
            raise ValueError(f"비밀번호는 {PASSWORD_MIN_LENGTH}자 이상이어야 합니다.")
        return v


class LoginRequest(BaseModel):
    # 로그인은 형식 규칙을 노출하지 않고, 불일치는 모두 401로 응답한다.
    username: str
    password: str


class SignupResponse(BaseModel):
    user_id: int
    username: str
    created_at: str


class UserInfo(BaseModel):
    user_id: int
    username: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInfo
