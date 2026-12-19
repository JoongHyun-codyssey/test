"""ClaudeClient 단위 테스트: 실제 SDK 를 쓰되 HTTP 계층(httpx2 transport)만 가짜로 바꾼다."""

import json

import anthropic
import httpx2
import pytest

from app.ai.claude_client import AiApiError, AiTimeoutError, ClaudeClient, Turn, build_messages

HISTORY = [Turn("배포 방법", "도커를 쓰세요"), Turn("도커는?", "컨테이너입니다")]


def _message(content, stop_reason="end_turn"):
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-4-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


def _client(handler, captured=None):
    def wrapped(request: httpx2.Request):
        if captured is not None:
            captured.append(request)
        return handler(request)

    sdk = anthropic.Anthropic(
        api_key="test-key",
        max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(wrapped)),
    )
    return ClaudeClient(api_key="test-key", model="claude-haiku-4-5", timeout_seconds=15, max_tokens=512, sdk_client=sdk)


def test_build_messages_alternates_roles_in_order():
    assert build_messages(HISTORY, "내가 방금 뭘 물어봤지?") == [
        {"role": "user", "content": "배포 방법"},
        {"role": "assistant", "content": "도커를 쓰세요"},
        {"role": "user", "content": "도커는?"},
        {"role": "assistant", "content": "컨테이너입니다"},
        {"role": "user", "content": "내가 방금 뭘 물어봤지?"},
    ]


def test_generate_success_sends_context_and_returns_text():
    captured = []
    client = _client(
        lambda r: httpx2.Response(200, json=_message([
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": "  직전에 '도커는?'을 물어보셨어요.  "},
        ])),
        captured,
    )
    assert client.generate(HISTORY, "내가 방금 뭘 물어봤지?") == "직전에 '도커는?'을 물어보셨어요."

    sent = json.loads(captured[0].content)
    assert captured[0].url.path == "/v1/messages"
    assert sent["model"] == "claude-haiku-4-5"
    assert sent["max_tokens"] == 512
    assert sent["messages"] == build_messages(HISTORY, "내가 방금 뭘 물어봤지?")
    assert sent["system"]


def test_generate_timeout_maps_to_ai_timeout():
    def handler(request):
        raise httpx2.ReadTimeout("timed out", request=request)

    with pytest.raises(AiTimeoutError):
        _client(handler).generate([], "hi")


def test_generate_network_error_maps_to_ai_api_error():
    def handler(request):
        raise httpx2.ConnectError("connection refused", request=request)

    with pytest.raises(AiApiError):
        _client(handler).generate([], "hi")


@pytest.mark.parametrize("status", [400, 401, 404, 429, 500, 529])
def test_generate_http_error_maps_to_ai_api_error(status):
    body = {"type": "error", "error": {"type": "api_error", "message": "boom"}}
    with pytest.raises(AiApiError) as exc:
        _client(lambda r: httpx2.Response(status, json=body)).generate([], "hi")
    assert f"status={status}" in exc.value.detail


def test_generate_refusal_maps_to_ai_api_error():
    with pytest.raises(AiApiError, match="refusal"):
        _client(lambda r: httpx2.Response(200, json=_message([], stop_reason="refusal"))).generate([], "hi")


def test_generate_empty_answer_maps_to_ai_api_error():
    with pytest.raises(AiApiError, match="empty_answer"):
        _client(lambda r: httpx2.Response(200, json=_message([{"type": "text", "text": "   "}]))).generate([], "hi")


def test_generate_without_api_key_maps_to_ai_api_error():
    with pytest.raises(AiApiError, match="AI_API_KEY"):
        ClaudeClient(api_key="", model="m", timeout_seconds=15, max_tokens=10).generate([], "hi")


def test_default_client_uses_configured_timeout_and_no_retries():
    client = ClaudeClient(api_key="k", model="m", timeout_seconds=15, max_tokens=10)
    assert client._client.timeout == 15
    assert client._client.max_retries == 0
