import asyncio
import json

import httpx
import pytest
from loguru import logger

from config.settings import Settings
from core.run_outcome import RefusalCategory
from services.model_route import ModelRouteError, validate_backup_usage, validate_completion
from services.openrouter_client import (
    ALLOWED_FAILURE_DETAILS,
    ALLOWED_FAILURE_STAGES,
    ALLOWED_HTTP_STATUS,
    FREE_LIGHTNING,
    PAID_BACKUP,
    GenerationMode,
    ModelFailure,
    OpenRouterClient,
    OpenRouterError,
    _classify_http_status,
    model_failure,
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


def test_openrouter_client_sends_ascii_json_even_for_malformed_source_text():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={"model": "example/model", "choices": [{"message": {"content": "Report"}}]},
        )

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(handler),
    )
    prompt = "r\u00e9sum\u00e9 \ud800 end"

    result = asyncio.run(
        client.generate(
            system_prompt="system",
            user_prompt=prompt,
            model=parse_openrouter_model("openrouter/openrouter/free"),
            title="test",
        )
    )

    assert result.text == "Report"
    assert requests[0].headers["content-type"] == "application/json"
    assert requests[0].content.isascii()
    assert json.loads(requests[0].content)["messages"][-1]["content"] == prompt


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


@pytest.mark.parametrize(
    ("raw_status", "expected"),
    [
        (None, "none"),
        (True, "none"),
        (200, "200"),
        (206, "2xx_other"),
        (400, "400"),
        (401, "401"),
        (402, "402"),
        (404, "404"),
        (408, "408"),
        (422, "422"),
        (429, "429"),
        (418, "4xx_other"),
        (504, "504"),
        (520, "5xx_other"),
        (302, "other"),
    ],
)
def test_http_status_classification_stays_within_closed_allowlist(raw_status, expected):
    classified = _classify_http_status(raw_status)
    assert classified == expected
    assert classified in ALLOWED_HTTP_STATUS


def test_model_failure_rejects_unlisted_tokens_and_resets_on_alternate():
    obs = ModelFailure()
    obs.state = "response"
    obs.record_http_status(503)
    obs.record_failure("http_error", "provider_unavailable")
    obs.finish(GenerationMode.REPORT_PLAN, correction=False, configured=True)
    line = obs.diagnostic()
    assert line is not None
    assert line.endswith(
        " http_status=503 failure_stage=http_error failure_detail=provider_unavailable"
    )

    obs.reset(alternate=True)
    assert obs.http_status == "none"
    assert obs.failure_stage == "unknown"
    assert obs.failure_detail == "none"

    obs.record_failure("private-stage", "sk-or-v1-secret-value")
    assert obs.failure_stage == "unknown"
    assert obs.failure_detail == "unknown"

    obs.http_status = "500 ::error::injected"
    obs.failure_stage = "private-stage"
    obs.failure_detail = "private-detail"
    obs.state = "response"
    obs.finish(GenerationMode.TEXT, correction=False, configured=False)
    sanitized = obs.diagnostic()
    assert sanitized is not None
    assert sanitized.endswith(" http_status=none failure_stage=unknown failure_detail=unknown")
    for forbidden in ("injected", "private-stage", "private-detail", "sk-or-v1"):
        assert forbidden not in sanitized

    obs.record_failure("http_error", None)
    assert obs.failure_detail == "none"

    setattr(obs, "failure_detail", None)
    sanitized_none = obs.diagnostic()
    assert sanitized_none is not None
    assert sanitized_none.endswith(" failure_detail=none")


def _valid_free_payload(model_id: str = FREE_LIGHTNING.model_id) -> dict:
    return {
        "model": model_id,
        "choices": [{"finish_reason": "stop", "message": {"content": "ok"}}],
        "usage": {"cost": 0},
    }


def _valid_paid_payload() -> dict:
    return {
        "model": PAID_BACKUP.model_id,
        "provider": "DigitalOcean",
        "choices": [{"finish_reason": "stop", "message": {"content": "ok"}}],
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "total_tokens": 150,
            "cost": 0.00004,
            "is_byok": False,
        },
    }


def _client_failure_fixture(case: str):
    if case == "http_502_json":
        return httpx.Response(502, json={"error": {"code": 502}})
    if case == "http_500_text":
        return httpx.Response(500, text="server crash")
    if case == "http_503_metadata_keys":
        return httpx.Response(
            503, json={"error": {"code": 503, "metadata": {"raw": "provider text"}}}
        )
    if case == "http_503_conflicting_fields":
        return httpx.Response(503, json={"error": {"code": 503}, "usage": {"cost": 0}})
    if case == "http_403":
        return httpx.Response(403)
    if case == "invalid_json_200":
        return httpx.Response(200, text="not-json")
    if case == "duplicate_key_200":
        return httpx.Response(200, content=b'{"a":1,"a":2}')
    if case == "top_level_error_200":
        return httpx.Response(200, json={"error": {"code": 502}})
    if case == "choice_error_200":
        return httpx.Response(
            200,
            json={
                "model": FREE_LIGHTNING.model_id,
                "choices": [{"finish_reason": "error", "error": {"code": 502}}],
            },
        )
    if case == "http_202":
        return httpx.Response(202, json=_valid_free_payload())
    if case == "finish_reason_length":
        payload = _valid_free_payload()
        payload["choices"][0]["finish_reason"] = "length"
        return httpx.Response(200, json=payload)
    if case == "empty_content_stop":
        payload = _valid_free_payload()
        payload["choices"][0]["message"]["content"] = ""
        return httpx.Response(200, json=payload)
    if case == "native_finish_reason":
        payload = _valid_free_payload()
        payload["choices"][0]["native_finish_reason"] = "length"
        return httpx.Response(200, json=payload)
    if case == "token_limit_exceeded":
        payload = _valid_free_payload()
        payload["usage"] = {"completion_tokens": 16001, "cost": 0}
        return httpx.Response(200, json=payload)
    if case == "deepseek_unexpected_usage_keys":
        payload = _valid_paid_payload()
        payload["usage"]["unexpected_field"] = 1
        return httpx.Response(200, json=payload)
    if case == "deepseek_missing_usage":
        payload = _valid_paid_payload()
        del payload["usage"]
        return httpx.Response(200, json=payload)
    if case == "deepseek_tool_calls":
        payload = _valid_paid_payload()
        payload["choices"][0]["message"]["tool_calls"] = [{"name": "search"}]
        return httpx.Response(200, json=payload)
    if case == "read_timeout":
        return httpx.ReadTimeout("timeout")
    if case == "connect_error":
        return httpx.ConnectError("connect")
    raise AssertionError(f"Unknown case: {case}")


@pytest.mark.parametrize(
    (
        "case",
        "start_on_backup",
        "expected_category",
        "expected_status",
        "expected_stage",
        "expected_detail",
    ),
    [
        (
            "http_502_json",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "502",
            "http_error",
            "unmapped_status",
        ),
        (
            "http_500_text",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "500",
            "http_error",
            "non_json_body",
        ),
        (
            "http_503_metadata_keys",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "503",
            "http_error",
            "metadata_keys",
        ),
        (
            "http_503_conflicting_fields",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "503",
            "http_error",
            "conflicting_fields",
        ),
        (
            "http_403",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "403",
            "http_error",
            "unmapped_status",
        ),
        (
            "invalid_json_200",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "json_decode",
            "invalid_json",
        ),
        (
            "duplicate_key_200",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "json_decode",
            "duplicate_key",
        ),
        (
            "top_level_error_200",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "embedded_error",
            "top_level_error",
        ),
        (
            "choice_error_200",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "embedded_error",
            "choice_error",
        ),
        (
            "http_202",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "2xx_other",
            "http_status_unconfirmed",
            "non_200_success",
        ),
        (
            "finish_reason_length",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "finish_reason",
            "length",
        ),
        (
            "empty_content_stop",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "completion_shape",
            "empty_content",
        ),
        (
            "native_finish_reason",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "finish_reason",
            "native_finish_reason",
        ),
        (
            "token_limit_exceeded",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "usage_validation",
            "token_limit_exceeded",
        ),
        (
            "deepseek_unexpected_usage_keys",
            True,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "usage_validation",
            "unexpected_usage_keys",
        ),
        (
            "deepseek_missing_usage",
            True,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "usage_validation",
            "missing_usage",
        ),
        (
            "deepseek_tool_calls",
            True,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "200",
            "signal_conflict",
            "tool_calls",
        ),
        (
            "read_timeout",
            False,
            RefusalCategory.PROVIDER_DEADLINE,
            "none",
            "transport_timeout",
            "deadline",
        ),
        (
            "connect_error",
            False,
            RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
            "none",
            "transport_error",
            "request_error",
        ),
    ],
)
def test_openrouter_client_records_gateway_failure_diagnostics(
    case,
    start_on_backup,
    expected_category,
    expected_status,
    expected_stage,
    expected_detail,
):
    calls = []
    outcome = _client_failure_fixture(case)

    def handler(request):
        calls.append(json.loads(request.content))
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=16000,
        extended_report_budget=start_on_backup,
        transport=httpx.MockTransport(handler),
    )
    obs = ModelFailure()
    token = model_failure.set(obs)
    try:
        with pytest.raises(OpenRouterError) as exc_info:
            asyncio.run(
                client.generate(
                    system_prompt="system",
                    user_prompt="user",
                    model=FREE_LIGHTNING,
                    title="test",
                    mode=GenerationMode.TEXT,
                    single_free_attempt=True,
                    start_on_backup=start_on_backup,
                    fallback_on_rejection=PAID_BACKUP,
                )
            )
    finally:
        model_failure.reset(token)

    assert len(calls) == 1
    assert exc_info.value.refusal_category is expected_category
    assert obs.http_status == expected_status
    assert obs.failure_stage == expected_stage
    assert obs.failure_detail == expected_detail
    assert obs.http_status in ALLOWED_HTTP_STATUS
    assert obs.failure_stage in ALLOWED_FAILURE_STAGES
    assert obs.failure_detail in ALLOWED_FAILURE_DETAILS


def test_openrouter_client_resets_diagnostics_after_corroborated_503_to_alternate_502():
    calls = []
    responses = [
        httpx.Response(503, json={"error": {"code": 503}}),
        httpx.Response(502, json={"error": {"code": 502}}),
    ]

    def handler(request):
        calls.append(json.loads(request.content)["model"])
        return responses[len(calls) - 1]

    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=16000,
        transport=httpx.MockTransport(handler),
    )
    obs = ModelFailure()
    token = model_failure.set(obs)
    try:
        with pytest.raises(OpenRouterError) as exc_info:
            asyncio.run(
                client.generate(
                    system_prompt="system",
                    user_prompt="user",
                    model=FREE_LIGHTNING,
                    title="test",
                    mode=GenerationMode.REPORT_PLAN,
                    single_free_attempt=True,
                    fallback_on_rejection=PAID_BACKUP,
                )
            )
    finally:
        model_failure.reset(token)

    obs.finish(GenerationMode.REPORT_PLAN, correction=False, configured=True)
    line = obs.diagnostic()
    assert calls == [FREE_LIGHTNING.model_id, PAID_BACKUP.model_id]
    assert exc_info.value.refusal_category is RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE
    assert line is not None
    assert "leg=alternate " in line
    assert line.endswith(" http_status=502 failure_stage=http_error failure_detail=unmapped_status")


@pytest.mark.parametrize(
    ("payload_mutator", "expected_stage", "expected_detail"),
    [
        (lambda p: p.update(service_tier="priority"), "provenance", "service_tier"),
        (lambda p: p.update(choices=[]), "completion_shape", "choices_shape"),
        (lambda p: p.update(usage="bad"), "usage_validation", "invalid_usage"),
        (
            lambda p: p["usage"].update(completion_tokens_details="bad"),
            "usage_validation",
            "invalid_usage_details",
        ),
        (
            lambda p: p["usage"].update(
                completion_tokens=10, completion_tokens_details={"reasoning_tokens": 11}
            ),
            "usage_validation",
            "invalid_reasoning_tokens",
        ),
        (
            lambda p: p["choices"][0]["message"].update(content=[{"type": "text"}]),
            "completion_shape",
            "non_text_content",
        ),
    ],
)
def test_validate_completion_tags_static_route_error_diagnostics(
    payload_mutator, expected_stage, expected_detail
):
    payload = _valid_free_payload()
    payload_mutator(payload)
    with pytest.raises(ModelRouteError) as exc_info:
        validate_completion(payload, FREE_LIGHTNING.model_id, 16000)
    assert exc_info.value.diagnostic_stage == expected_stage
    assert exc_info.value.diagnostic_detail == expected_detail


@pytest.mark.parametrize(
    ("mutator", "expected_detail"),
    [
        (lambda p: p["usage"].update(is_byok=True), "byok_unconfirmed"),
        (lambda p: p["usage"].update(cost=0.5), "usage_budget_exceeded"),
        (
            lambda p: p["usage"].update(cost_details={"server_tool_cost": 0.01}),
            "unexpected_charge",
        ),
        (
            lambda p: p["usage"].update(prompt_tokens_details={"audio_tokens": 1}),
            "unexpected_usage_counters",
        ),
    ],
)
def test_validate_backup_usage_tags_static_route_error_diagnostics(mutator, expected_detail):
    payload = _valid_paid_payload()
    mutator(payload)
    usage = validate_completion(payload, PAID_BACKUP.model_id, 16000)
    with pytest.raises(ModelRouteError) as exc_info:
        validate_backup_usage(payload, usage)
    assert exc_info.value.diagnostic_stage == "usage_validation"
    assert exc_info.value.diagnostic_detail == expected_detail


def _ceiling_payload(**usage) -> dict:
    """15001 prompt and 2503 completion tokens cost exactly $0.00375195 at the maximum rates."""
    payload = _valid_paid_payload()
    payload["usage"].update(prompt_tokens=15001, completion_tokens=2503, total_tokens=17504)
    payload["usage"].update(usage)
    return payload


@pytest.mark.parametrize(
    "usage",
    [
        # Per-token rates summed as floats land just above the exact ceiling.
        {"cost": 15001 * 0.15 / 1e6 + 2503 * 0.6 / 1e6},
        {"cost": 0.00375195 + 4e-10},
        {
            "cost": 0.0037,
            "cost_details": {
                "upstream_inference_cost": 15001 * 0.15 / 1e6 + 2503 * 0.6 / 1e6,
                "upstream_inference_prompt_cost": 15001 * 0.15 / 1e6,
                "upstream_inference_completions_cost": 0.0015018 + 4e-10,
                "server_tool_cost": 0,
            },
        },
    ],
)
def test_backup_bill_at_the_price_ceiling_survives_rounding(usage):
    payload = _ceiling_payload(**usage)
    validate_backup_usage(payload, validate_completion(payload, PAID_BACKUP.model_id, 16000))


@pytest.mark.parametrize(
    ("usage", "expected_detail"),
    [
        ({"cost": 0.00375195 + 6e-10}, "usage_budget_exceeded"),
        (
            {"cost": 0.0037, "cost_details": {"upstream_inference_cost": 0.00375195 + 6e-10}},
            "unexpected_charge",
        ),
        (
            {"cost": 0.0037, "cost_details": {"upstream_inference_prompt_cost": 0.0022501506}},
            "unexpected_charge",
        ),
        ({"cost": 0.0037, "cost_details": {"server_tool_cost": 1e-12}}, "unexpected_charge"),
        (
            {"cost": 0.0037, "cost_details": {"upstream_inference_cost": -1e-12}},
            "unexpected_charge",
        ),
    ],
)
def test_backup_bill_above_rounding_is_refused(usage, expected_detail):
    payload = _ceiling_payload(**usage)
    completed = validate_completion(payload, PAID_BACKUP.model_id, 16000)
    with pytest.raises(ModelRouteError) as exc_info:
        validate_backup_usage(payload, completed)
    assert exc_info.value.diagnostic_detail == expected_detail


def test_rounding_allowance_does_not_raise_the_stage_cap(monkeypatch):
    monkeypatch.setattr("services.model_route.BACKUP_CAP_USD", 0.003)
    payload = _ceiling_payload(cost=0.003 + 1e-12)
    completed = validate_completion(payload, PAID_BACKUP.model_id, 16000)
    with pytest.raises(ModelRouteError):
        validate_backup_usage(payload, completed)
