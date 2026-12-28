"""Exercise the direct report command with a local feed and scripted completions."""

import asyncio
from contextvars import ContextVar
import json
from typing import Any
from unittest.mock import Mock

import httpx
import pytest

from core import workflow
from services.model_service import GRCModelService
from services.openrouter_client import FREE_ULTRA, GenerationMode, OpenRouterError
from test_generate_report_cli import load_cli_module
from test_report_evidence import SOURCE, selection_plan

PAID = "deepseek/deepseek-v4.1-flash-1214"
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

    def run(responses, options, *, clock=None):
        calls = []

        def respond(request):
            assert str(request.url) == "https://openrouter.ai/api/v1/chat/completions"
            calls.append(json.loads(request.content))
            result = responses[len(calls) - 1]
            if isinstance(result, Exception):
                raise result
            return result

        def service(**kwargs):
            model_service = GRCModelService(transport=httpx.MockTransport(respond), **kwargs)
            if clock is not None:
                model_service.client.clock = clock
            return model_service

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


def test_explicit_free_overrides_recover_both_stages_independently(generate, capfd):
    options = {ANALYSIS: "openrouter/" + GLM, REPORT: "openrouter/" + GLM}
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


def paid_answer(*, analysis_stage=False, text=None):
    payload = (analysis(PAID) if analysis_stage else answer(PAID, text)).json()
    payload["provider"] = "DigitalOcean"
    payload["usage"] = {
        "prompt_tokens": 2000,
        "completion_tokens": 1000,
        "total_tokens": 3000,
        "cost": 0.0008,
        "is_byok": False,
        "completion_tokens_details": {"reasoning_tokens": 100},
        "server_tool_use": {"web_search_requests": 0},
        "cost_details": {
            "upstream_inference_cost": 0.0009,
            "upstream_inference_prompt_cost": 0.0003,
            "upstream_inference_completions_cost": 0.0006,
            "server_tool_cost": 0,
        },
    }
    return httpx.Response(200, json=payload)


@pytest.mark.parametrize(
    "options",
    [{}, {ANALYSIS: "", REPORT: ""}, {ANALYSIS: " ", REPORT: " "}],
)
def test_lightning_defaults_recover_both_stages_independently(generate, options, capfd):
    calls, metadata = generate(
        [rejected(), paid_answer(analysis_stage=True), rejected(503), paid_answer()], options
    )
    assert [(c["model"], c["max_tokens"]) for c in calls] == [
        (PRIMARY, 16000),
        (PAID, 16000),
        (PRIMARY, 32000),
        (PAID, 16000),
    ]
    for primary, backup in zip(calls[::2], calls[1::2]):
        assert set(primary["provider"]["max_price"].values()) == {0}
        assert backup == {
            "model": PAID,
            "messages": primary["messages"],
            "max_tokens": 16000,
            "stream": False,
            "reasoning": {"effort": "low", "exclude": True},
            "provider": {
                "only": ["digitalocean"],
                "allow_fallbacks": False,
                "require_parameters": True,
                "zdr": True,
                "data_collection": "deny",
                "max_price": {"prompt": 0.15, "completion": 0.6, "request": 0, "image": 0},
            },
        }
    assert metadata["report_plan"] == selection_plan()
    assert [
        line for line in capfd.readouterr().err.splitlines() if line.startswith("model_attempt")
    ] == [
        f"model_attempt stage=analysis model={PRIMARY} outcome=failed error_code=provider_rate_limit",
        f"model_attempt stage=analysis model={PAID} outcome=succeeded",
        f"model_attempt stage=report model={PRIMARY} outcome=failed error_code=provider_unavailable",
        f"model_attempt stage=report model={PAID} outcome=succeeded",
    ]
    assert metadata["resolved_model"] == PAID
    provenance = metadata["route_provenance"]
    assert provenance["used_fallback"]
    assert provenance["actual_models"] == [PAID]
    assert [(a["purpose"], a["selected_model"]) for a in provenance["attempts"]] == [
        ("analysis", PRIMARY),
        ("analysis", PAID),
        ("report", PRIMARY),
        ("report", PAID),
    ]


def test_explicit_ultra_does_not_change_other_default(generate):
    calls, metadata = generate(
        [rejected(), analysis(SECONDARY), rejected(), paid_answer()], {ANALYSIS: ALTERNATE}
    )
    assert [c["model"] for c in calls] == [PRIMARY, SECONDARY, PRIMARY, PAID]
    assert metadata["route_provenance"]["actual_models"] == [SECONDARY, PAID]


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
    calls, metadata = generate(
        [analysis(), rejected(503), answer(GLM)], {REPORT: "openrouter/" + GLM}
    )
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


@pytest.mark.parametrize(
    "last", [paid_answer(text="{}"), rejected(), answer(SECONDARY), httpx.ReadTimeout("private")]
)
def test_default_backup_cannot_retry_or_switch_identity(generate, last):
    calls, metadata = generate([analysis(), rejected(), last], {})
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY, PAID]
    assert metadata["outcome"] == "fallback_refused"
    assert metadata["report_plan"] is None


@pytest.mark.parametrize("options", [{}, {REPORT: ALTERNATE}])
def test_correction_has_no_new_route_budget(generate, options):
    calls, metadata = generate([analysis(), answer(PRIMARY, "{}"), rejected()], options)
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
@pytest.mark.parametrize(
    "model, options", [(GLM, {REPORT: "openrouter/" + GLM}), (SECONDARY, {REPORT: ALTERNATE})]
)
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


@pytest.mark.parametrize(
    "field", ["prompt_tokens", "completion_tokens", "total_tokens", "cost", "is_byok"]
)
def test_paid_backup_requires_measured_usage(generate, field):
    payload = paid_answer().json()
    del payload["usage"][field]
    calls, metadata = generate([analysis(), rejected(), httpx.Response(200, json=payload)], {})
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY, PAID]
    assert metadata["outcome"] == "fallback_refused"


@pytest.mark.parametrize(
    "location, fields",
    [
        ("response", {"provider": "DigitalOcean/other"}),
        ("response", {"provider": None}),
        ("response", {"model": PAID + ":free"}),
        ("response", {"usage": None}),
        ("response", {"service_tier": "priority"}),
        ("response", {"is_byok": True}),
        ("choice", {"native_finish_reason": "length"}),
        ("choice", {"finish_reason": "tool_calls"}),
        ("message", {"tool_calls": [{"function": "private"}]}),
        ("message", {"refusal": ""}),
        ("usage", {"prompt_tokens": True}),
        ("usage", {"prompt_tokens": 0, "total_tokens": 1000, "cost": 0}),
        ("usage", {"prompt_tokens": 1048577, "total_tokens": 1049577}),
        ("usage", {"completion_tokens": 16001, "total_tokens": 18001}),
        ("usage", {"total_tokens": 2999}),
        ("usage", {"is_byok": True}),
        ("usage", {"tool_cost": 0.0001}),
        ("usage", {"prompt_tokens_details": {"audio_tokens": 22}}),
        ("usage", {"completion_tokens_details": {"image_tokens": 1}}),
        ("usage", {"completion_tokens_details": {"reasoning_tokens": 1001}}),
        ("response", {"server_tool_use": {"web_search_requests": 1}}),
        ("usage", {"server_tool_use": {"web_search_requests": 1}}),
        ("usage", {"cost_details": {"upstream_inference_cost": 1}}),
        ("usage", {"cost_details": {"upstream_inference_prompt_cost": 0.00031}}),
        ("usage", {"cost_details": {"server_tool_cost": 0.00001}}),
        ("usage", {"cost": 0.000900001}),
        ("usage", {"cost": 0.18}),
        ("usage", {"cost": -1}),
        ("usage", {"cost": False}),
        ("usage", {"cost": "0"}),
        ("usage", {"cost": float("nan")}),
        ("usage", {"cost": float("inf")}),
    ],
)
def test_paid_backup_refuses_ambiguous_or_unbudgeted_output(generate, location, fields):
    payload = paid_answer().json()
    choice = payload["choices"][0]
    part = {
        "response": payload,
        "usage": payload["usage"],
        "choice": choice,
        "message": choice["message"],
    }[location]
    part.update(fields)
    response = httpx.Response(200, content=json.dumps(payload).encode())
    calls, metadata = generate([analysis(), rejected(), response], {})
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY, PAID]
    assert metadata["outcome"] == "fallback_refused"
    assert metadata["report_plan"] is None
    assert metadata["route_provenance"]["attempts"][-1]["outcome"] == "failed"
    assert "private" not in json.dumps(metadata)


def test_paid_backup_cannot_be_triggered_by_model_name_alone(monkeypatch):
    monkeypatch.setattr("services.model_service.settings.openrouter_api_key", "synthetic")
    calls = []

    def respond(request):
        calls.append(json.loads(request.content))
        return answer(PAID)

    service = GRCModelService(
        model_name="openrouter/" + PAID, transport=httpx.MockTransport(respond)
    )
    asyncio.run(service._invoke(system_prompt="a", user_prompt="b", title="test"))
    assert set(calls[0]["provider"]["max_price"].values()) == {0}


@pytest.mark.parametrize("limit", ["deadline", "endpoint", "context", "attachment", "price"])
def test_paid_backup_refuses_before_second_send(monkeypatch, limit):
    monkeypatch.setattr("services.model_service.settings.openrouter_api_key", "synthetic")
    config = load_cli_module().validate_runtime_config({})
    calls = []

    def respond(request):
        calls.append(json.loads(request.content)["model"])
        return rejected()

    service = GRCModelService(
        model_name="openrouter/" + PRIMARY,
        max_tokens=16000,
        fallback_models=config.fallback_models,
        transport=httpx.MockTransport(respond),
        model_deadline=1,
    )
    service.client.clock = lambda: float(len(calls)) if limit == "deadline" else 0
    if limit == "endpoint":
        service.client.base_url = "https://invalid.example/api/v1"
    if limit == "price":
        monkeypatch.setattr("services.model_route.BACKUP_CAP_USD", 0.16688)
    prompt: Any = {"context": "a" * 1048576, "attachment": [{"type": "image"}]}.get(limit, "test")
    with pytest.raises(OpenRouterError):
        asyncio.run(service._invoke(system_prompt="test", user_prompt=prompt, title="test"))
    assert calls == [PRIMARY]
    assert len(service.route_attempts) == 1


def test_paid_backup_allows_exact_ceiling_and_slug(generate):
    payload = paid_answer().json()
    payload["provider"] = "digitalocean"
    payload["usage"].update(
        prompt_tokens=1,
        total_tokens=1001,
        cost=0.00060015,
        prompt_tokens_details={"cached_tokens": 0, "audio_tokens": 0},
        cost_details={"upstream_inference_cost": None},
    )
    calls, metadata = generate([analysis(), rejected(), httpx.Response(200, json=payload)], {})
    assert len(calls) == 3
    assert metadata["report_plan"] == selection_plan()


@pytest.mark.parametrize(
    "origin", ["forged", "non_lightning", "other_stage", "other_prompt", "reused"]
)
def test_rejection_object_cannot_authorize_another_request(monkeypatch, origin):
    monkeypatch.setattr("services.model_service.settings.openrouter_api_key", "synthetic")
    calls = []
    prior = OpenRouterError("synthetic", retryable=True, rejection_reason="provider_rate_limit")

    def respond(request):
        selected = json.loads(request.content)["model"]
        calls.append(selected)
        if selected == PAID:
            return paid_answer(analysis_stage=True)
        if len(calls) == 1 and origin != "forged":
            return rejected()
        raise prior

    config = load_cli_module().validate_runtime_config({})
    service = GRCModelService(
        model_name="openrouter/" + PRIMARY,
        fallback_models=config.fallback_models,
        transport=httpx.MockTransport(respond),
    )

    async def invoke():
        return await service._invoke(system_prompt="test", user_prompt="first", title="test")

    if origin == "reused":
        received = []
        original = service.client._decode_payload

        def observe(response):
            try:
                return original(response)
            except OpenRouterError as rejection:
                received.append(rejection)
                raise

        monkeypatch.setattr(service.client, "_decode_payload", observe)
        record = service.route_attempts
        assert asyncio.run(invoke()).resolved_model == PAID
        assert [a.selected_model for a in record] == [PRIMARY, PAID]
        prior = received[0]
    elif origin != "forged":
        from services.openrouter_client import FREE_LIGHTNING

        with pytest.raises(OpenRouterError) as caught:
            asyncio.run(
                service.client.generate(
                    system_prompt="test",
                    user_prompt="second" if origin == "other_prompt" else "first",
                    model=FREE_ULTRA if origin == "non_lightning" else FREE_LIGHTNING,
                    title="test",
                    mode=(
                        GenerationMode.REPORT_PLAN
                        if origin == "other_stage"
                        else GenerationMode.TEXT
                    ),
                    single_free_attempt=True,
                )
            )
        prior = caught.value
        assert prior.rejection_reason == "provider_rate_limit"

    before = len(calls)
    with pytest.raises(OpenRouterError):
        asyncio.run(invoke())
    assert calls[before:] == [PRIMARY]


def test_gateway_cannot_spend_a_caller_supplied_rejection():
    from services.openrouter_client import OpenRouterClient, PAID_BACKUP

    calls = []

    def respond(request):
        calls.append(request)
        return paid_answer()

    client = OpenRouterClient(
        api_key="synthetic", max_tokens=16000, transport=httpx.MockTransport(respond)
    )
    supplied: dict[str, Any] = {
        "backup_after": OpenRouterError(
            "synthetic", sent=True, rejection_reason="provider_rate_limit"
        )
    }
    with pytest.raises(TypeError, match="backup_after"):
        asyncio.run(
            client.generate(
                model=PAID_BACKUP,
                system_prompt="test",
                user_prompt="test",
                title="test",
                **supplied,
            )
        )
    assert calls == []


@pytest.mark.parametrize("case", ["non_lightning", "legacy_retry", "one_attempt"])
def test_backup_needs_routed_lightning_with_a_spare_attempt(case):
    from services.openrouter_client import FREE_LIGHTNING, OpenRouterClient, PAID_BACKUP

    calls = []

    def respond(request):
        calls.append(json.loads(request.content)["model"])
        return rejected()

    client = OpenRouterClient(
        api_key="synthetic",
        max_tokens=16000,
        max_attempts=1 if case == "one_attempt" else 2,
        transport=httpx.MockTransport(respond),
    )
    with pytest.raises(OpenRouterError if case == "one_attempt" else ValueError):
        asyncio.run(
            client.generate(
                model=FREE_ULTRA if case == "non_lightning" else FREE_LIGHTNING,
                system_prompt="test",
                user_prompt="test",
                title="test",
                fallback_on_rejection=PAID_BACKUP,
                single_free_attempt=case != "legacy_retry",
            )
        )
    assert calls == ([PRIMARY] if case == "one_attempt" else [])


def failure_lines(capfd):
    return [
        line for line in capfd.readouterr().err.splitlines() if line.startswith("model_failure")
    ]


def parse_model_failure(line: str) -> dict[str, str]:
    prefix, *parts = line.split()
    assert prefix == "model_failure"
    return dict(part.split("=", 1) for part in parts)


@pytest.mark.parametrize(
    "failure,dispatch,http_status,stage,detail",
    [
        (httpx.ReadTimeout("private"), "unknown", "none", "transport_timeout", "deadline"),
        (
            OpenRouterError("private", sent=False, rejection_reason="provider_rate_limit"),
            "unknown",
            "none",
            "unknown",
            "none",
        ),
        (
            httpx.Response(503, json={"error": {"code": 503}, "usage": {"cost": 0}}),
            "response_observed",
            "503",
            "http_error",
            "conflicting_fields",
        ),
        (
            answer(PAID, "private"),
            "response_observed",
            "200",
            "provenance",
            "model_mismatch",
        ),
    ],
)
def test_retained_failure_does_not_infer_completion(
    generate, capfd, failure, dispatch, http_status, stage, detail
):
    calls, metadata = generate([analysis(), failure], {})
    assert [call["model"] for call in calls] == [PRIMARY, PRIMARY]
    assert metadata["outcome"] == "fallback_refused"
    (line,) = failure_lines(capfd)
    assert line.startswith(
        f"model_failure phase=report_plan leg=primary dispatch={dispatch} completion=unknown "
        "alternate_reason=no_confirmed_rejection elapsed_ms="
    )
    assert line.endswith(
        f" http_status={http_status} failure_stage={stage} failure_detail={detail}"
    )
    assert "private" not in line


@pytest.mark.parametrize(
    "responses,options,phase,leg,reason,http_status,detail",
    [
        (
            [analysis(), answer(PRIMARY, "{}"), rejected()],
            {},
            "report_correction",
            "primary",
            "correction",
            "429",
            "provider_rate_limit",
        ),
        (
            [rejected(), rejected()],
            {ANALYSIS: "off"},
            "analysis",
            "primary",
            "unconfigured",
            "429",
            "provider_rate_limit",
        ),
        (
            [analysis(), rejected(), rejected(503)],
            {},
            "report_plan",
            "alternate",
            "alternate_exhausted",
            "503",
            "provider_unavailable",
        ),
    ],
)
def test_retained_rejection(
    generate, capfd, responses, options, phase, leg, reason, http_status, detail
):
    calls, metadata = generate(responses, options)
    assert len(calls) == len(responses)
    assert metadata["outcome"] == "fallback_refused"
    (line,) = failure_lines(capfd)
    assert line.startswith(
        f"model_failure phase={phase} leg={leg} dispatch=response_observed "
        f"completion=rejection_confirmed alternate_reason={reason} elapsed_ms="
    )
    assert line.endswith(
        f" http_status={http_status} failure_stage=http_error failure_detail={detail}"
    )


def test_failure_timing_resets_on_switch_without_consuming_budget_clock(
    generate, capfd, monkeypatch
):
    # The enforcement clock is read exactly once for each send.
    clock = Mock(side_effect=[100.0, 120.0, 150.0])
    # Observations use a different monotonic origin from the deadline clock.
    monkeypatch.setattr(
        "services.openrouter_client.monotonic", Mock(side_effect=[5, 25, 55, 62.25])
    )
    calls, metadata = generate([analysis(), rejected(), TimeoutError("private")], {}, clock=clock)
    assert [c["model"] for c in calls] == [PRIMARY, PRIMARY, PAID]
    assert metadata["refusal_category"] == "provider_deadline"
    assert clock.call_count == 3
    (line,) = failure_lines(capfd)
    assert line == (
        "model_failure phase=report_plan leg=alternate dispatch=unknown completion=unknown "
        "alternate_reason=alternate_exhausted elapsed_ms=7250 remaining_ms=1502750 "
        "http_status=none failure_stage=transport_timeout failure_detail=deadline"
    )


@pytest.mark.parametrize("budget", [True, False])
def test_unsent_alternate_is_no_attempt(generate, capfd, monkeypatch, budget):
    if not budget:
        monkeypatch.setattr("services.model_route.BACKUP_CAP_USD", 0.16688)
    clock = Mock(side_effect=[100.0, 120.0, 1660.0])
    monkeypatch.setattr("services.openrouter_client.monotonic", lambda: 1661.0 if budget else 125.0)
    calls, metadata = generate([analysis(), rejected()], {}, clock=clock)
    assert len(calls) == len(metadata["route_provenance"]["attempts"]) == 2
    (line,) = failure_lines(capfd)
    reason = "budget_exhausted" if budget else "preflight_refused"
    assert line.startswith(
        "model_failure phase=report_plan leg=alternate dispatch=not_sent "
        f"completion=not_started alternate_reason={reason} "
    )
    expected_tail = (
        "remaining_ms=0 http_status=none failure_stage=preflight failure_detail=budget_exhausted"
        if budget
        else "elapsed_ms=unknown remaining_ms=unknown "
        "http_status=none failure_stage=preflight failure_detail=preflight_refused"
    )
    assert line.endswith(expected_tail)


@pytest.mark.parametrize("value", [float("nan"), -1, 1e300, RuntimeError("private")])
def test_diagnostic_clock_failure_is_isolated(generate, monkeypatch, capfd, value):
    monkeypatch.setattr("services.openrouter_client.monotonic", Mock(side_effect=[100, value]))
    calls, metadata = generate([httpx.ConnectError("private")], {}, clock=lambda: 100)
    assert len(calls) == 1
    assert metadata["refusal_category"] == "unclassified_provider_failure"
    (line,) = failure_lines(capfd)
    assert line == (
        "model_failure phase=analysis leg=primary dispatch=unknown completion=unknown "
        "alternate_reason=no_confirmed_rejection elapsed_ms=unknown remaining_ms=unknown "
        "http_status=none failure_stage=transport_error failure_detail=request_error"
    )


def test_retained_diagnostics_are_best_effort(generate, monkeypatch):
    monkeypatch.setattr("sys.stderr", Mock(fileno=Mock(side_effect=BrokenPipeError)))
    calls, metadata = generate([httpx.ReadTimeout("private")], {})
    assert len(calls) == 1
    assert metadata["outcome"] == "fallback_refused"


def test_no_failure_line_after_recovery_or_validation_failure(generate, capfd):
    for response in (paid_answer(), paid_answer(text="{}")):
        calls, _ = generate([analysis(), rejected(), response], {})
        assert len(calls) == 3
        assert failure_lines(capfd) == []


def test_diagnostics_leave_requests_and_metadata_unchanged(generate, monkeypatch, capfd):
    def run():
        return generate([analysis(), httpx.ReadTimeout("private\n::warning::secret")], {})

    fixed = Mock(now=Mock(return_value=workflow._utc_now()))
    monkeypatch.setattr(workflow, "datetime", fixed)
    monkeypatch.setattr("services.model_service.datetime", fixed)
    observed = run()
    error_output = capfd.readouterr().err
    assert "model_failure" in error_output
    assert all(
        value not in error_output
        for value in ("private", "::warning::", "secret", "synthetic", SOURCE["title"])
    )
    disabled: ContextVar[None] = ContextVar("disabled", default=None)
    monkeypatch.setattr("services.model_service.model_failure", disabled)
    monkeypatch.setattr("services.openrouter_client.model_failure", disabled)
    assert run() == observed
    assert failure_lines(capfd) == []


ROUTING = "GRC_STAGE_ROUTING"


def test_workflow_requests_paid_report_first_with_existing_caps(generate):
    calls, metadata = generate([analysis(), paid_answer()], {ROUTING: "on"})
    assert [c["model"] for c in calls] == [PRIMARY, PAID]
    _, baseline = calls
    fallback, _ = generate([analysis(), rejected(), paid_answer()], {ROUTING: "off"})
    assert baseline == fallback[-1]
    assert metadata["report_plan"] == selection_plan()
    assert metadata["requested_model"] == "openrouter/" + PRIMARY
    assert metadata["resolved_model"] == PAID
    provenance = metadata["route_provenance"]
    assert provenance["requested_models"] == [PRIMARY, PAID]
    assert not provenance["used_fallback"]
    assert [
        (a["purpose"], a["requested_model"], a["selected_model"], a["actual_model"])
        for a in provenance["attempts"]
    ] == [("analysis", PRIMARY, PRIMARY, PRIMARY), ("report", PAID, PAID, PAID)]


@pytest.mark.parametrize("status", [429, 503])
def test_proactive_does_not_spend_analysis_backup_on_report(generate, status):
    calls, metadata = generate(
        [rejected(status), paid_answer(analysis_stage=True), paid_answer()], {ROUTING: "on"}
    )
    assert [c["model"] for c in calls] == [PRIMARY, PAID, PAID]
    assert metadata["route_provenance"]["used_fallback"]
    assert metadata["resolved_model"] == PAID


@pytest.mark.parametrize("option", ["off", ALTERNATE])
def test_proactive_honors_explicit_report_override(generate, option):
    calls, metadata = generate(
        [analysis(), rejected(), answer(PRIMARY if option == "off" else SECONDARY)],
        {ROUTING: "on", REPORT: option},
    )
    assert [c["model"] for c in calls] == [
        PRIMARY,
        PRIMARY,
        PRIMARY if option == "off" else SECONDARY,
    ]
    assert metadata["analysis_mode"] == "model"


@pytest.mark.parametrize(
    "fault",
    ["model", "provider", "usage", "price", "tools", "partial", "quality", "timeout", "rejected"],
)
def test_proactive_paid_failure_retains_without_replay(generate, fault):
    body = paid_answer().json()
    if fault == "model":
        body["model"] = PRIMARY
    elif fault == "provider":
        body["provider"] = "Other"
    elif fault == "usage":
        del body["usage"]
    elif fault == "price":
        body["usage"]["cost"] = 0.18
    elif fault == "tools":
        body["choices"][0]["message"]["tool_calls"] = [{"name": "unused"}]
    elif fault == "partial":
        body["choices"][0]["finish_reason"] = "length"
    elif fault == "quality":
        body["choices"][0]["message"]["content"] = "{}"
    result = {"timeout": httpx.ReadTimeout("unknown"), "rejected": rejected()}.get(
        fault, httpx.Response(200, json=body)
    )
    calls, metadata = generate([analysis(), result], {ROUTING: "on"})
    assert [c["model"] for c in calls] == [PRIMARY, PAID]
    assert metadata["analysis_mode"] == "fallback"
    assert not metadata["resolved_model"]
    attempts = metadata["route_provenance"]["attempts"]
    assert len(attempts) == 2 and attempts[-1]["requested_model"] == PAID
    if fault == "quality":
        assert "after retry" not in metadata["fallback_reason"]


def test_stage_policy_configuration_is_explicit():
    cli = load_cli_module()
    with pytest.raises(ValueError, match=ROUTING):
        cli.validate_runtime_config({ROUTING: "yes"})
    with pytest.raises(ValueError, match="16000"):
        cli.validate_runtime_config({ROUTING: "on"})
    assert not cli.validate_runtime_config({}).stage_routing
    assert not cli.validate_runtime_config({ROUTING: "off"}).stage_routing
    assert not cli.validate_runtime_config({ROUTING: "on"}, model=ALTERNATE).stage_routing


def circuit_run(generate, tmp_path, admission, responses, **options):
    current = tmp_path / "model-deadlines.json"
    update = tmp_path / "next-model-deadlines.json"
    calls, metadata = generate(
        responses,
        {
            ROUTING: "on",
            "GRC_ADMISSION_KEY": f"run:{admission}",
            "RUNNER_TEMP": str(tmp_path),
            **options,
        },
    )
    if update.exists():
        update.replace(current)
    return [call["model"] for call in calls], metadata


def test_two_analysis_deadlines_divert_only_next_admission(generate, tmp_path):
    for key in (1, 2):
        models, metadata = circuit_run(generate, tmp_path, key, [httpx.ReadTimeout("unknown")])
        assert models == [PRIMARY] and metadata["analysis_mode"] == "fallback"
    models, metadata = circuit_run(
        generate, tmp_path, 3, [paid_answer(analysis_stage=True), paid_answer()]
    )
    assert models == [PAID, PAID]
    assert not metadata["route_provenance"]["used_fallback"]
    assert metadata["route_provenance"]["requested_models"] == [PAID]
    receipt = json.loads((tmp_path / "model-deadlines.json").read_text())
    assert set(receipt) == {"version", "analysis"}
    assert [key for key, _ in receipt["analysis"]] == ["run:1", "run:2"]


def test_open_report_circuit_cannot_reenter_paid_even_on_rejection(generate, tmp_path):
    for key in (1, 2):
        models, _ = circuit_run(generate, tmp_path, key, [analysis(), TimeoutError()])
        assert models == [PRIMARY, PAID]
    for key, result in enumerate(
        [rejected(), httpx.ReadTimeout("unknown"), answer(PRIMARY, "{}")], 3
    ):
        models, metadata = circuit_run(generate, tmp_path, key, [analysis(), result])
        assert models == [PRIMARY, PRIMARY]
        assert metadata["analysis_mode"] == "fallback"
    models, metadata = circuit_run(generate, tmp_path, 6, [analysis(), answer(PRIMARY)])
    assert models == [PRIMARY, PRIMARY]
    assert metadata["resolved_model"] == PRIMARY


@pytest.mark.parametrize(
    "interruption", [rejected(504), httpx.ConnectError("unknown"), analysis(), rejected(503)]
)
def test_only_consecutive_primary_transport_deadlines_count(generate, tmp_path, interruption):
    circuit_run(generate, tmp_path, 1, [TimeoutError()])
    circuit_run(generate, tmp_path, 2, [interruption, TimeoutError()])
    circuit_run(generate, tmp_path, 3, [TimeoutError()])
    models, _ = circuit_run(generate, tmp_path, 4, [analysis(), paid_answer()])
    assert models == [PRIMARY, PAID]


def test_cooldown_probe_reopens_then_success_clears(generate, tmp_path, monkeypatch):
    from services import stage_routing

    now = 200000
    monkeypatch.setattr(stage_routing, "now_seconds", lambda: now)
    for key in (1, 2):
        now += 1
        circuit_run(generate, tmp_path, key, [TimeoutError()])
    now += 21600
    models, _ = circuit_run(generate, tmp_path, 3, [TimeoutError()])
    assert models == [PRIMARY]
    models, _ = circuit_run(
        generate, tmp_path, 4, [paid_answer(analysis_stage=True), paid_answer()]
    )
    assert models == [PAID, PAID]
    now += 21600
    models, _ = circuit_run(generate, tmp_path, 5, [analysis(), paid_answer()])
    assert models == [PRIMARY, PAID]
    assert json.loads((tmp_path / "model-deadlines.json").read_text()) == {"version": 1}
    circuit_run(generate, tmp_path, 6, [TimeoutError()])
    models, _ = circuit_run(generate, tmp_path, 7, [analysis(), paid_answer()])
    assert models == [PRIMARY, PAID]


def test_duplicate_admission_and_rollback(generate, tmp_path):
    circuit_run(generate, tmp_path, 1, [TimeoutError()])
    models, _ = circuit_run(generate, tmp_path, 1, [TimeoutError()])
    assert models == []
    circuit_run(generate, tmp_path, 2, [TimeoutError()])
    state = tmp_path / "model-deadlines.json"
    before = state.read_bytes()
    models, _ = circuit_run(
        generate, tmp_path, 3, [analysis(), answer(PRIMARY)], **{ROUTING: "off"}
    )
    assert models == [PRIMARY, PRIMARY] and state.read_bytes() == before
    models, _ = circuit_run(
        generate,
        tmp_path,
        4,
        [rejected(), analysis(SECONDARY), paid_answer()],
        **{ANALYSIS: ALTERNATE},
    )
    assert models == [PRIMARY, SECONDARY, PAID]


@pytest.mark.parametrize(
    "malformed",
    [
        "",
        "{}",
        '{"version":1,"analysis":[["run:1",199999],["run:1",200000]]}',
        '{"version":1,"analysis":[["run:1",1],["run:2",200000]]}',
        '{"version":1,"analysis":[["run:1",199999],["run:2",200001]]}',
        '{"version":1,"analysis":[["run:1",199999],["run:2",200000]],"analysis":[]}',
        '{"version":1,"analysis":[["run:1",200000],["run:2",199999]]}',
        '{"version":1,"analysis":[["run:1",199999],["bad",200000]]}',
        '{"version":true,"analysis":[["run:1",199999],["run:2",200000]]}',
        '{"version":1,"analysis":[["run:1",199999],["run:2",200000]],"unexpected":0}',
    ],
)
def test_invalid_circuit_input_never_enables_paid_analysis(
    generate, tmp_path, monkeypatch, malformed
):
    from services import stage_routing

    monkeypatch.setattr(stage_routing, "now_seconds", lambda: 200000)
    (tmp_path / "model-deadlines.json").write_text(malformed)
    models, _ = circuit_run(generate, tmp_path, 3, [analysis(), paid_answer()])
    assert models == [PRIMARY, PAID]


def test_pair_window_is_independent_from_cooldown(generate, tmp_path, monkeypatch, capfd):
    from services import stage_routing

    now = 200000
    monkeypatch.setattr(stage_routing, "now_seconds", lambda: now)
    circuit_run(generate, tmp_path, 1, [TimeoutError()])
    assert "stage_route stage=analysis decision=default" in capfd.readouterr().err
    now += 23 * 3600
    circuit_run(generate, tmp_path, 2, [TimeoutError()])
    now += 5 * 3600
    models, _ = circuit_run(
        generate, tmp_path, 3, [paid_answer(analysis_stage=True), paid_answer()]
    )
    assert models == [PAID, PAID]
    assert "stage_route stage=analysis decision=diverted" in capfd.readouterr().err
    now += 3600
    models, _ = circuit_run(generate, tmp_path, 4, [rejected(503)])
    assert models == [PRIMARY]
    assert "stage_route stage=analysis decision=probe" in capfd.readouterr().err


def test_expired_pair_restores_ordinary_rejection_handling(generate, tmp_path, monkeypatch, capfd):
    from services import stage_routing

    now = 200000
    monkeypatch.setattr(stage_routing, "now_seconds", lambda: now)
    circuit_run(generate, tmp_path, 1, [TimeoutError()])
    circuit_run(generate, tmp_path, 2, [TimeoutError()])
    now += 24 * 3600
    models, _ = circuit_run(
        generate, tmp_path, 3, [rejected(), paid_answer(analysis_stage=True), paid_answer()]
    )
    assert models == [PRIMARY, PAID, PAID]
    assert "stage_route stage=analysis decision=probe" not in capfd.readouterr().err


def test_paid_stage_cannot_be_dispatched_twice_or_exceed_time_limit(monkeypatch):
    monkeypatch.setattr("services.model_service.settings.openrouter_api_key", "synthetic")
    config = load_cli_module().validate_runtime_config(
        {ROUTING: "on"}, extended_report_budget=True, max_tokens=16000
    )
    calls = []

    def respond(request):
        calls.append(request.extensions["timeout"]["read"])
        return paid_answer()

    service = GRCModelService(
        model_name="openrouter/" + PRIMARY,
        max_tokens=16000,
        extended_report_budget=True,
        fallback_models=config.fallback_models,
        stage_routing=config.stage_routing,
        transport=httpx.MockTransport(respond),
    )

    async def invoke(correction=False):
        return await service._invoke(
            system_prompt="test",
            user_prompt="test",
            title="test",
            mode=GenerationMode.REPORT_PLAN,
            correction=correction,
        )

    asyncio.run(invoke())
    for correction in (True, False):
        with pytest.raises(OpenRouterError):
            asyncio.run(invoke(correction))
    assert calls == [360.0]


def test_no_paid_circuit_evidence_from_alternate_or_unsent_preflight(
    generate, tmp_path, monkeypatch
):
    for key in (1, 2):
        circuit_run(generate, tmp_path, key, [rejected(), TimeoutError()])
    assert not (tmp_path / "model-deadlines.json").exists()
    monkeypatch.setattr("services.model_route.BACKUP_CAP_USD", 0)
    models, metadata = circuit_run(generate, tmp_path, 3, [analysis()])
    assert models == [PRIMARY]
    assert len(metadata["route_provenance"]["attempts"]) == 1
    assert not (tmp_path / "model-deadlines.json").exists()


def _synthetic_failure_response(case: str):
    if case == "http_502_json":
        return httpx.Response(502, json={"error": {"code": 502, "message": "upstream bad gateway"}})
    if case == "http_500_text":
        return httpx.Response(500, text="internal server failure")
    if case == "http_503_extra_metadata":
        return httpx.Response(
            503,
            json={"error": {"code": 503, "metadata": {"raw": "provider capacity"}}},
        )
    if case == "http_503_conflicting_envelope":
        return httpx.Response(503, json={"error": {"code": 503}, "choices": []})
    if case == "http_403":
        return httpx.Response(403, json={"error": {"code": 403}})
    if case == "invalid_json_200":
        return httpx.Response(200, text="{truncated json")
    if case == "duplicate_json_key":
        return httpx.Response(
            200,
            content=(
                b'{"model":"nvidia/nemotron-3.5-lightning:free",'
                b'"model":"nvidia/nemotron-3.5-lightning:free"}'
            ),
        )
    if case == "top_level_error_200":
        return httpx.Response(200, json={"error": {"code": 502, "message": "upstream error"}})
    if case == "choice_error_200":
        return httpx.Response(
            200,
            json={
                "model": PRIMARY,
                "choices": [{"finish_reason": "error", "error": {"code": 502}}],
            },
        )
    if case == "http_202":
        return httpx.Response(202, json=answer(PRIMARY).json())
    if case == "finish_reason_length":
        payload = answer(PRIMARY).json()
        payload["choices"][0]["finish_reason"] = "length"
        return httpx.Response(200, json=payload)
    if case == "empty_content_stop":
        payload = answer(PRIMARY).json()
        payload["choices"][0]["message"]["content"] = "   "
        return httpx.Response(200, json=payload)
    if case == "disallowed_native_finish_reason":
        payload = answer(PRIMARY).json()
        payload["choices"][0]["native_finish_reason"] = "MAX_TOKENS"
        return httpx.Response(200, json=payload)
    if case == "completion_tokens_over_limit":
        payload = answer(PRIMARY).json()
        payload["usage"] = {"completion_tokens": 32001, "cost": 0}
        return httpx.Response(200, json=payload)
    if case == "deepseek_unexpected_usage_key":
        payload = paid_answer().json()
        payload["usage"]["extra_fee"] = 0
        return httpx.Response(200, json=payload)
    if case == "deepseek_missing_usage":
        payload = paid_answer().json()
        del payload["usage"]
        return httpx.Response(200, json=payload)
    if case == "deepseek_tool_calls":
        payload = paid_answer().json()
        payload["choices"][0]["message"]["tool_calls"] = [{"id": "tool-1"}]
        return httpx.Response(200, json=payload)
    if case == "read_timeout":
        return httpx.ReadTimeout("private-timeout")
    if case == "connect_error":
        return httpx.ConnectError("private-connect")
    raise AssertionError(f"Unexpected synthetic case: {case}")


@pytest.mark.parametrize(
    (
        "case",
        "options",
        "expected_model",
        "expected_category",
        "expected_reason",
        "expected_status",
        "expected_stage",
        "expected_detail",
    ),
    [
        (
            "http_502_json",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "502",
            "http_error",
            "unmapped_status",
        ),
        (
            "http_500_text",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "500",
            "http_error",
            "non_json_body",
        ),
        (
            "http_503_extra_metadata",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "503",
            "http_error",
            "metadata_keys",
        ),
        (
            "http_503_conflicting_envelope",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "503",
            "http_error",
            "conflicting_fields",
        ),
        (
            "http_403",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "403",
            "http_error",
            "unmapped_status",
        ),
        (
            "invalid_json_200",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "200",
            "json_decode",
            "invalid_json",
        ),
        (
            "duplicate_json_key",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "200",
            "json_decode",
            "duplicate_key",
        ),
        (
            "top_level_error_200",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "200",
            "embedded_error",
            "top_level_error",
        ),
        (
            "choice_error_200",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "200",
            "embedded_error",
            "choice_error",
        ),
        (
            "http_202",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "2xx_other",
            "http_status_unconfirmed",
            "non_200_success",
        ),
        (
            "finish_reason_length",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "200",
            "finish_reason",
            "length",
        ),
        (
            "empty_content_stop",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "200",
            "completion_shape",
            "empty_content",
        ),
        (
            "disallowed_native_finish_reason",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "200",
            "finish_reason",
            "native_finish_reason",
        ),
        (
            "completion_tokens_over_limit",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "200",
            "usage_validation",
            "token_limit_exceeded",
        ),
        (
            "deepseek_unexpected_usage_key",
            {ROUTING: "on"},
            PAID,
            "unclassified_provider_failure",
            "unconfigured",
            "200",
            "usage_validation",
            "unexpected_usage_keys",
        ),
        (
            "deepseek_missing_usage",
            {ROUTING: "on"},
            PAID,
            "unclassified_provider_failure",
            "unconfigured",
            "200",
            "usage_validation",
            "missing_usage",
        ),
        (
            "deepseek_tool_calls",
            {ROUTING: "on"},
            PAID,
            "unclassified_provider_failure",
            "unconfigured",
            "200",
            "signal_conflict",
            "tool_calls",
        ),
        (
            "read_timeout",
            {},
            PRIMARY,
            "provider_deadline",
            "no_confirmed_rejection",
            "none",
            "transport_timeout",
            "deadline",
        ),
        (
            "connect_error",
            {},
            PRIMARY,
            "unclassified_provider_failure",
            "no_confirmed_rejection",
            "none",
            "transport_error",
            "request_error",
        ),
    ],
)
def test_model_failure_diagnostics_synthetic_fixtures(
    generate,
    capfd,
    case,
    options,
    expected_model,
    expected_category,
    expected_reason,
    expected_status,
    expected_stage,
    expected_detail,
):
    calls, metadata = generate([analysis(), _synthetic_failure_response(case)], options)
    assert [call["model"] for call in calls] == [PRIMARY, expected_model]
    assert metadata["outcome"] == "fallback_refused"
    assert metadata["refusal_category"] == expected_category
    assert not metadata["route_provenance"]["used_fallback"]
    (line,) = failure_lines(capfd)
    fields = parse_model_failure(line)
    assert fields["phase"] == "report_plan"
    assert fields["leg"] == "primary"
    assert fields["alternate_reason"] == expected_reason
    assert fields["http_status"] == expected_status
    assert fields["failure_stage"] == expected_stage
    assert fields["failure_detail"] == expected_detail


def test_primary_corroborated_503_then_alternate_502_resets_diagnostic_fields(generate, capfd):
    calls, metadata = generate(
        [
            analysis(),
            rejected(503),
            httpx.Response(502, json={"error": {"code": 502, "message": "alternate bad gateway"}}),
        ],
        {},
    )
    assert [call["model"] for call in calls] == [PRIMARY, PRIMARY, PAID]
    assert metadata["outcome"] == "fallback_refused"
    assert metadata["refusal_category"] == "unclassified_provider_failure"
    (line,) = failure_lines(capfd)
    fields = parse_model_failure(line)
    assert fields["phase"] == "report_plan"
    assert fields["leg"] == "alternate"
    assert fields["dispatch"] == "response_observed"
    assert fields["completion"] == "unknown"
    assert fields["alternate_reason"] == "alternate_exhausted"
    assert fields["http_status"] == "502"
    assert fields["failure_stage"] == "http_error"
    assert fields["failure_detail"] == "unmapped_status"


@pytest.mark.parametrize(
    "response_factory",
    [
        lambda: httpx.Response(
            500,
            text=(
                "private-body-sentinel\n::error::body-cmd\n"
                f"sk-or-v1-deadbeef0123456789 {SOURCE['title']}"
            ),
            headers={
                "X-Provider-Error": "private-header-sentinel ::warning::header-cmd",
                "X-Key-Echo": "sk-or-v1-headersecret9876543210",
            },
        ),
        lambda: httpx.Response(
            503,
            json={
                "error": {
                    "code": 503,
                    "message": "private-body-sentinel ::error::body-cmd",
                    "metadata": {
                        "raw": f"sk-or-v1-deadbeef0123456789 {SOURCE['title']}",
                    },
                }
            },
            headers={"X-Provider-Detail": "private-header-sentinel ::warning::header-cmd"},
        ),
        lambda: httpx.Response(
            200,
            json={
                **answer(PRIMARY).json(),
                "choices": [
                    {
                        "finish_reason": "stop",
                        "native_finish_reason": (
                            "private-body-sentinel ::error::body-cmd " "sk-or-v1-deadbeef0123456789"
                        ),
                        "message": {"content": json.dumps(selection_plan())},
                    }
                ],
            },
            headers={
                "X-Provider-Error": f"private-header-sentinel ::warning::header-cmd {SOURCE['title']}"
            },
        ),
    ],
)
def test_model_failure_redacts_sentinels_and_preserves_bytes_when_disabled(
    generate, monkeypatch, capfd, response_factory
):
    sentinels = (
        "private-body-sentinel",
        "private-header-sentinel",
        "::error::",
        "::warning::",
        "sk-or-v1-",
        "deadbeef0123456789",
        "headersecret9876543210",
        "synthetic",
        SOURCE["title"],
    )
    fixed = Mock(now=Mock(return_value=workflow._utc_now()))
    monkeypatch.setattr(workflow, "datetime", fixed)
    monkeypatch.setattr("services.model_service.datetime", fixed)

    enabled_calls, enabled_metadata = generate([analysis(), response_factory()], {})
    stderr_text = capfd.readouterr().err
    assert "model_failure " in stderr_text
    for sentinel in sentinels:
        assert sentinel not in stderr_text

    disabled: ContextVar[None] = ContextVar("disabled", default=None)
    monkeypatch.setattr("services.model_service.model_failure", disabled)
    monkeypatch.setattr("services.openrouter_client.model_failure", disabled)

    disabled_calls, disabled_metadata = generate([analysis(), response_factory()], {})
    assert failure_lines(capfd) == []
    assert json.dumps(disabled_calls, sort_keys=True) == json.dumps(enabled_calls, sort_keys=True)
    assert json.dumps(disabled_metadata, sort_keys=True) == json.dumps(
        enabled_metadata, sort_keys=True
    )
