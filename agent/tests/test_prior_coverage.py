"""Tests for bounded 30-report prior-archive coverage and prompt wiring."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch

import httpx

from core.prior_coverage import (
    MAX_PRIOR_REPORTS,
    format_prior_coverage_block,
    load_prior_coverage,
)
import core.workflow as workflow_mod
from models.api import ArticleInput, GRCAnalysisConfig
from services.model_route import ARGON_ROUTE, RouteActivation
from services.model_service import GRCModelService

REPO_ROOT = Path(__file__).resolve().parents[2]
CASE = json.loads((Path(__file__).parent / "fixtures/selected_model_case.json").read_text())


def _archive_slug(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")


def _write_snapshot(
    archive_dir: Path,
    ts: datetime,
    *,
    sources: list[dict],
    control_implications: list[dict] | None = None,
    regulatory_changes: list[dict] | None = None,
    schema_version: int = 3,
    report_contract_version: int = 6,
    slug_override: str | None = None,
    generated_at_override: str | None = None,
    omit_plan: bool = False,
) -> Path:
    slug = slug_override or _archive_slug(ts)
    snap_dir = archive_dir / slug
    snap_dir.mkdir(parents=True, exist_ok=True)
    generated_at = generated_at_override or ts.astimezone(timezone.utc).isoformat().replace(
        "+00:00", "Z"
    )
    manifest: dict = {
        "schema_version": schema_version,
        "report_contract_version": report_contract_version,
        "generated_at": generated_at,
        "sources": sources,
    }
    if not omit_plan:
        manifest["report_plan"] = {
            "regulatory_changes": regulatory_changes or [],
            "control_implications": control_implications or [],
            "industry_impacts": [],
            "executive_brief": {"paragraphs": []},
        }
    (snap_dir / "evidence-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return snap_dir


def _finding(
    control_id: str,
    source_ids: list[int],
    *,
    focus: str = "Example Focus",
    excerpt: str = "Unverified prior prose that must never leak into the prompt.",
) -> dict:
    return {
        "control_id": control_id,
        "priority": "high",
        "source_ids": source_ids,
        "focus": focus,
        "evidence_origin": "summary",
        "evidence_excerpt": excerpt,
        "headline": f"{focus} weakens assurance",
        "significance": "Prior significance prose that must never leak.",
    }


def test_missing_or_symlinked_archive_dir_returns_empty(tmp_path):
    evidence = [{"url": "https://example.test/a", "cves": ["CVE-2026-10001"]}]
    assert load_prior_coverage(None, evidence) == []
    assert load_prior_coverage(tmp_path / "does-not-exist", evidence) == []

    real_dir = tmp_path / "real-archive"
    real_dir.mkdir()
    link_dir = tmp_path / "symlink-archive"
    link_dir.symlink_to(real_dir)
    assert load_prior_coverage(link_dir, evidence) == []


def test_empty_source_evidence_returns_empty(tmp_path):
    ts = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
    _write_snapshot(
        tmp_path,
        ts,
        sources=[{"title": "A", "url": "https://example.test/a", "cves": []}],
        control_implications=[_finding("vulnerability_management", [1])],
    )
    assert load_prior_coverage(tmp_path, []) == []


def test_enforces_30_report_window_and_strict_before_timestamp(tmp_path):
    anchor = datetime(2026, 12, 5, 13, 0, 0, tzinfo=timezone.utc)
    url = "https://example.test/recurring-story"
    # 35 strictly earlier reports + 1 equal to anchor + 1 newer than anchor.
    for hours_before in range(1, 36):
        ts = anchor - timedelta(hours=hours_before)
        _write_snapshot(
            tmp_path,
            ts,
            sources=[{"title": "Story", "url": url, "cves": ["CVE-2026-20001"]}],
            control_implications=[_finding("vulnerability_management", [1])],
        )
    _write_snapshot(
        tmp_path,
        anchor,
        sources=[{"title": "Equal", "url": url, "cves": ["CVE-2026-20001"]}],
        control_implications=[_finding("governance", [1])],
    )
    _write_snapshot(
        tmp_path,
        anchor + timedelta(hours=1),
        sources=[{"title": "Future", "url": url, "cves": ["CVE-2026-20001"]}],
        control_implications=[_finding("monitoring", [1])],
    )

    evidence = [{"url": url, "cves": ["CVE-2026-20001"]}]
    results = load_prior_coverage(tmp_path, evidence, before_timestamp=anchor)

    assert len(results) == MAX_PRIOR_REPORTS == 30
    expected_ids = [_archive_slug(anchor - timedelta(hours=h)) for h in range(1, 31)]
    assert [entry["archive_id"] for entry in results] == expected_ids
    assert all(entry["control_ids"] == ["vulnerability_management"] for entry in results)
    assert all(entry["finding_count"] == 1 for entry in results)


def test_skips_symlinks_malformed_legacy_and_virtual_event_entries(tmp_path):
    anchor = datetime(2026, 12, 5, 13, 0, 0, tzinfo=timezone.utc)
    url = "https://example.test/real-signal"

    # Valid v6 snapshot.
    valid_ts = anchor - timedelta(hours=2)
    _write_snapshot(
        tmp_path,
        valid_ts,
        sources=[{"title": "Real Advisory", "url": url, "cves": ["CVE-2026-30001"]}],
        control_implications=[_finding("access_management", [1])],
    )

    # Symlinked snapshot directory.
    outside = tmp_path / "outside"
    _write_snapshot(
        outside,
        anchor - timedelta(hours=1),
        sources=[{"title": "Symlinked", "url": url, "cves": []}],
        control_implications=[_finding("monitoring", [1])],
    )
    (tmp_path / _archive_slug(anchor - timedelta(hours=1))).symlink_to(
        outside / _archive_slug(anchor - timedelta(hours=1))
    )

    # Symlinked evidence-manifest.json inside real directory.
    sym_manifest_dir = tmp_path / _archive_slug(anchor - timedelta(hours=3))
    sym_manifest_dir.mkdir()
    (sym_manifest_dir / "evidence-manifest.json").symlink_to(
        tmp_path / _archive_slug(valid_ts) / "evidence-manifest.json"
    )

    # Malformed directory names and bad JSON.
    (tmp_path / "not-a-timestamp").mkdir()
    (tmp_path / "2026-99-99T00-00-00Z").mkdir()
    bad_json_dir = tmp_path / _archive_slug(anchor - timedelta(hours=4))
    bad_json_dir.mkdir()
    (bad_json_dir / "evidence-manifest.json").write_text("{broken", encoding="utf-8")

    # Mismatched directory slug vs generated_at.
    _write_snapshot(
        tmp_path,
        anchor - timedelta(hours=5),
        slug_override=_archive_slug(anchor - timedelta(hours=6)),
        sources=[{"title": "Mismatched", "url": url, "cves": []}],
        control_implications=[_finding("change_management", [1])],
    )

    # Legacy schema v1 / contract v4 / missing plan.
    _write_snapshot(
        tmp_path,
        anchor - timedelta(hours=7),
        schema_version=1,
        report_contract_version=1,
        omit_plan=True,
        sources=[{"title": "Legacy", "url": url, "cves": []}],
    )
    _write_snapshot(
        tmp_path,
        anchor - timedelta(hours=8),
        schema_version=3,
        report_contract_version=4,
        sources=[{"title": "V4", "url": url, "cves": []}],
        control_implications=[_finding("data_protection", [1])],
    )

    # Virtual event promotion marker must be excluded.
    _write_snapshot(
        tmp_path,
        anchor - timedelta(hours=9),
        sources=[
            {
                "title": "[Virtual Event] Vendor Security Summit",
                "url": url,
                "cves": ["CVE-2026-30001"],
                "snippet": "Join our webinar.",
            }
        ],
        control_implications=[_finding("governance", [1])],
    )

    results = load_prior_coverage(
        tmp_path,
        [{"url": url, "cves": ["CVE-2026-30001"]}],
        before_timestamp=anchor,
    )
    assert len(results) == 1
    assert results[0]["archive_id"] == _archive_slug(valid_ts)
    assert results[0]["control_ids"] == ["access_management"]


def test_canonical_url_and_cve_matching_excludes_foreign_urls_cves_and_prose(tmp_path):
    anchor = datetime(2026, 12, 5, 13, 0, 0, tzinfo=timezone.utc)
    ts1 = anchor - timedelta(hours=1)
    ts2 = anchor - timedelta(hours=2)

    # Snapshot 1 matches by canonicalized URL only (different host case, :443, fragment),
    # and carries an extra foreign CVE and prose that must not leak.
    _write_snapshot(
        tmp_path,
        ts1,
        sources=[
            {
                "title": "Prior Title With Unverified Prose",
                "url": "HTTPS://EXAMPLE.TEST:443/news/./advisory-1#section",
                "cves": ["CVE-2026-99999"],
                "snippet": "DO_NOT_LEAK_SNIPPET_PROSE",
            },
            {
                "title": "Uncited Source",
                "url": "https://example.test/news/uncited-current",
                "cves": ["CVE-2026-77777"],
            },
        ],
        control_implications=[
            _finding(
                "third_party_risk",
                [1],
                excerpt="DO_NOT_LEAK_FINDING_EXCERPT",
            )
        ],
    )

    # Snapshot 2 matches ONLY by CVE (prior URL is foreign and must NEVER appear).
    _write_snapshot(
        tmp_path,
        ts2,
        sources=[
            {
                "title": "Foreign Publisher Story",
                "url": "https://foreign.example.invalid/never-leak-this-url",
                "cves": ["cve-2026-40001", "CVE-2026-88888"],
                "snippet": "FOREIGN_PROSE_MUST_NOT_APPEAR",
            }
        ],
        control_implications=[
            _finding("vulnerability_management", [1]),
            _finding("incident_response", [1]),
        ],
    )

    current_evidence = [
        {"url": "https://example.test/news/advisory-1", "cves": []},
        {"url": "https://example.test/news/new-cve-article", "cves": ["CVE-2026-40001"]},
        {"url": "https://example.test/news/uncited-current", "cves": ["CVE-2026-77777"]},
    ]
    results = load_prior_coverage(tmp_path, current_evidence, before_timestamp=anchor)
    serialized = json.dumps(results)

    assert len(results) == 2
    assert results[0] == {
        "archive_id": _archive_slug(ts1),
        "published_at": ts1.isoformat().replace("+00:00", "Z"),
        "matched_source_ids": [1],
        "matched_urls": ["https://example.test/news/advisory-1"],
        "matched_cves": [],
        "control_ids": ["third_party_risk"],
        "finding_count": 1,
    }
    assert results[1] == {
        "archive_id": _archive_slug(ts2),
        "published_at": ts2.isoformat().replace("+00:00", "Z"),
        "matched_source_ids": [2],
        "matched_urls": [],
        "matched_cves": ["CVE-2026-40001"],
        "control_ids": ["incident_response", "vulnerability_management"],
        "finding_count": 2,
    }
    for forbidden in (
        "foreign.example.invalid",
        "CVE-2026-99999",
        "CVE-2026-88888",
        "DO_NOT_LEAK_SNIPPET_PROSE",
        "DO_NOT_LEAK_FINDING_EXCERPT",
        "FOREIGN_PROSE_MUST_NOT_APPEAR",
        "uncited-current",
    ):
        assert forbidden not in serialized


def test_regulatory_changes_count_toward_prior_finding_count(tmp_path):
    anchor = datetime(2026, 12, 5, 13, 0, 0, tzinfo=timezone.utc)
    ts = anchor - timedelta(hours=3)
    url = "https://www.sec.gov/rules/final/example"
    _write_snapshot(
        tmp_path,
        ts,
        sources=[{"title": "SEC Final Rule", "url": url, "cves": []}],
        regulatory_changes=[
            {
                "source_id": 1,
                "change": "final reporting rule",
                "jurisdiction": "United States",
                "evidence_excerpt": "The United States final reporting rule takes effect.",
            }
        ],
    )
    results = load_prior_coverage(tmp_path, [{"url": url, "cves": []}], before_timestamp=anchor)
    assert len(results) == 1
    assert results[0]["control_ids"] == []
    assert results[0]["finding_count"] == 1
    assert results[0]["matched_urls"] == [url]


def test_prompt_is_byte_identical_when_prior_coverage_is_absent_or_empty():
    service = GRCModelService(
        model_name="openrouter/" + ARGON_ROUTE.model_id,
        max_tokens=8000,
        activation=RouteActivation.OFFLINE,
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, json={})),
    )

    class FixedDate(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 4, tzinfo=timezone.utc)

    with patch("services.model_service.datetime", FixedDate):
        baseline = service._create_report_prompt(CASE["analysis_data"], CASE["feed_info"])
        with_none = service._create_report_prompt(
            CASE["analysis_data"], CASE["feed_info"], prior_coverage=None
        )
        with_empty = service._create_report_prompt(
            CASE["analysis_data"], CASE["feed_info"], prior_coverage=[]
        )
        with_foreign_only = service._create_report_prompt(
            CASE["analysis_data"],
            CASE["feed_info"],
            prior_coverage=[
                {
                    "archive_id": "2026-11-03T13-00-00Z",
                    "published_at": "2026-11-03T13:00:00Z",
                    "matched_urls": ["https://foreign.example/not-in-run"],
                    "matched_cves": ["CVE-2026-00001"],
                    "control_ids": ["monitoring"],
                    "finding_count": 1,
                }
            ],
        )

    assert baseline == with_none == with_empty == with_foreign_only
    assert "PRIOR ARCHIVE CONTEXT" not in baseline


def test_prompt_appends_bounded_prior_context_block_and_sanitizes_fields():
    evidence = CASE["analysis_data"]["source_evidence"]
    matched_url = evidence[1]["url"]
    prior_entries = [
        {
            "archive_id": "2026-11-03T13-00-00Z",
            "published_at": "2026-11-03T13:00:00Z",
            "matched_source_ids": [2, 999],
            "matched_urls": [matched_url, "https://foreign.invalid/drop-me"],
            "matched_cves": ["CVE-2026-00000"],
            "control_ids": ["access_management", "nonexistent_control"],
            "finding_count": 1,
            "evidence_excerpt": "INJECTED_PROSE_MUST_BE_DROPPED",
        }
    ]
    block = format_prior_coverage_block(prior_entries, evidence)
    assert "BEGIN PRIOR ARCHIVE CONTEXT (EDITORIAL DELTA ORIENTATION ONLY)" in block
    assert "END PRIOR ARCHIVE CONTEXT" in block
    assert "MUST NOT" in block or "Never cite" in block
    assert matched_url in block
    assert "access_management" in block
    assert "foreign.invalid" not in block
    assert "CVE-2026-00000" not in block
    assert "nonexistent_control" not in block
    assert "INJECTED_PROSE_MUST_BE_DROPPED" not in block

    service = GRCModelService(
        model_name="openrouter/" + ARGON_ROUTE.model_id,
        max_tokens=8000,
        activation=RouteActivation.OFFLINE,
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, json={})),
    )
    baseline = service._create_report_prompt(CASE["analysis_data"], CASE["feed_info"])
    with_prior = service._create_report_prompt(
        CASE["analysis_data"], CASE["feed_info"], prior_coverage=prior_entries
    )
    assert with_prior.startswith(baseline)
    assert with_prior[len(baseline) :] == block


def test_workflow_passes_prior_coverage_only_when_archive_dir_matches(tmp_path, monkeypatch):
    article_url = "https://example.test/workflow-article"
    snap_ts = datetime(2026, 12, 4, 13, 0, 0, tzinfo=timezone.utc)
    _write_snapshot(
        tmp_path,
        snap_ts,
        sources=[{"title": "Workflow Advisory", "url": article_url, "cves": ["CVE-2026-50001"]}],
        control_implications=[_finding("vulnerability_management", [1])],
    )

    feed_data = {
        "title": "SentryDigest",
        "link": "https://sentrydigest.ricomanifesto.com/",
        "last_updated": "Sat, 05 Dec 2026 13:00:00 GMT",
        "entries": [
            {
                "title": "Workflow Advisory",
                "link": article_url,
                "description": "Critical CVE-2026-50001 affects managed enterprise backups.",
                "content": "Critical CVE-2026-50001 affects managed enterprise backups.",
                "published": "Sat, 05 Dec 2026 12:00:00 GMT",
            }
        ],
    }

    async def fake_fetch(_feed_url):
        return feed_data

    async def fake_enrich(articles):
        return articles

    async def fake_reg(evidence, model_deadline=None):
        return [{**item, "effective_date_evidence": None} for item in evidence]

    captured_calls: list[dict] = []

    class FakeModelService:
        def __init__(self, **_kwargs):
            pass

        async def analyze_articles_for_grc(self, articles: list[ArticleInput]):
            return {
                "grc_article_indices": [0],
                "grc_articles": [{"title": articles[0].title, "url": articles[0].url}],
                "summary": {"total_articles": 1, "grc_relevant_count": 1},
                "analysis": {
                    "regulations_mentioned": [],
                    "frameworks_referenced": [],
                    "industries_affected": [],
                    "regulatory_bodies": [],
                    "risk_categories": [],
                },
            }

        async def generate_grc_report(self, _analysis, _feed, **kwargs):
            captured_calls.append(kwargs)
            from services.model_service import GRCReportGeneration

            return GRCReportGeneration(
                content="## Executive Summary\nTest.",
                resolved_model="example/model",
                report_plan=None,
            )

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich)
    monkeypatch.setattr(workflow_mod, "enrich_regulatory_sources", fake_reg)
    monkeypatch.setattr(workflow_mod, "GRCModelService", FakeModelService)

    # Without archive_dir: prior_coverage keyword is NOT passed.
    asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://sentrydigest.ricomanifesto.com/feed.xml",
            GRCAnalysisConfig(),
        )
    )
    assert captured_calls[-1] == {}

    # With matching archive_dir: prior_coverage keyword IS passed.
    asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://sentrydigest.ricomanifesto.com/feed.xml",
            GRCAnalysisConfig(),
            archive_dir=tmp_path,
        )
    )
    assert "prior_coverage" in captured_calls[-1]
    assert len(captured_calls[-1]["prior_coverage"]) == 1
    assert captured_calls[-1]["prior_coverage"][0]["archive_id"] == _archive_slug(snap_ts)


def test_generate_report_cli_forwards_archive_dir_and_workflow_passes_it(tmp_path, monkeypatch):
    cli_path = REPO_ROOT / "scripts" / "generate_report.py"
    spec = importlib.util.spec_from_file_location("generate_report_cli_prior", cli_path)
    assert spec is not None and spec.loader is not None
    cli = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = cli
    spec.loader.exec_module(cli)

    observed: dict = {}

    async def fake_workflow(feed_url, config, model_deadline=None, archive_dir=None):
        observed["archive_dir"] = archive_dir
        from models.api import Report, ReportMetadata, WorkflowResponse

        return WorkflowResponse(
            status="completed",
            report=Report(
                title="GRC Report",
                content="body",
                generated_at=datetime(2026, 12, 5, 13, 0, 0, tzinfo=timezone.utc),
            ),
            metadata=ReportMetadata(article_count=1, grc_article_count=1, analysis_mode="model"),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    output_path = tmp_path / "report-data.json"
    archive_dir = tmp_path / "archive"
    archive_dir.mkdir()

    code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--model",
            "openrouter/example/model",
            "--archive-dir",
            str(archive_dir),
            "--output",
            str(output_path),
        ],
        env={},
    )
    assert code == 0
    assert observed["archive_dir"] == archive_dir

    workflow_yml = (REPO_ROOT / ".github/workflows/generate-report.yml").read_text(encoding="utf-8")
    assert "--archive-dir" in workflow_yml
    assert "site/archive" in workflow_yml


def test_load_prior_coverage_surfaces_bounded_30d_glinet_thread_without_leaking_prose(tmp_path):
    anchor = datetime(2026, 12, 6, 13, 13, 3, tzinfo=timezone.utc)
    nov_ts = datetime(2026, 11, 23, 12, 23, 12, tzinfo=timezone.utc)
    too_old_ts = datetime(2026, 11, 5, 12, 0, 0, tzinfo=timezone.utc)

    _write_snapshot(
        tmp_path,
        nov_ts,
        sources=[
            {
                "title": "Hackers Exploited GL.iNet Cloud Flaw to Install Malware on Routers and KVM Devices",
                "url": "https://thehackernews.com/2026/11/hackers-exploited-glinet-cloud-flaw-to.html",
                "cves": [],
                "snippet": (
                    "Hackers exploited a vulnerability in GL.iNet's GoodCloud remote management "
                    "service to install malware on some customer routers and KVM devices. "
                    "PRIOR_SNIPPET_PROSE_MUST_NOT_LEAK"
                ),
            }
        ],
        control_implications=[
            _finding(
                "third_party_risk",
                [1],
                focus="GL.iNet GoodCloud remote management service",
                excerpt="PRIOR_EXCERPT_PROSE_MUST_NOT_LEAK",
            )
        ],
    )
    # Past 30-day window: must abstain from inferred thread matching.
    _write_snapshot(
        tmp_path,
        too_old_ts,
        sources=[
            {
                "title": "Older GL.iNet router advisory",
                "url": "https://news.example.invalid/old-glinet",
                "cves": [],
                "snippet": "GL.iNet router firmware security notice.",
            }
        ],
        control_implications=[
            _finding("vulnerability_management", [1], focus="GL.iNet router firmware")
        ],
    )
    # Generic security terms only: must abstain.
    _write_snapshot(
        tmp_path,
        datetime(2026, 11, 28, 12, 0, 0, tzinfo=timezone.utc),
        sources=[
            {
                "title": "Hackers exploit cloud flaw to install malware on routers and devices",
                "url": "https://news.example.invalid/generic-routers",
                "cves": [],
                "snippet": "Critical vulnerability in cloud remote management service during breach.",
            }
        ],
        control_implications=[_finding("monitoring", [1], focus="cloud flaw on routers")],
    )

    current_evidence = [
        {
            "title": "GL.iNet admits using reverse shells on routers during breach response",
            "url": "https://www.bleepingcomputer.com/news/security/glinet-admits-using-reverse-shells-on-routers-during-breach-response/",
            "cves": [],
            "snippet": (
                "GL.iNet has confirmed it initiated reverse-shell connections to customer routers "
                "while responding to a November security breach."
            ),
        }
    ]

    results = load_prior_coverage(tmp_path, current_evidence, before_timestamp=anchor)
    assert len(results) == 1
    entry = results[0]
    assert entry["archive_id"] == _archive_slug(nov_ts)
    assert entry["matched_source_ids"] == [1]
    assert entry["matched_urls"] == []
    assert entry["matched_cves"] == []
    assert entry["control_ids"] == ["third_party_risk"]
    assert entry["finding_count"] == 1
    assert entry["match_basis"] == "inferred_30d_thread"
    assert entry["days_apart"] == 13
    assert entry["shared_terms"] == ["GL.iNet"]

    serialized = json.dumps(results)
    for forbidden in (
        "thehackernews.com",
        "PRIOR_SNIPPET_PROSE_MUST_NOT_LEAK",
        "PRIOR_EXCERPT_PROSE_MUST_NOT_LEAK",
        "GoodCloud",
        "old-glinet",
    ):
        assert forbidden not in serialized

    block = format_prior_coverage_block(results, current_evidence)
    assert "BEGIN PRIOR ARCHIVE CONTEXT (EDITORIAL DELTA ORIENTATION ONLY)" in block
    assert "inferred_30d_thread" in block
    assert "GL.iNet" in block
    assert "third_party_risk" in block
    assert "thehackernews.com" not in block
    assert "MUST NOT" in block


def test_format_prior_coverage_block_drops_foreign_shared_terms_for_inferred_entries():
    evidence = [
        {
            "title": "GL.iNet admits using reverse shells on routers during breach response",
            "url": "https://example.test/current-glinet",
            "cves": [],
            "snippet": "GL.iNet confirmed reverse-shell connections to customer routers.",
        }
    ]
    crafted = [
        {
            "archive_id": "2026-11-23T12-23-12Z",
            "published_at": "2026-11-23T12:23:12Z",
            "matched_source_ids": [1, 42],
            "matched_urls": ["https://foreign.example/drop-me"],
            "matched_cves": [],
            "control_ids": ["third_party_risk", "bogus_control"],
            "finding_count": 1,
            "match_basis": "inferred_30d_thread",
            "days_apart": 13,
            "shared_terms": ["GL.iNet", "InjectedEntity", "GoodCloud"],
            "prior_headline": "MUST_NOT_SURVIVE",
        },
        {
            "archive_id": "2026-11-22T12-00-00Z",
            "published_at": "2026-11-22T12:00:00Z",
            "matched_source_ids": [1],
            "matched_urls": [],
            "matched_cves": [],
            "control_ids": ["third_party_risk"],
            "finding_count": 1,
            "match_basis": "inferred_30d_thread",
            "days_apart": 14,
            "shared_terms": ["OnlyForeignEntity"],
        },
    ]

    block = format_prior_coverage_block(crafted, evidence)
    assert "GL.iNet" in block
    assert "InjectedEntity" not in block
    assert "GoodCloud" not in block
    assert "OnlyForeignEntity" not in block
    assert "2026-11-22T12-00-00Z" not in block
    assert "foreign.example" not in block
    assert "bogus_control" not in block
    assert "MUST_NOT_SURVIVE" not in block
