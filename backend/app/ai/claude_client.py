"""Claude API 연동 (Anthropic 공식 Python SDK).

- 타임아웃: AI_TIMEOUT_SECONDS. SDK 자동 재시도(max_retries)는 끄고,
  한 번의 호출이 AI_TIMEOUT_SECONDS 를 넘지 않도록 한다.
- SDK 예외는 모두 AiTimeoutError / AiApiError 로 바꿔 라우터에서
  504 AI_TIMEOUT / 502 AI_API_ERROR 로 응답한다 (서버 프로세스는 절대 죽지 않음).
"""

from dataclasses import dataclass
from functools import lru_cache

import anthropic

from app.config import get_settings

SYSTEM_PROMPT = (
    "당신은 친절하고 정확한 한국어 AI 어시스턴트입니다. "
    "이전 대화 내용을 참고해 사용자의 질문에 간결하고 명확하게 답하세요."
)


class AiError(Exception):
    """AI 호출 실패의 공통 부모. detail 은 로그용 짧은 원인 문자열."""

    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


class AiTimeoutError(AiError):
    pass


class AiApiError(AiError):
    pass


@dataclass(frozen=True)
class Turn:
    question: str
    answer: str


def build_messages(history: list[Turn], question: str) -> list[dict]:
    """과거 대화(시간순)를 user/assistant 쌍으로 펼친 뒤 새 질문을 붙인다."""
    messages: list[dict] = []
    for turn in history:
        messages.append({"role": "user", "content": turn.question})
        messages.append({"role": "assistant", "content": turn.answer})
    messages.append({"role": "user", "content": question})
    return messages


class ClaudeClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_seconds: float,
        max_tokens: int,
        sdk_client: anthropic.Anthropic | None = None,
    ):
        self.model = model
        self.max_tokens = max_tokens
        self._api_key = api_key
        self._client = sdk_client or (
            anthropic.Anthropic(api_key=api_key, timeout=timeout_seconds, max_retries=0) if api_key else None
        )

    def generate(self, history: list[Turn], question: str) -> str:
        if self._client is None:
            raise AiApiError("AI_API_KEY is not configured")

        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=SYSTEM_PROMPT,
                messages=build_messages(history, question),
            )
        # APITimeoutError 는 APIConnectionError 의 하위 클래스이므로 먼저 잡는다.
        except anthropic.APITimeoutError as e:
            raise AiTimeoutError(type(e).__name__) from e
        except anthropic.APIStatusError as e:
            raise AiApiError(f"{type(e).__name__} status={e.status_code}") from e
        except anthropic.APIConnectionError as e:
            raise AiApiError(type(e).__name__) from e
        except Exception as e:  # SDK 내부 오류 등 예기치 못한 예외도 502 로 수렴
            raise AiApiError(type(e).__name__) from e

        if response.stop_reason == "refusal":
            raise AiApiError("refusal")
        answer = "".join(b.text for b in response.content if b.type == "text").strip()
        if not answer:
            raise AiApiError(f"empty_answer stop_reason={response.stop_reason}")
        return answer


@lru_cache
def _default_client() -> ClaudeClient:
    s = get_settings()
    return ClaudeClient(
        api_key=s.AI_API_KEY,
        model=s.AI_MODEL,
        timeout_seconds=s.AI_TIMEOUT_SECONDS,
        max_tokens=s.AI_MAX_TOKENS,
    )


def get_ai_client() -> ClaudeClient:
    """FastAPI 의존성. 테스트에서는 app.dependency_overrides 로 교체한다."""
    return _default_client()
