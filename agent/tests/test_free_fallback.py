"""Exercise the direct report command with a local feed and scripted completions."""

import asyncio
import json
from unittest.mock import Mock

import httpx
import pytest

from core import workflow
from services.model_service import GRCModelService
from services.openrouter_client import FREE_ULTRA, GenerationMode, OpenRouterError
from test_generate_report_cli import load_cli_module
from test_report_evidence import SOURCE, selection_plan

GLM = "z-ai/glm-5.3:free"
PRIMARY = "nvidia/nemotron-3.5-lightning:free"
SECONDARY = "nvidia/nemotron-3-ultra-550b-a55b:free"
ALTERNATE = "openrouter/" + SECONDARY
REPORT = "GRC_REPORT_FALLBACK_MODEL"
ANALYSIS = "GRC_ANALYSIS_FALLBACK_MODEL"


def answer(model, text=None):
    return httpx.Response(
        200,
        json={
            "model": model,
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {"content": text or json.dumps(selection_plan())},
                }
            ],
            "usage": {"cost": 0},
        },
    )


def rejected(status=429):
    return httpx.Response(status, json={"error": {"code": status}})


def analysis(model=PRIMARY):
    return answer(model, f"Article 1: Title: {SOURCE['title']} verdict relevant")


@pytest.fixture
def generate(monkeypatch, tmp_path):
    cli = load_cli_module()

    async def feed(_url):
        return {
            "title": "SentryDigest",
            "link": "https://digest.example/",
            "last_updated": "Thu, 20 Mar 2026 01:00:00 GMT",
            "entries": [
                {"title": SOURCE["title"], "link": SOURCE["url"], "description": SOURCE["snippet"]}
            ],
        }

    async def unchanged(items, **_kwargs):
        return items

    monkeypatch.setattr(workflow.rss_service, "fetch_feed", feed)
    monkeypatch.setattr(workflow.rss_service, "enrich_articles", unchanged)

    async def undated(items, **_kwargs):
        return [{**item, "effective_date_evidence": None} for item in items]

    monkeypatch.setattr(workflow, "enrich_regulatory_sources", undated)

    def run(responses, options):
        calls = []

        def respond(request):
            calls.append(json.loads(request.content))
            result = responses[len(calls) - 1]
            if isinstance(result, Exception):
                raise result
            return result

        def service(**kwargs):
            return GRCModelService(transport=httpx.MockTransport(respond), **kwargs)

        monkeypatch.setattr(workflow, "GRCModelService", service)
        output = tmp_path / "result.json"
        assert (
            cli.main(
                [
                    "--feed-url",
                    "https://digest.example/feed.xml",
                    "--max-tokens",
                    "16000",
                    "--extended-report-budget",
                    "--output",
                    str(output),
                ],
                env={"OPENROUTER_API_KEY": "synthetic", **options},
            )
            == 0
        )
        return calls, json.loads(output.read_text())["metadata"]

    return run


def test_extended_report_recovery_and_return_to_primary(generate):
    calls, metadata = generate([analysis(), rejected(), answer(SECONDARY)], {REPORT: ALTERNATE})
    assert [(c["model"], c["max_tokens"]) for c in calls] == [
        (PRIMARY, 16000),
        (PRIMARY, 32000),
        (SECONDARY, 16000),
    ]
    assert calls[-1]["messages"] == calls[-2]["messages"]
    for call in calls:
        assert call["provider"] == {
            "allow_fallbacks": False,
            "max_price": {"prompt": 0, "completion": 0, "request": 0, "image": 0},
        }
    assert metadata["report_plan"] == selection_plan()
    assert metadata["requested_model"] == "openrouter/" + PRIMARY
    assert metadata["resolved_model"] == SECONDARY
    provenance = metadata["route_provenance"]
    assert provenance["used_fallback"] is True
    assert [(a["purpose"], a["selected_model"], a["outcome"]) for a in provenance["attempts"]] == [
        ("analysis", PRIMARY, "succeeded"),
        ("report", PRIMARY, "failed"),
        ("report", SECONDARY, "succeeded"),
    ]
    assert provenance["attempts"][1]["error_code"] == "provider_rate_limit"
    calls, metadata = generate([analysis(), answer(PRIMARY)], {REPORT: ALTERNATE})
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY]
    assert not metadata["route_provenance"]["used_fallback"]


@pytest.mark.parametrize(
    "options",
    [{}, {ANALYSIS: "", REPORT: ""}, {ANALYSIS: " ", REPORT: "openrouter/" + GLM}],
)
def test_lightning_defaults_recover_both_stages_independently(generate, options, capfd):
    calls, metadata = generate([rejected(), analysis(GLM), rejected(503), answer(GLM)], options)
    assert [(c["model"], c["max_tokens"]) for c in calls] == [
        (PRIMARY, 16000),
        (GLM, 16000),
        (PRIMARY, 32000),
        (GLM, 16000),
    ]
    for call in calls:
        assert call["provider"]["allow_fallbacks"] is False
        assert set(call["provider"]["max_price"].values()) == {0}
        if call["model"] == GLM:
            assert call["reasoning"] == {"effort": "low", "exclude": True}
        else:
            assert "reasoning" not in call
    assert [
        line for line in capfd.readouterr().err.splitlines() if line.startswith("model_attempt")
    ] == [
        f"model_attempt stage=analysis model={PRIMARY} outcome=failed error_code=provider_rate_limit",
        f"model_attempt stage=analysis model={GLM} outcome=succeeded",
        f"model_attempt stage=report model={PRIMARY} outcome=failed error_code=provider_unavailable",
        f"model_attempt stage=report model={GLM} outcome=succeeded",
    ]
    assert metadata["resolved_model"] == GLM
    provenance = metadata["route_provenance"]
    assert provenance["used_fallback"]
    assert provenance["actual_models"] == [GLM]
    assert [(a["purpose"], a["selected_model"]) for a in provenance["attempts"]] == [
        ("analysis", PRIMARY),
        ("analysis", GLM),
        ("report", PRIMARY),
        ("report", GLM),
    ]


def test_explicit_ultra_does_not_change_other_default(generate):
    calls, metadata = generate(
        [rejected(), analysis(SECONDARY), rejected(), answer(GLM)], {ANALYSIS: ALTERNATE}
    )
    assert [c["model"] for c in calls] == [PRIMARY, SECONDARY, PRIMARY, GLM]
    assert metadata["route_provenance"]["actual_models"] == [SECONDARY, GLM]


def test_default_primary_success_with_reasoning_usage(generate):
    payload = answer(PRIMARY).json()
    payload["usage"].update(
        prompt_tokens=21000,
        completion_tokens=20000,
        total_tokens=41000,
        completion_tokens_details={"reasoning_tokens": 8000},
    )
    calls, metadata = generate([analysis(), httpx.Response(200, json=payload)], {})
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY]
    assert metadata["resolved_model"] == PRIMARY
    assert not metadata["route_provenance"]["used_fallback"]


@pytest.mark.parametrize("options", [{}, {ANALYSIS: "", REPORT: "off"}])
def test_custom_primary_gets_no_implicit_fallback(options):
    config = load_cli_module().validate_runtime_config(options, model=ALTERNATE)
    assert not config.fallback_models


def test_report_deadline_logs_only_sent_attempts(generate, capfd):
    calls, metadata = generate([analysis(), httpx.ReadTimeout("private")], {})
    assert len(calls) == 2
    assert metadata["outcome"] == "fallback_refused"
    assert [
        line for line in capfd.readouterr().err.splitlines() if line.startswith("model_attempt")
    ] == [
        f"model_attempt stage=analysis model={PRIMARY} outcome=succeeded",
        f"model_attempt stage=report model={PRIMARY} outcome=failed error_code=provider_deadline",
    ]


@pytest.mark.parametrize("error", [None, BrokenPipeError, ValueError])
def test_broken_stderr_preserves_recovered_report(generate, monkeypatch, error, capfd):
    stream = Mock(write=Mock(side_effect=error), fileno=Mock(side_effect=error)) if error else None
    monkeypatch.setattr("sys.stderr", stream)
    calls, metadata = generate([analysis(), rejected(503), answer(GLM)], {})
    assert len(calls) == 3
    assert metadata["resolved_model"] == GLM
    assert metadata["report_plan"] == selection_plan()
    assert capfd.readouterr().out == ""


def test_disabled_retry_stays_on_primary(generate, capfd):
    calls, metadata = generate(
        [analysis(), httpx.Response(503), answer(PRIMARY)], {REPORT: "off", ANALYSIS: "off"}
    )
    assert [c["model"] for c in calls] == [PRIMARY] * 3
    assert metadata["resolved_model"] == PRIMARY
    assert metadata["route_provenance"]["attempts"]
    assert "model_attempt" not in capfd.readouterr().err


@pytest.mark.parametrize("rejection", [rejected(503), rejected(429)])
def test_analysis_fallback_does_not_switch_report(generate, rejection):
    calls, metadata = generate(
        [rejection, analysis(SECONDARY), answer(PRIMARY)], {ANALYSIS: ALTERNATE}
    )
    assert [c["model"] for c in calls] == [PRIMARY, SECONDARY, PRIMARY]
    assert metadata["resolved_model"] == PRIMARY
    assert metadata["route_provenance"]["used_fallback"]
    failure = metadata["route_provenance"]["attempts"][0]
    assert failure["error_code"] == (
        "provider_unavailable" if rejection.status_code == 503 else "provider_rate_limit"
    )


@pytest.mark.parametrize(
    "rejection",
    [
        httpx.Response(503),
        httpx.Response(429),
        httpx.Response(200, json={"error": {"code": 503}}),
        httpx.Response(429, json={"error": {"code": 503}}),
        httpx.Response(429, json={"error": {"code": "429"}}),
        httpx.Response(429, json={"error": {"code": "429", "metadata": {"status": 401}}}),
        httpx.Response(429, json={"error": {"code": 429, "metadata": {"status_code": 402}}}),
        httpx.Response(429, json={"error": {"code": 429}, "usage": {"cost": 0}}),
        httpx.Response(429, json={"error": {"code": 429}, "choices": []}),
        httpx.Response(429, json={"error": {"code": 429}, "output": "partial"}),
        httpx.Response(429, content=b'{"error":{"code":403,"code":429}}'),
        httpx.Response(200, json={"choices": [{"error": {"code": 503}}], "usage": {"cost": 0}}),
        httpx.Response(401),
        httpx.Response(402),
        httpx.Response(403),
        httpx.Response(408),
        httpx.Response(504),
        httpx.ReadTimeout("private"),
        httpx.ConnectError("private"),
        httpx.Response(200, text="private"),
        httpx.Response(200, json={"error": {"code": "private"}}),
        httpx.Response(429, json={"error": {"code": 402}}),
        httpx.Response(
            200, json={"error": {"code": 401, "metadata": {"error_type": "provider_overloaded"}}}
        ),
        httpx.Response(200, json={"error": {"code": 429}, "choices": [{"error": {"code": 402}}]}),
        httpx.Response(200, json={"choices": [{"error": {"code": 503}}, {"error": {"code": 403}}]}),
        httpx.Response(200, json={"error": {"code": 503, "type": "private"}}),
        httpx.Response(
            200,
            json={
                "model": PRIMARY,
                "choices": [
                    {
                        "finish_reason": "error",
                        "error": {"code": 429},
                        "message": {"refusal": "private"},
                    }
                ],
            },
        ),
        answer("other/model:free"),
    ],
)
@pytest.mark.parametrize("options", [{}, {REPORT: ALTERNATE}])
def test_ambiguous_denied_invalid_or_conflicting_failure_stops(generate, rejection, options):
    calls, metadata = generate([analysis(), rejection], options)
    assert len(calls) == 2
    assert metadata["outcome"] == "fallback_refused"
    assert metadata["resolved_model"] == ""
    assert "private" not in json.dumps(metadata)


@pytest.mark.parametrize(
    "last, reason",
    [
        (httpx.Response(429), "provider_rate_limit"),
        (answer(PRIMARY), "provider_provenance"),
        (answer(SECONDARY, "{}"), "report_quality"),
    ],
)
def test_alternate_cannot_bypass_exhaustion_identity_or_grounding(generate, last, reason):
    calls, metadata = generate([analysis(), rejected(503), last], {REPORT: ALTERNATE})
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY, SECONDARY]
    assert metadata["outcome"] == "fallback_refused"
    assert metadata["refusal_category"] == reason
    assert metadata["resolved_model"] == ""
    assert metadata["report_plan"] is None


@pytest.mark.parametrize(
    "model, alternate",
    [
        ("openrouter/" + PRIMARY, "openrouter/google/gemini-4-argon"),
        ("openrouter/" + PRIMARY, "openrouter/openrouter/free"),
        ("openrouter/" + PRIMARY, ALTERNATE + ":online"),
        ("openrouter/" + PRIMARY, "openrouter/" + GLM + ":online"),
        ("openrouter/" + PRIMARY, "OFF"),
        (ALTERNATE, "openrouter/" + GLM),
        ("openrouter/" + PRIMARY, "openrouter/" + PRIMARY),
        (ALTERNATE, ALTERNATE),
        ("openrouter/google/gemini-4-argon", ALTERNATE),
    ],
)
def test_route_configuration_is_exact_before_feed_or_key_access(model, alternate):
    with pytest.raises(ValueError):
        load_cli_module().validate_runtime_config({ANALYSIS: alternate}, model=model)


@pytest.mark.parametrize("last", [answer(GLM, "{}"), rejected(), answer(SECONDARY)])
def test_default_backup_cannot_retry_or_switch_identity(generate, last):
    calls, metadata = generate([analysis(), rejected(), last], {})
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY, GLM]
    assert metadata["outcome"] == "fallback_refused"
    assert metadata["report_plan"] is None


def test_correction_has_no_new_route_budget(generate):
    calls, metadata = generate([analysis(), answer(PRIMARY, "{}"), rejected()], {REPORT: ALTERNATE})
    assert [c["model"] for c in calls] == [PRIMARY] * 3
    assert metadata["refusal_category"] == "provider_rate_limit"


def test_same_service_starts_fresh_within_one_deadline(monkeypatch):
    monkeypatch.setattr("services.model_service.settings.openrouter_api_key", "synthetic")
    service = GRCModelService(
        model_name="openrouter/" + PRIMARY,
        max_tokens=16000,
        fallback_models={GenerationMode.TEXT: FREE_ULTRA},
        model_deadline=5,
    )
    calls = []

    def respond(request):
        calls.append((json.loads(request.content)["model"], request.extensions["timeout"]["read"]))
        return rejected() if len(calls) % 2 else analysis(SECONDARY)

    service.client.clock = lambda: float(len(calls))
    service.client.transport = httpx.MockTransport(respond)

    async def invoke():
        return await service._invoke(system_prompt="test", user_prompt="test", title="test")

    for _ in range(2):
        assert asyncio.run(invoke()).resolved_model == SECONDARY
    with pytest.raises(OpenRouterError, match="budget"):
        asyncio.run(invoke())
    assert calls == [(PRIMARY, 5), (SECONDARY, 4), (PRIMARY, 3), (SECONDARY, 2), (PRIMARY, 1)]
    assert len(service.route_attempts) == len(calls)


@pytest.mark.parametrize("usage", [{"cost": 0.01}, {"completion_tokens": 16001}, {"cost": False}])
@pytest.mark.parametrize("model, options", [(GLM, {}), (SECONDARY, {REPORT: ALTERNATE})])
def test_secondary_must_respect_base_tokens_and_zero_price(generate, usage, model, options):
    payload = answer(model).json()
    payload["usage"] = usage
    calls, metadata = generate([analysis(), rejected(), httpx.Response(200, json=payload)], options)
    assert len(calls) == 3
    assert metadata["outcome"] == "fallback_refused"
    assert not metadata["resolved_model"]


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(503, text="temporarily unavailable"),
        httpx.Response(429, json={"error": {"code": 429}, "user_id": "private"}),
    ],
)
def test_scalar_or_decorated_http_failure_allows_only_legacy_retry(generate, response):
    calls, metadata = generate([analysis(), response, answer(PRIMARY)], {REPORT: "off"})
    assert [c["model"] for c in calls] == [PRIMARY] * 3
    assert metadata["resolved_model"] == PRIMARY
    calls, metadata = generate([analysis(), response], {REPORT: ALTERNATE})
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY]
    assert metadata["outcome"] == "fallback_refused"
    assert "private" not in json.dumps(metadata)


@pytest.mark.parametrize("enabled", [REPORT, ANALYSIS])
@pytest.mark.parametrize(
    "failure",
    [
        httpx.Response(503),
        httpx.ReadTimeout("private"),
        httpx.Response(200, text="invalid"),
    ],
)
def test_each_primary_send_is_recorded_when_only_other_purpose_has_fallback(
    generate, enabled, failure
):
    responses = [analysis(), answer(PRIMARY)]
    index = 0 if enabled == REPORT else 1
    responses.insert(index, failure)
    calls, metadata = generate(responses, {ANALYSIS if enabled == REPORT else REPORT: "off"})
    attempts = metadata["route_provenance"]["attempts"]
    assert [a["selected_model"] for a in attempts] == [c["model"] for c in calls] == [PRIMARY] * 3
    expected = [("analysis", "succeeded"), ("report", "succeeded")]
    expected.insert(index, (expected[index][0], "failed"))
    assert [(a["purpose"], a["outcome"]) for a in attempts] == expected
    assert attempts[index]["retryable"]
    assert not metadata["route_provenance"]["used_fallback"]


@pytest.mark.parametrize(
    "payload",
    [
        {"error": {"code": 402}, "user_id": "private"},
        {"error": {"code": 429}, "metadata": {"status_code": 402}},
    ],
)
def test_decorated_http_failure_with_denial_cannot_retry_primary(generate, payload):
    refusal = httpx.Response(429, json=payload)
    calls, metadata = generate([analysis(), refusal], {})
    assert len(calls) == 2
    assert metadata["refusal_category"] == "provider_quota"


@pytest.mark.parametrize("model", [PRIMARY, SECONDARY])
@pytest.mark.parametrize(
    "native_reason",
    ["content_filter", "SAFETY", "refusal", "error", "MAX_TOKENS", "length"],
)
def test_native_failure_overrides_normalized_stop_without_replay(generate, model, native_reason):
    payload = answer(model).json()
    payload["choices"][0]["native_finish_reason"] = native_reason
    responses = [analysis()]
    if model == SECONDARY:
        responses.append(rejected())
    responses.append(httpx.Response(200, json=payload))
    calls, metadata = generate(responses, {REPORT: ALTERNATE})
    assert len(calls) == len(responses)
    assert metadata["outcome"] == "fallback_refused"
    assert metadata["resolved_model"] == ""
    assert metadata["report_plan"] is None
    assert metadata["route_provenance"]["attempts"][-1]["outcome"] == "failed"


@pytest.mark.parametrize(
    "refusal",
    [
        {"refusal": "private"},
        {"type": "refusal"},
        {
            "content": [
                {"type": "text", "text": "No articles selected"},
                {"type": "refusal", "refusal": "private"},
            ]
        },
    ],
)
def test_mixed_refusal_cannot_become_successful_analysis(generate, refusal):
    payload = analysis().json()
    payload["choices"][0]["message"].update(refusal)
    calls, metadata = generate([httpx.Response(200, json=payload)], {ANALYSIS: ALTERNATE})
    assert len(calls) == 1
    assert metadata["outcome"] == "fallback_refused"
    assert "private" not in json.dumps(metadata)


def test_matching_native_stop_allows_routed_completion(generate):
    payload = answer(PRIMARY).json()
    payload.update(status="completed", finish_reason="stop")
    payload["choices"][0]["native_finish_reason"] = "STOP"
    payload["choices"][0]["message"].update(type="text", native_finish_reason="end_turn")
    calls, metadata = generate([analysis(), httpx.Response(200, json=payload)], {REPORT: ALTERNATE})
    assert len(calls) == 2
    assert metadata["resolved_model"] == PRIMARY


@pytest.mark.parametrize("location", ["response", "choice", "message"])
@pytest.mark.parametrize(
    "conflict",
    [
        {"native_finish_reason": "content_filter"},
        {"finish_reason": "length"},
        {"type": "refusal"},
        {"type": "ERROR"},
        {"type": "content_filter"},
        {"content_filter": {"blocked": True}},
        {"status": "incomplete"},
        {"status_code": 403},
        {"refusal": ""},
    ],
)
def test_alternate_cannot_override_conflicting_signals(generate, location, conflict):
    payload = answer(SECONDARY).json()
    choice = payload["choices"][0]
    part = {"response": payload, "choice": choice, "message": choice["message"]}[location]
    part.update(conflict)
    calls, metadata = generate(
        [analysis(), rejected(503), httpx.Response(200, json=payload)], {REPORT: ALTERNATE}
    )
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY, SECONDARY]
    assert metadata["outcome"] == "fallback_refused"
    assert metadata["resolved_model"] == ""
    assert metadata["report_plan"] is None
    assert metadata["route_provenance"]["attempts"][-1]["outcome"] == "failed"


def test_partial_http_status_cannot_confirm_a_routed_completion(generate):
    calls, metadata = generate(
        [analysis(), httpx.Response(206, json=answer(PRIMARY).json())], {REPORT: ALTERNATE}
    )
    assert len(calls) == 2
    assert metadata["outcome"] == "fallback_refused"
