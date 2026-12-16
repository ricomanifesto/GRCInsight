"""Tests for the explicit GenerationRunOutcome and RefusalCategory state machine."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import runpy
import subprocess
import sys

import httpx
import pytest

from core import workflow as workflow_mod
from core.run_outcome import (
    GenerationOutcomeKind,
    GenerationRunOutcome,
    RefusalCategory,
)
from models.api import ArticleInput, GRCAnalysisConfig
from services.model_service import GRCModelService, GRCReportGeneration
from services.openrouter_client import OpenRouterClient, OpenRouterError, parse_openrouter_model

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI_PATH = REPO_ROOT / "scripts" / "generate_report.py"
PUB_STATE_PATH = REPO_ROOT / "scripts" / "publication_state.py"


def _load_cli_module():
    spec = importlib.util.spec_from_file_location("generate_report_cli_outcome", CLI_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _article(title: str = "NIST publishes control guidance") -> ArticleInput:
    return ArticleInput(
        title=title,
        url="https://example.com/nist",
        content="NIST published updated compliance control guidance for regulated organizations.",
        summary="Updated NIST control guidance.",
        source="Test Feed",
        published=datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc),
    )


def _feed_payload(entries: list[dict[str, str]]) -> dict[str, object]:
    return {
        "title": "SentryDigest",
        "link": "https://digest.example/",
        "last_updated": "Wed, 16 Dec 2026 01:00:00 GMT",
        "entries": entries,
    }


def test_refusal_category_matches_publication_state_labels_exactly():
    pub_state = runpy.run_path(str(PUB_STATE_PATH))
    expected_keys = set(pub_state["CATEGORY_LABELS"].keys())
    enum_values = {member.value for member in RefusalCategory}
    assert enum_values == expected_keys
    assert len(enum_values) == 7


def test_generation_run_outcome_enforces_state_invariants():
    ready = GenerationRunOutcome.model_ready(resolved_model="google/gemini-2.5-flash")
    assert ready.kind is GenerationOutcomeKind.MODEL_READY
    assert ready.status == "completed"
    assert ready.analysis_mode == "model"
    assert ready.resolved_model == "google/gemini-2.5-flash"
    assert ready.refusal_category is None
    assert ready.fallback_reason is None

    unchanged = GenerationRunOutcome.evidence_unchanged()
    assert unchanged.kind is GenerationOutcomeKind.EVIDENCE_UNCHANGED
    assert unchanged.status == "completed"
    assert unchanged.analysis_mode == "unchanged"
    assert unchanged.resolved_model == ""
    assert unchanged.refusal_category is None

    no_evidence = GenerationRunOutcome.no_eligible_evidence(
        fallback_reason=workflow_mod.NO_GRC_CANDIDATES_REASON
    )
    assert no_evidence.kind is GenerationOutcomeKind.NO_ELIGIBLE_EVIDENCE
    assert no_evidence.status == "completed"
    assert no_evidence.analysis_mode == "fallback"
    assert no_evidence.resolved_model == ""
    assert no_evidence.refusal_category is None

    refused = GenerationRunOutcome.fallback_refused(
        refusal_category=RefusalCategory.PROVIDER_RATE_LIMIT,
        fallback_reason="Model report generation unavailable",
    )
    assert refused.kind is GenerationOutcomeKind.FALLBACK_REFUSED
    assert refused.status == "completed"
    assert refused.analysis_mode == "fallback"
    assert refused.resolved_model == ""
    assert refused.refusal_category is RefusalCategory.PROVIDER_RATE_LIMIT

    failed = GenerationRunOutcome.pre_model_failed()
    assert failed.kind is GenerationOutcomeKind.PRE_MODEL_FAILED
    assert failed.status == "failed"
    assert failed.analysis_mode is None
    assert failed.refusal_category is None

    # MODEL_READY rejects missing or router-alias resolved_model and non-None refusal_category.
    for bad_model in ("", "openrouter/free", "openrouter/auto"):
        with pytest.raises(ValueError):
            GenerationRunOutcome(
                kind=GenerationOutcomeKind.MODEL_READY,
                status="completed",
                analysis_mode="model",
                resolved_model=bad_model,
            )
    with pytest.raises(ValueError):
        GenerationRunOutcome(
            kind=GenerationOutcomeKind.MODEL_READY,
            status="completed",
            analysis_mode="model",
            resolved_model="google/gemini-2.5-flash",
            refusal_category=RefusalCategory.REPORT_QUALITY,
        )

    # FALLBACK_REFUSED requires explicit RefusalCategory and empty resolved_model.
    with pytest.raises(ValueError):
        GenerationRunOutcome(
            kind=GenerationOutcomeKind.FALLBACK_REFUSED,
            status="completed",
            analysis_mode="fallback",
            resolved_model="",
            refusal_category=None,
            fallback_reason="unavailable",
        )
    with pytest.raises(ValueError):
        GenerationRunOutcome(
            kind=GenerationOutcomeKind.FALLBACK_REFUSED,
            status="completed",
            analysis_mode="fallback",
            resolved_model="google/gemini-2.5-flash",
            refusal_category=RefusalCategory.PROVIDER_QUOTA,
            fallback_reason="unavailable",
        )

    # EVIDENCE_UNCHANGED and NO_ELIGIBLE_EVIDENCE forbid refusal_category.
    with pytest.raises(ValueError):
        GenerationRunOutcome(
            kind=GenerationOutcomeKind.EVIDENCE_UNCHANGED,
            status="completed",
            analysis_mode="unchanged",
            refusal_category=RefusalCategory.REPORT_QUALITY,
        )
    with pytest.raises(ValueError):
        GenerationRunOutcome(
            kind=GenerationOutcomeKind.NO_ELIGIBLE_EVIDENCE,
            status="completed",
            analysis_mode="fallback",
            refusal_category=RefusalCategory.REPORT_QUALITY,
        )

    # PRE_MODEL_FAILED requires status == "failed".
    with pytest.raises(ValueError):
        GenerationRunOutcome(
            kind=GenerationOutcomeKind.PRE_MODEL_FAILED,
            status="completed",
        )


@pytest.mark.parametrize(
    ("status_code", "expected_category"),
    [
        (401, RefusalCategory.PROVIDER_AUTHENTICATION),
        (402, RefusalCategory.PROVIDER_QUOTA),
        (429, RefusalCategory.PROVIDER_RATE_LIMIT),
        (504, RefusalCategory.PROVIDER_DEADLINE),
        (503, RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE),
    ],
)
def test_openrouter_client_and_model_service_emit_typed_http_refusal_categories(
    status_code: int, expected_category: RefusalCategory
):
    client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(lambda _req: httpx.Response(status_code, text="err")),
        max_attempts=1,
    )
    with pytest.raises(OpenRouterError) as exc_info:
        asyncio.run(
            client.generate(
                system_prompt="sys",
                user_prompt="usr",
                model=parse_openrouter_model("openrouter/example/model:free"),
                title="test",
            )
        )
    assert exc_info.value.refusal_category is expected_category

    service = GRCModelService.__new__(GRCModelService)
    service.client = client
    service.model = parse_openrouter_model("openrouter/example/model:free")
    service.relevance_client = None
    service.last_relevance_diagnostics = None
    service.last_relevance_result = None
    service.last_selection_records = None

    report_result = asyncio.run(service.generate_grc_report({"source_evidence": []}, {}))
    assert report_result.resolved_model == ""
    assert report_result.failure_reason == "Model report generation unavailable"
    assert report_result.refusal_category is expected_category

    analysis_result = asyncio.run(service.analyze_articles_for_grc([_article()]))
    assert "error" in analysis_result
    assert analysis_result.refusal_category is expected_category


def test_openrouter_provenance_and_deadline_emit_typed_categories():
    # Missing resolved model -> PROVIDER_PROVENANCE
    provenance_client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
        ),
        max_attempts=1,
    )
    with pytest.raises(OpenRouterError) as prov_exc:
        asyncio.run(
            provenance_client.generate(
                system_prompt="sys",
                user_prompt="usr",
                model=parse_openrouter_model("openrouter/example/model:free"),
                title="test",
            )
        )
    assert prov_exc.value.refusal_category is RefusalCategory.PROVIDER_PROVENANCE

    # Timeout -> PROVIDER_DEADLINE
    def raise_timeout(_req):
        raise httpx.ReadTimeout("timed out")

    timeout_client = OpenRouterClient(
        api_key="test-key",
        max_tokens=4096,
        base_url="https://openrouter.test/api/v1",
        transport=httpx.MockTransport(raise_timeout),
        max_attempts=1,
    )
    with pytest.raises(OpenRouterError) as timeout_exc:
        asyncio.run(
            timeout_client.generate(
                system_prompt="sys",
                user_prompt="usr",
                model=parse_openrouter_model("openrouter/example/model:free"),
                title="test",
            )
        )
    assert timeout_exc.value.refusal_category is RefusalCategory.PROVIDER_DEADLINE


def test_workflow_emits_typed_outcomes_and_propagates_to_cli_and_publication_state(
    tmp_path, monkeypatch
):
    cli = _load_cli_module()
    pub_state = runpy.run_path(str(PUB_STATE_PATH))

    async def fake_fetch_feed(_feed_url):
        return _feed_payload(
            [
                {
                    "title": "NIST publishes new control guidance",
                    "link": "https://example.com/nist",
                    "description": "Updated NIST control baseline.",
                    "published": "Wed, 16 Dec 2026 00:00:00 GMT",
                    "content": "Updated NIST control baseline for governance teams.",
                }
            ]
        )

    async def fake_enrich(articles):
        return articles

    async def fake_reg(sources, **_kwargs):
        return [{**item, "effective_date_evidence": None} for item in sources]

    class RateLimitedModelService:
        def __init__(self, **_kwargs):
            pass

        async def analyze_articles_for_grc(self, articles):
            return {
                "grc_article_indices": [0],
                "grc_articles": [{"title": articles[0].title, "url": articles[0].url}],
                "summary": {"total_articles": len(articles), "grc_relevant_count": 1},
                "analysis": {"frameworks_referenced": ["NIST"]},
            }

        async def generate_grc_report(self, *_args, **_kwargs):
            # Generic opaque failure_reason — only typed refusal_category distinguishes HTTP 429.
            return GRCReportGeneration(
                content="# GRC Intelligence Report - Error\n\nUnable to generate report.",
                resolved_model="",
                failure_reason="Model report generation unavailable",
                refusal_category=RefusalCategory.PROVIDER_RATE_LIMIT,
            )

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich)
    monkeypatch.setattr(workflow_mod, "enrich_regulatory_sources", fake_reg)
    monkeypatch.setattr(workflow_mod, "GRCModelService", RateLimitedModelService)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
        )
    )
    assert response.status == "completed"
    assert response.outcome is GenerationOutcomeKind.FALLBACK_REFUSED
    assert response.metadata is not None
    assert response.metadata.outcome is GenerationOutcomeKind.FALLBACK_REFUSED
    assert response.metadata.refusal_category is RefusalCategory.PROVIDER_RATE_LIMIT
    assert response.metadata.fallback_reason == "Model report generation unavailable"

    serialized = cli.serialize_report_data("report-901-1", response, env={})
    assert serialized["outcome"] == "fallback_refused"
    assert serialized["metadata"]["outcome"] == "fallback_refused"
    assert serialized["metadata"]["refusal_category"] == "provider_rate_limit"

    # publication_state.resolve_refusal_category prefers typed metadata.refusal_category
    # even though fallback_reason is generic text that would otherwise be unclassified.
    assert pub_state["classify_fallback_reason"](serialized["metadata"]["fallback_reason"]) == (
        "unclassified_provider_failure"
    )
    assert pub_state["resolve_refusal_category"](serialized) == "provider_rate_limit"

    report_path = tmp_path / "report-data.json"
    report_path.write_text(json.dumps(serialized), encoding="utf-8")
    classified = subprocess.run(
        [sys.executable, str(PUB_STATE_PATH), "classify", "--report-data", str(report_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert classified.returncode == 0
    assert classified.stdout.strip() == "provider_rate_limit"


def test_workflow_emits_no_eligible_evidence_and_pre_model_failed_outcomes(monkeypatch):
    cli = _load_cli_module()

    async def quiet_feed(_feed_url):
        return _feed_payload(
            [
                {
                    "title": "Weekend botanical garden blossom schedule",
                    "link": "https://news.example/garden",
                    "description": "Seasonal tulip bloom dates.",
                    "published": "Wed, 16 Dec 2026 00:00:00 GMT",
                    "content": "Seasonal tulip bloom dates.",
                }
            ]
        )

    async def fake_enrich(articles):
        return articles

    async def fake_reg(sources, **_kwargs):
        return [{**item, "effective_date_evidence": None} for item in sources]

    class QuietModelService:
        def __init__(self, **_kwargs):
            pass

        async def analyze_articles_for_grc(self, articles):
            return {
                "grc_article_indices": [],
                "grc_articles": [],
                "summary": {"total_articles": len(articles), "grc_relevant_count": 0},
                "analysis": {},
            }

        async def generate_grc_report(self, *_args, **_kwargs):
            raise AssertionError("must not generate report on quiet feed")

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", quiet_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich)
    monkeypatch.setattr(workflow_mod, "enrich_regulatory_sources", fake_reg)
    monkeypatch.setattr(workflow_mod, "GRCModelService", QuietModelService)

    quiet_response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
        )
    )
    assert quiet_response.status == "completed"
    assert quiet_response.outcome is GenerationOutcomeKind.NO_ELIGIBLE_EVIDENCE
    assert quiet_response.metadata is not None
    assert quiet_response.metadata.outcome is GenerationOutcomeKind.NO_ELIGIBLE_EVIDENCE
    assert quiet_response.metadata.refusal_category is None

    quiet_payload = cli.serialize_report_data("report-902-1", quiet_response, env={})
    assert quiet_payload["outcome"] == "no_eligible_evidence"
    assert quiet_payload["metadata"]["refusal_category"] is None

    async def failing_feed(_feed_url):
        return {"error": "feed fetch failed"}

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", failing_feed)
    failed_response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
        )
    )
    assert failed_response.status == "failed"
    assert failed_response.outcome is GenerationOutcomeKind.PRE_MODEL_FAILED
    failed_payload = cli.serialize_report_data("report-903-1", failed_response, env={})
    assert failed_payload["outcome"] == "pre_model_failed"


def test_workflow_uses_returned_relevance_diagnostics_without_mutable_service_state(monkeypatch):
    from services.model_service import ArticleAnalysisResult

    async def fake_fetch_feed(_feed_url):
        return _feed_payload(
            [
                {
                    "title": "NIST publishes new control guidance",
                    "link": "https://example.com/nist",
                    "description": "Updated NIST control baseline.",
                    "published": "Wed, 16 Dec 2026 00:00:00 GMT",
                    "content": "Updated NIST control baseline for governance teams.",
                }
            ]
        )

    async def fake_enrich(articles):
        return articles

    async def fake_reg(sources, **_kwargs):
        return [{**item, "effective_date_evidence": None} for item in sources]

    expected_diag = {"mode": "enabled", "route": "decision", "keep_violations": 0}

    class StatelessDiagnosticsModelService:
        def __init__(self, **_kwargs):
            pass

        async def analyze_articles_for_grc(self, articles):
            return ArticleAnalysisResult(
                {
                    "grc_article_indices": [0],
                    "grc_articles": [{"title": articles[0].title, "url": articles[0].url}],
                    "summary": {"total_articles": len(articles), "grc_relevant_count": 1},
                    "analysis": {"frameworks_referenced": ["NIST"]},
                },
                relevance_diagnostics=expected_diag,
            )

        def relevance_summary(self):
            raise AssertionError(
                "workflow should prefer returned relevance_diagnostics over mutable state"
            )

        async def generate_grc_report(self, *_args, **_kwargs):
            return GRCReportGeneration(
                content="## Executive Summary\nFresh report.",
                resolved_model="google/gemini-2.5-flash",
            )

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich)
    monkeypatch.setattr(workflow_mod, "enrich_regulatory_sources", fake_reg)
    monkeypatch.setattr(workflow_mod, "GRCModelService", StatelessDiagnosticsModelService)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
        )
    )
    assert response.status == "completed"
    assert response.outcome is GenerationOutcomeKind.MODEL_READY
    assert response.metadata is not None
    assert response.metadata.relevance_diagnostics == expected_diag


def test_publication_state_resolve_refusal_category_ignores_untrusted_values_and_supports_legacy():
    pub_state = runpy.run_path(str(PUB_STATE_PATH))
    resolve = pub_state["resolve_refusal_category"]

    # Explicit valid typed category wins over fallback_reason.
    assert (
        resolve(
            {
                "metadata": {
                    "refusal_category": "provider_deadline",
                    "fallback_reason": "HTTP 401 unauthorized",
                }
            }
        )
        == "provider_deadline"
    )
    # Untrusted / unrecognized refusal_category is rejected and falls back safely.
    assert (
        resolve(
            {
                "metadata": {
                    "refusal_category": "secret_provider_dump",
                    "fallback_reason": "HTTP 429 rate limit",
                }
            }
        )
        == "provider_rate_limit"
    )
    # Legacy payload without refusal_category uses classify_fallback_reason.
    assert (
        resolve({"metadata": {"fallback_reason": "OpenRouter returned HTTP 401"}})
        == "provider_authentication"
    )
    # Missing metadata returns unclassified_provider_failure safely.
    assert resolve({}) == "unclassified_provider_failure"


def test_workflow_missing_api_key_classifies_as_provider_authentication(monkeypatch):
    from config.settings import settings

    async def fake_fetch_feed(_feed_url):
        return _feed_payload(
            [
                {
                    "title": "NIST publishes new control guidance",
                    "link": "https://example.com/nist",
                    "description": "Updated NIST control baseline.",
                    "published": "Wed, 16 Dec 2026 00:00:00 GMT",
                    "content": "Updated NIST control baseline for governance teams.",
                }
            ]
        )

    async def fake_enrich(articles):
        return articles

    async def fake_reg(sources, **_kwargs):
        return [{**item, "effective_date_evidence": None} for item in sources]

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich)
    monkeypatch.setattr(workflow_mod, "enrich_regulatory_sources", fake_reg)
    monkeypatch.setattr(settings, "openrouter_api_key", "")

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
        )
    )
    assert response.status == "completed"
    assert response.outcome is GenerationOutcomeKind.FALLBACK_REFUSED
    assert response.metadata is not None
    assert response.metadata.analysis_mode == "fallback"
    assert response.metadata.fallback_reason == "Model service unavailable"
    assert response.metadata.refusal_category is RefusalCategory.PROVIDER_AUTHENTICATION
