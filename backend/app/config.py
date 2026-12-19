"""애플리케이션 설정.

모든 설정값은 환경 변수 또는 .env 파일에서 읽는다 (CONTRACT.md 2장).
.env 탐색 순서: 레포 루트 .env -> backend/.env (뒤에 읽힌 값이 우선).
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = "sqlite:///./app.db"
    # 기본값 없음: 반드시 .env 또는 환경 변수로 주입해야 한다.
    JWT_SECRET_KEY: str = Field(min_length=1)
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = Field(default=60, gt=0)
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173,http://localhost:8000"

    # AI (Claude API). 키는 반드시 .env 로만 주입한다. 비어 있으면 /api/chat 은 502 AI_API_ERROR.
    AI_API_KEY: str = ""
    AI_MODEL: str = "claude-haiku-4-5"
    AI_TIMEOUT_SECONDS: float = Field(default=15, gt=0)
    AI_CONTEXT_TURNS: int = Field(default=5, ge=0, le=50)
    AI_MAX_TOKENS: int = Field(default=2048, gt=0)

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def sqlite_path(self) -> str:
        """`sqlite:///./app.db` 형태의 URL에서 파일 경로를 추출한다."""
        prefix = "sqlite:///"
        if not self.DATABASE_URL.startswith(prefix):
            raise ValueError("DATABASE_URL must start with 'sqlite:///'")
        return self.DATABASE_URL[len(prefix):]


@lru_cache
def get_settings() -> Settings:
    return Settings()
