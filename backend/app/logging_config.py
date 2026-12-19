"""서버 구조화 로깅 (CONTRACT.md 6장).

출력 형식:  INFO  ai_call_success request_id=req_abc123 latency_ms=1240
- `detail` 값은 계약 예시처럼 항상 큰따옴표로 감싼다 (detail="ReadTimeout").
- 그 외 값은 공백/따옴표/= 가 있을 때만 감싼다 (로그 한 줄이 key=value 로 파싱되도록).
"""

import json
import logging
import secrets
import sys

APP_LOGGER = "app"
EVENT_LOGGER = "app.events"
_HANDLER_FLAG = "_app_structured_handler"
_ALWAYS_QUOTED = {"detail"}


def setup_logging(level: int = logging.INFO) -> None:
    """`app` 로거에 stdout 핸들러를 한 번만 붙인다 (uvicorn 로깅 설정과 독립)."""
    logger = logging.getLogger(APP_LOGGER)
    logger.setLevel(level)
    if not any(getattr(h, _HANDLER_FLAG, False) for h in logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(levelname)-5s %(message)s"))
        setattr(handler, _HANDLER_FLAG, True)
        logger.addHandler(handler)
    logger.propagate = False


def new_request_id() -> str:
    return f"req_{secrets.token_hex(6)}"


def _fmt(key: str, value: object) -> str:
    text = str(value)
    if key in _ALWAYS_QUOTED or any(c in text for c in ' "=\n\t') or text == "":
        return json.dumps(text, ensure_ascii=False)
    return text


def format_event(event: str, **fields: object) -> str:
    parts = [event] + [f"{k}={_fmt(k, v)}" for k, v in fields.items() if v is not None]
    return " ".join(parts)


def log_event(event: str, level: int = logging.INFO, **fields: object) -> None:
    logging.getLogger(EVENT_LOGGER).log(level, format_event(event, **fields))
