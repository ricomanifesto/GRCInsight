"""Contract conformance tests for shared portfolio primitives."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from core.content_policy import contains_virtual_event
from core.relevance_benchmark import run_comparison
from models.api import ArticleInput
from services import jev_gateway, public_fetch
from services.model_route_provenance import (
    ModelRouteAttemptObservation,
    ModelRouteAttemptOutcome,
    ModelRouteObservation,
    ModelRouteProvenance,
    ModelRoutePurpose,
)
from services.relevance_decisions import (
    CRITERIA,
    ENDPOINT,
    LABELS,
    MODEL,
    ArticleDecision,
    DecisionError,
    RelevanceClient,
    RelevanceResult,
)
from tests.test_relevance_policy import articles as sample_articles
from tests.test_relevance_policy import service as relevance_service

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACT = json.loads(
    (REPO_ROOT / "contracts" / "portfolio-primitives-v1.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize(
    "case",
    CONTRACT["public_fetch_policy"]["ip_cases"],
    ids=lambda item: f"{item['category']}:{item['ip']}",
)
def test_public_fetch_ip_policy_conformance(case: dict[str, Any]) -> None:
    assert public_fetch.is_public_unicast_ip(case["ip"]) is case["public_unicast"]


@pytest.mark.parametrize(
    "case",
    CONTRACT["public_fetch_policy"]["url_cases"],
    ids=lambda item: item["url"],
)
def test_public_fetch_url_policy_conformance(case: dict[str, Any]) -> None:
    if case["allowed_shape"]:
        parsed = public_fetch.validate_public_url(case["url"])
        assert isinstance(parsed, httpx.URL)
        assert parsed.scheme in CONTRACT["public_fetch_policy"]["allowed_schemes"]
    else:
        with pytest.raises(ValueError):
            public_fetch.validate_public_url(case["url"])


def test_public_fetch_rejects_zone_id_and_invalid_ip() -> None:
    assert public_fetch.is_public_unicast_ip("not-an-ip") is False
    assert public_fetch.is_public_unicast_ip("2606:4700:4700::1111%en0") is False
    with pytest.raises(ValueError):
        public_fetch.validate_public_url("https://[fe80::1%25en0]/feed.xml")


@pytest.mark.parametrize(
    "case",
    CONTRACT["public_artifact_boundary"]["content_marker_cases"],
    ids=lambda item: item["id"],
)
def test_content_policy_marker_conformance(case: dict[str, Any]) -> None:
    assert contains_virtual_event(case["input"]) is case["excluded"]


def test_jev_gateway_constants_match_contract() -> None:
    protocol = CONTRACT["jev_decision_protocol"]
    assert jev_gateway.MODEL == protocol["model"] == MODEL
    assert jev_gateway.MODEL_PATTERN.pattern == protocol["model_pattern"]
    assert jev_gateway.ENDPOINT == protocol["endpoint"] == ENDPOINT
    assert jev_gateway.MAX_ARTICLES == protocol["max_articles"]
    assert jev_gateway.MAX_BATCH_ARTICLES == protocol["max_batch_articles"]
    assert jev_gateway.MAX_REQUEST_BYTES == protocol["max_request_bytes"]
    assert jev_gateway.MAX_RESPONSE_BYTES == protocol["max_response_bytes"]
    assert jev_gateway.MAX_IN_FLIGHT == protocol["max_in_flight"]
    assert jev_gateway.PROBABILITY_SUM_TOLERANCE == protocol["probability_sum_tolerance"]
    assert jev_gateway.DECISION_ERROR_CODES == frozenset(protocol["error_codes"])
    assert LABELS == ("relevant", "irrelevant", "insufficient_evidence")
    assert set(CRITERIA) == set(LABELS)


def test_decision_error_normalizes_unknown_codes() -> None:
    known = DecisionError("timeout")
    assert known.code == "timeout"
    assert str(known) == "timeout"

    unknown = DecisionError("unexpected provider body")
    assert unknown.code == "invalid_response"
    assert str(unknown) == "invalid_response"
    assert isinstance(unknown, jev_gateway.DecisionError)


@pytest.mark.parametrize(
    "case",
    CONTRACT["jev_decision_protocol"]["response_cases"],
    ids=lambda item: item["id"],
)
def test_jev_response_cases_parse_and_transport(case: dict[str, Any]) -> None:
    raw = case["raw_json"].encode("utf-8")
    indices = tuple(case["indices"])
    labels = tuple(case["labels"])

    if case["expect_valid"]:
        parsed = jev_gateway.parse_decision_batch(raw, indices, labels=labels)
        assert len(parsed.decisions) == len(indices)
        assert parsed.input_tokens == case["expected_input_tokens"]
        assert parsed.cost == case["expected_cost"]

        client = RelevanceClient(
            api_key="test-key",
            transport=httpx.MockTransport(lambda _: httpx.Response(200, content=raw)),
        )
        result = asyncio.run(client.classify([sample_articles()[0]]))
        assert isinstance(result, RelevanceResult)
        assert result.input_tokens == case["expected_input_tokens"]
        assert result.cost == case["expected_cost"]
    else:
        with pytest.raises(DecisionError) as direct_err:
            jev_gateway.parse_decision_batch(raw, indices, labels=labels)
        assert direct_err.value.code == case["expected_error_code"]

        client = RelevanceClient(
            api_key="test-key",
            transport=httpx.MockTransport(lambda _: httpx.Response(200, content=raw)),
        )
        with pytest.raises(DecisionError) as client_err:
            asyncio.run(client.classify([sample_articles()[0]]))
        assert client_err.value.code == case["expected_error_code"]


def test_jev_gateway_disables_ambient_proxy_and_cancels_in_flight_tasks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_kwargs: list[dict[str, Any]] = []
    real_async_client = httpx.AsyncClient
    active = 0
    cancelled = 0

    def spy_client(**kwargs: Any) -> httpx.AsyncClient:
        captured_kwargs.append(kwargs)
        return real_async_client(**kwargs)

    monkeypatch.setattr(jev_gateway.httpx, "AsyncClient", spy_client)

    async def respond(request: httpx.Request) -> httpx.Response:
        nonlocal active, cancelled
        active += 1
        try:
            body = json.loads(request.content)
            if "article_0" in body["state"]:
                await asyncio.sleep(0.005)
                return httpx.Response(503)
            await asyncio.sleep(0.5)
            return httpx.Response(200, json={})
        except asyncio.CancelledError:
            cancelled += 1
            raise
        finally:
            active -= 1

    inputs = [
        ArticleInput(
            title=f"Article {idx}",
            url=f"https://example.com/{idx}",
            content="Control finding details.",
            published=datetime(2026, 10, 1, tzinfo=timezone.utc),
        )
        for idx in range(36)
    ]
    client = RelevanceClient(api_key="test-key", transport=httpx.MockTransport(respond))
    with pytest.raises(DecisionError) as err:
        asyncio.run(client.classify(inputs))

    assert err.value.code == "http_error"
    assert captured_kwargs and captured_kwargs[0]["trust_env"] is False
    assert captured_kwargs[0]["follow_redirects"] is False
    assert active == 0
    assert cancelled >= 1


def test_benchmark_preserves_null_token_counts_when_usage_omitted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock

    model = relevance_service(monkeypatch, "enabled")
    assert model.relevance_client is not None
    model.relevance_client.classify = AsyncMock(
        return_value=RelevanceResult(
            decisions=(
                ArticleDecision(
                    0,
                    "relevant",
                    {"relevant": 0.97, "irrelevant": 0.02, "insufficient_evidence": 0.01},
                    None,
                ),
                ArticleDecision(
                    1,
                    "irrelevant",
                    {"relevant": 0.01, "irrelevant": 0.98, "insufficient_evidence": 0.01},
                    None,
                ),
            ),
            models=("typesafe/jev-1.13",),
            input_tokens=None,
            output_tokens=None,
            cost=None,
            elapsed_seconds=0.01,
        )
    )
    summary = asyncio.run(
        run_comparison(sample_articles(), ["relevant", "irrelevant"], lambda: model, repeats=1)
    )
    assert summary["decisions"]["input_tokens_from_completed_batches"] is None
    assert summary["decisions"]["output_tokens_from_completed_batches"] is None
    assert summary["decisions"]["cost"] is None


@pytest.mark.parametrize(
    "case",
    CONTRACT["model_route_provenance"]["cases"],
    ids=lambda item: item["id"],
)
def test_model_route_provenance_conformance(case: dict[str, Any]) -> None:
    attempts = [
        ModelRouteAttemptObservation(
            requested_model=item["requested_model"],
            selected_model=item["selected_model"],
            actual_model=item["actual_model"],
            provider=item["provider"],
            outcome=ModelRouteAttemptOutcome(item["outcome"]),
            error_code=item["error_code"],
            retryable=item["retryable"],
        )
        for item in case["attempts"]
    ]
    provenance = ModelRouteProvenance.summarize(
        requested_models=case["requested_models"],
        requested_providers=case["requested_providers"],
        attempts=attempts,
    )
    rendered = provenance.to_dict()
    for field in CONTRACT["model_route_provenance"]["required_fields"]:
        assert field in rendered

    expected = case["expected"]
    assert rendered["requested_models"] == case["requested_models"]
    assert rendered["requested_providers"] == case["requested_providers"]
    assert rendered["selected_models"] == expected["selected_models"]
    assert rendered["actual_models"] == expected["actual_models"]
    assert rendered["providers"] == expected["providers"]
    assert rendered["used_fallback"] is expected["used_fallback"]
    assert rendered["request_count"] == expected["request_count"]
    assert len(rendered["attempts"]) == expected["attempts_count"]


def test_model_route_provenance_observations_and_fallback_states() -> None:
    obs = ModelRouteObservation(
        requested_model="anthropic/claude-sonnet-4",
        selected_model="anthropic/claude-sonnet-4",
        actual_model="anthropic/claude-sonnet-4-20250514",
        provider="Anthropic",
        purpose=ModelRoutePurpose.REPORT,
    )
    primary = ModelRouteProvenance.summarize(
        requested_models=["anthropic/claude-sonnet-4"],
        requested_providers=["Anthropic"],
        observations=[obs],
    )
    assert primary.used_fallback is False
    assert primary.generation_fallback_state() == "primary"

    fallback = ModelRouteProvenance.summarize(
        requested_models=["anthropic/claude-sonnet-4"],
        requested_providers=["Anthropic", "OpenAI"],
        observations=[
            ModelRouteObservation(
                requested_model="anthropic/claude-sonnet-4",
                selected_model="openai/gpt-4.1",
                actual_model="openai/gpt-4.1-2025-04-14",
                provider="OpenAI",
                purpose=ModelRoutePurpose.REPORT,
            )
        ],
    )
    assert fallback.used_fallback is True
    assert fallback.generation_fallback_state() == "fallback"

    failed = ModelRouteProvenance.summarize(
        requested_models=["anthropic/claude-sonnet-4"],
        requested_providers=["Anthropic"],
        attempts=[
            ModelRouteAttemptObservation(
                requested_model="anthropic/claude-sonnet-4",
                selected_model="anthropic/claude-sonnet-4",
                actual_model=None,
                provider="Anthropic",
                outcome=ModelRouteAttemptOutcome.FAILED,
                error_code="provider_error",
                retryable=True,
            )
        ],
    )
    assert failed.generation_fallback_state() == "failed"
