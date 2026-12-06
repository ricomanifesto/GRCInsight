"""Tests for zero-candidate short-circuit and unchanged evidence deduplication."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import runpy
import sys

from core import workflow as workflow_mod
from models.api import GRCAnalysisConfig, Report, ReportMetadata, WorkflowResponse
from services.model_service import GRCReportGeneration

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI_PATH = REPO_ROOT / "scripts" / "generate_report.py"
PUB_STATE_PATH = REPO_ROOT / "scripts" / "publication_state.py"


def _load_cli_module():
    spec = importlib.util.spec_from_file_location("generate_report_cli_guards", CLI_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _feed_payload(
    entries: list[dict[str, str]], *, last_updated: str = "Thu, 20 Mar 2026 01:00:00 GMT"
):
    return {
        "title": "SentryDigest",
        "link": "https://digest.example/",
        "last_updated": last_updated,
        "entries": entries,
    }


def _manifest_from_response(response: WorkflowResponse) -> dict:
    assert response.metadata is not None
    return {
        "schema_version": 3,
        "report_contract_version": 6,
        "generated_at": "2026-03-20T02:00:00Z",
        "feed_url": response.metadata.source_url,
        "feed_home_url": response.metadata.source_home_url,
        "digest_issue_date": response.metadata.source_issue_date,
        "digest_issue_url": response.metadata.source_issue_url,
        "requested_model": response.metadata.requested_model,
        "resolved_model": "example/model",
        "sources": response.metadata.source_articles,
    }


def test_zero_candidate_short_circuit_skips_report_model_and_maps_to_report_quality(monkeypatch):
    generate_calls = 0

    async def fake_fetch_feed(_feed_url):
        return _feed_payload(
            [
                {
                    "title": "Weekend botanical garden blossom schedule",
                    "link": "https://news.example/garden-schedule",
                    "description": "Seasonal tulip bloom dates and walking paths.",
                    "published": "Thu, 20 Mar 2026 00:00:00 GMT",
                    "content": "Seasonal tulip bloom dates and walking paths.",
                }
            ]
        )

    async def fake_enrich(articles):
        return articles

    async def fake_reg(sources, **_kwargs):
        return [{**item, "effective_date_evidence": None} for item in sources]

    class FakeModelService:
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
            nonlocal generate_calls
            generate_calls += 1
            return GRCReportGeneration(
                content="## Executive Summary\nShould not run.",
                resolved_model="example/model",
            )

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich)
    monkeypatch.setattr(workflow_mod, "enrich_regulatory_sources", fake_reg)
    monkeypatch.setattr(workflow_mod, "GRCModelService", FakeModelService)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
        )
    )

    assert generate_calls == 0
    assert response.status == "completed"
    assert response.metadata is not None
    assert response.metadata.grc_article_count == 0
    assert response.metadata.analysis_mode == "fallback"
    assert (
        response.metadata.fallback_reason
        == "Report quality validation failed: no GRC-relevant articles or primary regulatory sources in feed"
    )
    assert response.metadata.resolved_model == ""
    assert response.metadata.report_plan is None

    classify = runpy.run_path(str(PUB_STATE_PATH))["classify_fallback_reason"]
    assert classify(response.metadata.fallback_reason) == "report_quality"


def test_zero_grc_count_still_calls_report_model_when_primary_regulatory_publisher_present(
    monkeypatch,
):
    generate_calls = 0

    async def fake_fetch_feed(_feed_url):
        return _feed_payload(
            [
                {
                    "title": "Public notice on filing dates",
                    "link": "https://www.federalregister.gov/documents/2026/03/20/2026-00001/public-notice",
                    "description": "Published notice regarding filing schedules.",
                    "published": "Thu, 20 Mar 2026 00:00:00 GMT",
                    "content": "Published notice regarding filing schedules.",
                }
            ]
        )

    async def fake_enrich(articles):
        return articles

    async def fake_reg(sources, **_kwargs):
        return [{**item, "effective_date_evidence": None} for item in sources]

    class FakeModelService:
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
            nonlocal generate_calls
            generate_calls += 1
            return GRCReportGeneration(
                content="## Executive Summary\nRegulatory update.",
                resolved_model="example/model",
            )

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich)
    monkeypatch.setattr(workflow_mod, "enrich_regulatory_sources", fake_reg)
    monkeypatch.setattr(workflow_mod, "GRCModelService", FakeModelService)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
        )
    )

    assert generate_calls == 1
    assert response.status == "completed"
    assert response.metadata is not None
    assert response.metadata.analysis_mode == "model"
    assert response.metadata.resolved_model == "example/model"


def test_unchanged_manifest_skips_report_model_and_detects_evidence_or_model_changes(
    tmp_path, monkeypatch
):
    generate_calls = 0
    current_entries = [
        {
            "title": "NIST publishes new control guidance",
            "link": "https://example.com/nist-guidance",
            "description": "Updated NIST control baseline for governance teams.",
            "published": "Thu, 20 Mar 2026 00:00:00 GMT",
            "content": "Updated NIST control baseline for governance teams.",
        }
    ]

    async def fake_fetch_feed(_feed_url):
        return _feed_payload(current_entries)

    async def fake_enrich(articles):
        return articles

    async def fake_reg(sources, **_kwargs):
        return [{**item, "effective_date_evidence": None} for item in sources]

    class FakeModelService:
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
            nonlocal generate_calls
            generate_calls += 1
            return GRCReportGeneration(
                content="## Executive Summary\nFresh report.",
                resolved_model="example/model",
            )

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich)
    monkeypatch.setattr(workflow_mod, "enrich_regulatory_sources", fake_reg)
    monkeypatch.setattr(workflow_mod, "GRCModelService", FakeModelService)

    # Initial run without manifest invokes generative synthesis.
    first = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
        )
    )
    assert generate_calls == 1
    assert first.metadata is not None
    assert first.metadata.analysis_mode == "model"

    manifest_path = tmp_path / "evidence-manifest.json"
    manifest_data = _manifest_from_response(first)
    manifest_path.write_text(json.dumps(manifest_data), encoding="utf-8")

    # Identical evidence + model + issue date short-circuits with analysis_mode="unchanged".
    second = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
            current_manifest_path=manifest_path,
        )
    )
    assert generate_calls == 1
    assert second.status == "completed"
    assert second.report is not None
    assert "Unchanged" in second.report.content
    assert "## " not in second.report.content
    assert second.metadata is not None
    assert second.metadata.analysis_mode == "unchanged"
    assert second.metadata.fallback_reason is None
    assert second.metadata.resolved_model == ""
    assert second.metadata.report_plan is None

    # Symlink manifest is refused safely and falls through to normal generation.
    symlink_manifest = tmp_path / "symlink-manifest.json"
    symlink_manifest.symlink_to(manifest_path)
    via_symlink = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
            current_manifest_path=symlink_manifest,
        )
    )
    assert generate_calls == 2
    assert via_symlink.metadata is not None
    assert via_symlink.metadata.analysis_mode == "model"

    # Changed requested_model in manifest triggers regeneration.
    changed_model_manifest = tmp_path / "changed-model.json"
    changed_model_manifest.write_text(
        json.dumps({**manifest_data, "requested_model": "openrouter/other/model"}),
        encoding="utf-8",
    )
    after_model_change = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
            current_manifest_path=changed_model_manifest,
        )
    )
    assert generate_calls == 3
    assert after_model_change.metadata is not None
    assert after_model_change.metadata.analysis_mode == "model"

    # Changed snippet content triggers regeneration.
    current_entries[0] = {
        **current_entries[0],
        "content": "Updated NIST control baseline with a new attestation requirement.",
    }
    after_snippet_change = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
            current_manifest_path=manifest_path,
        )
    )
    assert generate_calls == 4
    assert after_snippet_change.metadata is not None
    assert after_snippet_change.metadata.analysis_mode == "model"


def test_generate_report_cli_forwards_current_manifest_and_serializes_unchanged_mode(
    tmp_path, monkeypatch
):
    cli = _load_cli_module()
    observed: dict[str, object] = {}

    async def fake_workflow(
        feed_url, config, model_deadline=None, archive_dir=None, current_manifest_path=None
    ):
        observed["feed_url"] = feed_url
        observed["current_manifest_path"] = current_manifest_path
        return WorkflowResponse(
            status="completed",
            report=Report(
                title="GRC Intelligence Report - 2026-12-06",
                content="# GRC Intelligence Report - 2026-12-06 - Unchanged\n",
                generated_at=datetime(2026, 12, 6, 13, 0, 0, tzinfo=timezone.utc),
            ),
            metadata=ReportMetadata(
                article_count=5,
                grc_article_count=2,
                analysis_mode="unchanged",
                requested_model=config.model,
                resolved_model="",
                source_issue_date="2026-12-06",
            ),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    manifest_file = tmp_path / "evidence-manifest.json"
    manifest_file.write_text("{}", encoding="utf-8")
    output_path = tmp_path / "report-data.json"

    exit_code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--model",
            "openrouter/example/model",
            "--report-id",
            "report-900-1",
            "--current-manifest",
            str(manifest_file),
            "--output",
            str(output_path),
        ],
        env={},
    )
    assert exit_code == 0
    assert observed["current_manifest_path"] == manifest_file

    written = json.loads(output_path.read_text(encoding="utf-8"))
    assert written["status"] == "completed"
    assert written["metadata"]["analysis_mode"] == "unchanged"
    provenance = written["metadata"]["route_provenance"]
    assert provenance["attempts"] == []
    assert provenance["request_count"] == 0
    assert provenance["used_fallback"] is False

    workflow_yml = (REPO_ROOT / ".github/workflows/generate-report.yml").read_text(encoding="utf-8")
    assert "scripts/check_schedule_preflight.mjs" in workflow_yml
    assert "--current-manifest site/evidence-manifest.json" in workflow_yml
    assert "needs: [preflight, generate-report]" in workflow_yml
