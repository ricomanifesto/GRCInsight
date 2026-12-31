"""Unit tests for OpenRouter deterministic policy/safety refusal stop reasons."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from services.openrouter_client import (
    FREE_LIGHTNING,
    OpenRouterClient,
    OpenRouterError,
)


@pytest.mark.parametrize(
    "reason",
    [
        "content_filter",
        "CONTENT_FILTER",
        "safety",
        "SAFETY",
        "refusal",
        "Refusal",
        "recitation",
        "RECITATION",
        "prohibited_content",
        "PROHIBITED_CONTENT",
    ],
)
@pytest.mark.parametrize("field", ["finish_reason", "native_finish_reason"])
@pytest.mark.parametrize("content", [None, "", "I cannot comply with this request."])
def test_policy_refusal_stop_reason_is_non_retryable_on_same_model(reason, field, content):
    requests = []

    async def no_sleep(_seconds: float) -> None:
        raise AssertionError("Policy refusal must not schedule a retry sleep")

    def handler(request):
        requests.append(request)
        choice = {"message": {"content": content}}
        choice[field] = reason
        if field == "native_finish_reason":
            choice["finish_reason"] = "stop"
        return httpx.Response(
            200,
            json={"model": FREE_LIGHTNING.model_id, "choices": [choice]},
        )

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=8000,
        max_attempts=3,
        sleep=no_sleep,
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(OpenRouterError) as exc_info:
        asyncio.run(
            client.generate(
                system_prompt="private-system",
                user_prompt="private-user",
                model=FREE_LIGHTNING,
                title="test",
            )
        )

    assert len(requests) == 1
    assert exc_info.value.retryable is False
    for leaked in ("test-key", "private-system", "private-user", "I cannot comply"):
        assert leaked not in str(exc_info.value)


@pytest.mark.parametrize(
    "choice",
    [
        {"finish_reason": "length", "message": {"content": None}},
        {"finish_reason": "stop", "message": {"content": ""}},
    ],
)
def test_length_and_empty_drop_remain_retryable(choice):
    requests = []

    async def no_sleep(_seconds: float) -> None:
        return None

    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(
                200,
                json={"model": FREE_LIGHTNING.model_id, "choices": [choice]},
            )
        return httpx.Response(
            200,
            json={
                "model": FREE_LIGHTNING.model_id,
                "choices": [{"finish_reason": "stop", "message": {"content": "Recovered"}}],
            },
        )

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=8000,
        max_attempts=2,
        sleep=no_sleep,
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(
        client.generate(
            system_prompt="system",
            user_prompt="user",
            model=FREE_LIGHTNING,
            title="test",
        )
    )

    assert len(requests) == 2
    assert result.text == "Recovered"
