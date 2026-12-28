import asyncio
import json

import httpx
import pytest
from loguru import logger

from config.settings import Settings
from services.openrouter_client import (
    GenerationMode,
    OpenRouterClient,
    OpenRouterError,
    parse_openrouter_model,
)


class SlowOpenRouterTransport(httpx.AsyncBaseTransport):
    def __init__(self):
        self.attempts = 0

    async def handle_async_request(self, request):
        self.attempts += 1
        await asyncio.sleep(0.05)
        return httpx.Response(
            200,
            json={
                "model": "google/gemini-test",
                "choices": [{"message": {"content": "Too late"}}],
            },
            request=request,
        )


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_parse_openrouter_model_rejects_bare_model():
    try:
        parse_openrouter_model("claude-sonnet-4-5-20250929")
    except ValueError as exc:
        assert "openrouter/provider-model" in str(exc)
    else:
        raise AssertionError("bare models must be rejected")


@pytest.mark.parametrize(
    ("mode", "allowance"), [(GenerationMode.TEXT, 4096), (GenerationMode.REPORT_PLAN, 16000)]
)
def test_openrouter_client_posts_chat_completion_with_nested_model_id(mode, allowance):
    requests = []

    def handler(request):
        requests.append(request)
        payload = json.loads(request.content.decode())
        assert request.url.path == "/api/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-key"
        assert payload["model"] == "nvidia/nemotron-3.5-lightning:free"
        assert payload["max_tokens"] == allowance
        assert "reasoning" not in payload
        assert payload["stream"] is False
        assert payload["provider"] == {
            "allow_fallbacks": False,
            "max_price": {"prompt": 0, "completion": 0, "request": 0, "image": 0},
        }
        assert "models" not in payload
        assert payload["messages"] == [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "user"},
        ]
        return httpx.Response(
            200,
            json={
                "model": "nvidia/nemotron-3.5-lightning:free",
                "choices": [{"message": {"content": "Generated report"}}],
            },
        )

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=allowance,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(
        client.generate(
            system_prompt="system",
            user_prompt="user",
            model=parse_openrouter_model(Settings.model_fields["llm_model"].default),
            title="test",
            mode=mode,
        )
    )

    assert result.text == "Generated report"
    assert result.resolved_model == "nvidia/nemotron-3.5-lightning:free"
    assert [request.url.path for request in requests] == ["/api/v1/chat/completions"]


def test_openrouter_client_retries_invalid_json_once():
    requests = []

    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(200, text='{"choices": [\nprovider disconnected')
        return httpx.Response(
            200,
            json={
                "model": "google/gemini-test",
                "choices": [{"message": {"content": "Generated report"}}],
            },
        )

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(
        client.generate(
            system_prompt="system",
            user_prompt="user",
            model=parse_openrouter_model("openrouter/openrouter/free"),
            title="test",
        )
    )

    assert result.text == "Generated report"
    assert result.resolved_model == "google/gemini-test"
    assert len(requests) == 2
    assert json.loads(requests[0].content.decode())["model"] == "openrouter/free"


def test_openrouter_invalid_json_error_redacts_response_body():
    def handler(_request):
        return httpx.Response(200, text="provider leaked request payload")

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
    )

    try:
        asyncio.run(
            client.generate(
                system_prompt="system",
                user_prompt="user",
                model=parse_openrouter_model("openrouter/openrouter/free"),
                title="test",
            )
        )
    except Exception as exc:
        assert "OpenRouter returned invalid JSON" in str(exc)
        assert "provider leaked request payload" not in str(exc)
    else:
        raise AssertionError("invalid OpenRouter JSON must raise after a bounded retry")


def test_openrouter_client_retries_transient_provider_error_once():
    requests = []

    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(
                200,
                json={
                    "error": {
                        "code": 503,
                        "metadata": {"error_type": "provider_overloaded"},
                    }
                },
            )
        return httpx.Response(
            200,
            json={
                "model": "google/gemini-test",
                "choices": [{"message": {"content": "Generated report"}}],
            },
        )

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(
        client.generate(
            system_prompt="system",
            user_prompt="user",
            model=parse_openrouter_model("openrouter/openrouter/free"),
            title="test",
        )
    )

    assert result.text == "Generated report"
    assert result.resolved_model == "google/gemini-test"
    assert len(requests) == 2


def test_openrouter_client_rejects_text_without_resolved_model_identity():
    def handler(_request):
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Generated report"}}]},
        )

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
    )

    try:
        asyncio.run(
            client.generate(
                system_prompt="system",
                user_prompt="user",
                model=parse_openrouter_model("openrouter/openrouter/free"),
                title="test",
            )
        )
    except Exception as exc:
        assert "resolved model identity" in str(exc)
    else:
        raise AssertionError("unattested OpenRouter output must be rejected")


def test_openrouter_client_enforces_wall_clock_deadline_per_attempt():
    transport = SlowOpenRouterTransport()
    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=transport,
        timeout=0.01,
    )

    try:
        asyncio.run(
            client.generate(
                system_prompt="system",
                user_prompt="user",
                model=parse_openrouter_model("openrouter/openrouter/free"),
                title="test",
            )
        )
    except Exception as exc:
        assert "OpenRouter request deadline exceeded" in str(exc)
        assert transport.attempts == 2
    else:
        raise AssertionError("slow OpenRouter attempts must be cancelled at the deadline")


def test_openrouter_client_shares_total_budget_across_model_calls():
    clock = FakeClock()
    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        timeout=360.0,
        total_timeout=780.0,
        clock=clock,
    )

    assert client._remaining_timeout() == 360.0

    clock.advance(500.0)

    assert client._remaining_timeout() == 280.0

    clock.advance(281.0)

    try:
        client._remaining_timeout()
    except Exception as exc:
        assert "OpenRouter total request budget exceeded" in str(exc)
    else:
        raise AssertionError("the shared OpenRouter budget must be enforced")


def test_openrouter_client_keeps_the_tighter_external_deadline():
    clock = FakeClock()
    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        timeout=360.0,
        total_timeout=780.0,
        deadline=370.0,
        clock=clock,
    )

    assert client._remaining_timeout() == 270.0

    clock.advance(271.0)

    try:
        client._remaining_timeout()
    except Exception as exc:
        assert "OpenRouter total request budget exceeded" in str(exc)
    else:
        raise AssertionError("the caller deadline must cap the model budget")


def test_openrouter_error_redacts_response_body():
    requests = []

    def handler(_request):
        requests.append(_request)
        return httpx.Response(401, text="leaked api key")

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
    )

    try:
        asyncio.run(
            client.generate(
                system_prompt="system",
                user_prompt="user",
                model=parse_openrouter_model("openrouter/nvidia/nemotron-3-ultra-550b-a55b:free"),
                title="test",
            )
        )
    except Exception as exc:
        assert "OpenRouter chat completion failed: HTTP 401" in str(exc)
        assert "leaked api key" not in str(exc)
        assert len(requests) == 1
    else:
        raise AssertionError("failed OpenRouter responses must raise")


@pytest.mark.parametrize("finish_reason", ["length", "private-finish"])
def test_empty_completion_only_logs_a_fixed_length_diagnostic(finish_reason):
    def handler(request):
        return httpx.Response(
            200,
            json={
                "model": "nvidia/nemotron-3.5-lightning:free",
                "choices": [
                    {
                        "finish_reason": finish_reason,
                        "message": {"content": None, "reasoning": "private-reasoning"},
                    }
                ],
                "usage": {
                    "completion_tokens": 8000,
                    "completion_tokens_details": {"reasoning_tokens": 8000},
                },
            },
        )

    client = OpenRouterClient(
        api_key="private-key",
        max_tokens=8000,
        max_attempts=1,
        transport=httpx.MockTransport(handler),
    )
    messages = []
    sink = logger.add(lambda entry: messages.append(entry.record["message"]))
    try:
        with pytest.raises(OpenRouterError, match="did not include text output") as failure:
            asyncio.run(
                client.generate(
                    system_prompt="private-system",
                    user_prompt="private-user",
                    model=parse_openrouter_model(Settings.model_fields["llm_model"].default),
                    title="private-title",
                    mode=GenerationMode.REPORT_PLAN,
                )
            )
    finally:
        logger.remove(sink)

    assert failure.value.retryable
    assert messages == (
        ["OpenRouter completion reached the token limit without text"]
        if finish_reason == "length"
        else []
    )


@pytest.mark.parametrize("deadline,expected", [(None, [360, 600, 600]), (800, [360, 340])])
def test_extended_plan_attempts_share_one_deadline(monkeypatch, deadline, expected):
    from services import model_service

    clock = FakeClock()
    calls = []

    def respond(request):
        calls.append(request.extensions["timeout"]["read"])
        clock.advance(calls[-1])
        if len(calls) == 2:
            return httpx.Response(503)
        return httpx.Response(
            200, json={"model": "test/model", "choices": [{"message": {"content": "answer"}}]}
        )

    monkeypatch.setattr(model_service.settings, "openrouter_api_key", "synthetic")
    service = model_service.GRCModelService(
        model_name="openrouter/nvidia/nemotron-3.5-lightning:free",
        max_tokens=16000,
        extended_report_budget=True,
        model_deadline=deadline,
    )
    service.client.clock = clock
    service.client.transport = httpx.MockTransport(respond)

    async def invoke(mode):
        return await service._invoke(
            system_prompt="system", user_prompt="user", title="test", mode=mode
        )

    asyncio.run(invoke(GenerationMode.TEXT))
    if deadline is None:
        asyncio.run(invoke(GenerationMode.REPORT_PLAN))
    with pytest.raises(OpenRouterError, match="total request budget"):
        asyncio.run(invoke(GenerationMode.REPORT_PLAN))
    assert calls == expected


@pytest.mark.parametrize(
    ("model", "cap"),
    [("openrouter/other:free", 16000), ("openrouter/nvidia/nemotron-3.5-lightning:free", 8000)],
)
def test_transport_refuses_ineligible_extended_plans(model, cap):
    client = OpenRouterClient(
        api_key="synthetic",
        max_tokens=cap,
        extended_report_budget=True,
        transport=httpx.MockTransport(lambda request: pytest.fail()),
    )
    with pytest.raises(ValueError, match="extended report budget"):
        asyncio.run(
            client.generate(
                system_prompt="system",
                user_prompt="user",
                title="test",
                model=parse_openrouter_model(model),
                mode=GenerationMode.REPORT_PLAN,
            )
        )


def test_openrouter_retries_with_backoff_jitter_and_honors_retry_after():
    attempts = 0
    sleeps: list[float] = []

    def handler(_request):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "4"}, json={"error": {"code": 429}})
        return httpx.Response(
            200,
            json={
                "model": "google/gemini-test",
                "choices": [{"message": {"content": "Recovered after retry-after"}}],
            },
        )

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
        sleep=fake_sleep,
        jitter=lambda _base: 0.1,
    )

    result = asyncio.run(
        client.generate(
            system_prompt="system",
            user_prompt="user",
            model=parse_openrouter_model("openrouter/openrouter/free"),
            title="test",
        )
    )

    assert result.text == "Recovered after retry-after"
    assert attempts == 2
    assert len(sleeps) == 1
    assert sleeps[0] >= 4.0


def test_openrouter_fails_fast_when_retry_after_exceeds_cap_or_deadline():
    attempts = 0
    sleeps: list[float] = []

    def handler(_request):
        nonlocal attempts
        attempts += 1
        return httpx.Response(429, headers={"Retry-After": "120"}, json={"error": {"code": 429}})

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
        sleep=fake_sleep,
        jitter=lambda _base: 0.0,
    )

    with pytest.raises(OpenRouterError, match="HTTP 429"):
        asyncio.run(
            client.generate(
                system_prompt="system",
                user_prompt="user",
                model=parse_openrouter_model("openrouter/openrouter/free"),
                title="test",
            )
        )

    assert attempts == 1
    assert sleeps == []

    # Tight deadline shorter than Retry-After also fails fast with zero sleep.
    attempts = 0
    clock = FakeClock()

    def handler_deadline(_request):
        nonlocal attempts
        attempts += 1
        return httpx.Response(503, headers={"Retry-After": "8"}, json={"error": {"code": 503}})

    deadline_client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler_deadline),
        clock=clock,
        deadline=105.0,
        sleep=fake_sleep,
        jitter=lambda _base: 0.0,
    )
    with pytest.raises(OpenRouterError, match="HTTP 503"):
        asyncio.run(
            deadline_client.generate(
                system_prompt="system",
                user_prompt="user",
                model=parse_openrouter_model("openrouter/openrouter/free"),
                title="test",
            )
        )

    assert attempts == 1
    assert sleeps == []


def test_openrouter_applies_exponential_backoff_and_jitter_without_retry_after():
    attempts = 0
    sleeps: list[float] = []

    def handler(_request):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(503, json={"error": {"code": 503}})
        return httpx.Response(
            200,
            json={
                "model": "google/gemini-test",
                "choices": [{"message": {"content": "Recovered"}}],
            },
        )

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        max_attempts=3,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
        sleep=fake_sleep,
        jitter=lambda base: base * 0.2,
    )

    result = asyncio.run(
        client.generate(
            system_prompt="system",
            user_prompt="user",
            model=parse_openrouter_model("openrouter/openrouter/free"),
            title="test",
        )
    )

    assert result.text == "Recovered"
    assert attempts == 3
    assert sleeps == [pytest.approx(0.6), pytest.approx(1.2)]
