"""표준 에러 응답 (CONTRACT.md 5장).

모든 4xx / 5xx 응답 본문은 {"error_code": str, "message": str} 형식으로 통일한다.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("app.errors")


class ErrorCode:
    INVALID_INPUT = "INVALID_INPUT"
    UNAUTHORIZED = "UNAUTHORIZED"
    USERNAME_EXISTS = "USERNAME_EXISTS"
    AI_TIMEOUT = "AI_TIMEOUT"
    AI_API_ERROR = "AI_API_ERROR"
    DB_SAVE_ERROR = "DB_SAVE_ERROR"
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"
    # 라우팅 단계 오류용 (404/405). PR #1에서 팀장 승인, CONTRACT.md 5장 반영 예정
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"


class AppError(Exception):
    def __init__(self, status_code: int, error_code: str, message: str, headers: dict | None = None):
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.headers = headers
        super().__init__(message)


def unauthorized(message: str = "로그인이 필요합니다.") -> AppError:
    return AppError(401, ErrorCode.UNAUTHORIZED, message, headers={"WWW-Authenticate": "Bearer"})


def error_response(status_code: int, error_code: str, message: str, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error_code": error_code, "message": message},
        headers=headers,
    )


_HTTP_STATUS_MAP = {
    400: (ErrorCode.INVALID_INPUT, "요청 형식이 올바르지 않습니다."),
    401: (ErrorCode.UNAUTHORIZED, "로그인이 필요합니다."),
    403: (ErrorCode.UNAUTHORIZED, "로그인이 필요합니다."),
    404: (ErrorCode.NOT_FOUND, "요청한 리소스를 찾을 수 없습니다."),
    405: (ErrorCode.METHOD_NOT_ALLOWED, "허용되지 않은 메서드입니다."),
}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return error_response(exc.status_code, exc.error_code, exc.message, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        # FastAPI 기본 422 대신 계약에 맞춰 400 INVALID_INPUT 으로 응답한다.
        return error_response(400, ErrorCode.INVALID_INPUT, _validation_message(exc))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        if exc.status_code >= 500:
            code, msg = ErrorCode.INTERNAL_SERVER_ERROR, "서버 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."
        else:
            code, msg = _HTTP_STATUS_MAP.get(exc.status_code, (ErrorCode.INVALID_INPUT, "요청을 처리할 수 없습니다."))
        return error_response(exc.status_code, code, msg, getattr(exc, "headers", None))

    @app.exception_handler(Exception)
    async def _unhandled_error(_: Request, exc: Exception):
        logger.exception("unhandled_error detail=%r", exc)
        return error_response(
            500, ErrorCode.INTERNAL_SERVER_ERROR, "서버 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."
        )


def _validation_message(exc: RequestValidationError) -> str:
    """검증 오류 목록에서 사용자에게 보여줄 첫 번째 메시지를 만든다."""
    errors = exc.errors()
    if not errors:
        return "입력값이 올바르지 않습니다."
    first = errors[0]
    loc = [str(p) for p in first.get("loc", ()) if p not in ("body", "query", "path")]
    field = loc[-1] if loc else None
    if first.get("type") == "json_invalid" or field is None:
        return "요청 본문이 올바른 JSON 형식이 아닙니다."
    custom = (first.get("ctx") or {}).get("error")
    if custom is not None:
        return str(custom)
    if first.get("type") == "missing":
        return f"{field} 값은 필수입니다."
    return f"{field} 값이 올바르지 않습니다."
