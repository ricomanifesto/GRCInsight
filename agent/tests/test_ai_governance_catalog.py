"""Tests for additive report catalog v7, ai_and_agentic_governance, and v6 immutability."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import runpy
import subprocess

import pytest

from core import entities, report_evidence, report_plan
from core.prior_coverage import COMPATIBLE_CONTRACT_VERSIONS, load_prior_coverage
from core.report_catalog import (
    CATALOG,
    CATALOG_PATH,
    CATALOG_PATHS,
    SCHEMA_PATH,
    SCHEMA_PATHS,
    load_catalog,
    report_plan_schema,
)
from core.reporting_identity import reporting_fragment

REPO_ROOT = Path(__file__).resolve().parents[2]
SITE_DIR = REPO_ROOT / "site"
RENDERER_JS = SITE_DIR / "static" / "renderer.js"

EXPECTED_V6_CONTROLS = [
    "access_management",
    "vulnerability_management",
    "incident_response",
    "third_party_risk",
    "data_protection",
    "change_management",
    "monitoring",
    "governance",
    "active_exploitation_response",
]

EXPECTED_AI_KEYWORDS = [
    "prompt injection",
    "indirect injection",
    "ai agent",
    "agentic",
    "tool poisoning",
    "mcp",
    "model weights",
    "model distillation",
    "abliterated",
    "iso 42001",
    "iso/iec 42001",
    "nist ai rmf",
    "eu ai act",
    "mitre atlas",
    "frontier model",
    "eval grader",
]


def _ai_governance_fixture() -> tuple[list[dict], dict]:
    excerpt = (
        "Security researchers found that a malicious coding-agent skill package used indirect "
        "prompt injection in repository metadata to invoke shell tools outside approved workspace "
        "permissions and bypass pre-deployment evaluation checks."
    )
    url = "https://security.example/advisories/2026/12/23/agent-skill-prompt-injection"
    sources = [
        {
            "title": "Malicious Coding-Agent Skill Package Uses Indirect Prompt Injection",
            "url": url,
            "digest_url": (
                "https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#"
                + reporting_fragment(url)
            ),
            "cves": [],
            "snippet": excerpt,
            "article_evidence": [
                {
                    "origin": "summary",
                    "text": excerpt,
                    "extraction_version": 1,
                    "raw_text": excerpt,
                }
            ],
        }
    ]
    plan_payload = {
        "regulatory_changes": [],
        "industry_impacts": [],
        "executive_brief": {
            "paragraphs": [
                {
                    "text": (
                        "Indirect prompt injection inside a malicious coding-agent skill package "
                        "demonstrates how untrusted repository metadata can cross tool-permission "
                        "boundaries and bypass evaluation checks. Security and AI governance "
                        "owners should verify whether deployed agents isolate untrusted context "
                        "and enforce skill provenance before granting shell permissions."
                    ),
                    "source_ids": [1],
                }
            ]
        },
        "control_implications": [
            {
                "control_id": "ai_and_agentic_governance",
                "priority": "high",
                "source_ids": [1],
                "focus": "malicious coding-agent skill package",
                "evidence_origin": "summary",
                "evidence_excerpt": excerpt,
                "headline": (
                    "Malicious coding-agent skill package bypasses tool permissions through "
                    "indirect prompt injection"
                ),
                "significance": (
                    "Indirect prompt injection from repository metadata triggering shell tools "
                    "outside workspace boundaries tests agent tool-permission controls, skill "
                    "provenance checks and pre-deployment evaluation gates."
                ),
            }
        ],
    }
    return sources, plan_payload


def test_v6_catalog_and_schema_remain_immutable():
    v6_catalog = load_catalog(6)
    v6_schema = report_plan_schema(6)

    assert CATALOG_PATHS[6].name == "report-catalog-v6.json"
    assert SCHEMA_PATHS[6].name == "report-v6.schema.json"
    assert v6_catalog["contract_version"] == 6
    assert list(v6_catalog["controls"]) == EXPECTED_V6_CONTROLS
    assert "ai_and_agentic_governance" not in v6_catalog["controls"]
    assert (
        "ai_and_agentic_governance" not in v6_catalog["decision_frames"]["governance"]["controls"]
    )
    assert "AI and agentic system governance" not in v6_catalog["risk_category_keywords"]

    v6_enum = v6_schema["properties"]["control_implications"]["items"]["properties"]["control_id"][
        "enum"
    ]
    assert v6_enum == EXPECTED_V6_CONTROLS
    assert "ai_and_agentic_governance" not in v6_enum

    with pytest.raises(ValueError, match="unsupported report catalog"):
        load_catalog(99)
    with pytest.raises(ValueError, match="unsupported report plan schema"):
        report_plan_schema(99)


def test_v7_catalog_schema_and_risk_keywords_preserve_v6_additively():
    v6_catalog = load_catalog(6)
    v7_catalog = load_catalog(7)
    v7_schema = report_plan_schema(7)

    assert CATALOG_PATH.name == "report-catalog-v7.json"
    assert SCHEMA_PATH.name == "report-v7.schema.json"
    assert report_evidence.REPORT_CONTRACT_VERSION == 7
    assert CATALOG == v7_catalog
    assert v7_catalog["contract_version"] == 7

    for section in (
        "priorities",
        "sectors",
        "finding_labels",
        "evidence_note",
        "regulatory_publishers",
    ):
        assert v7_catalog[section] == v6_catalog[section]

    for control_id in EXPECTED_V6_CONTROLS:
        assert v7_catalog["controls"][control_id] == v6_catalog["controls"][control_id]

    assert list(v7_catalog["controls"]) == [*EXPECTED_V6_CONTROLS, "ai_and_agentic_governance"]
    assert (
        v7_catalog["controls"]["ai_and_agentic_governance"]["label"] == "AI and agentic governance"
    )
    assert "ai_and_agentic_governance" in v7_catalog["decision_frames"]["governance"]["controls"]
    assert v7_schema["properties"]["control_implications"]["items"]["properties"]["control_id"][
        "enum"
    ] == [*EXPECTED_V6_CONTROLS, "ai_and_agentic_governance"]

    for category, keywords in v6_catalog["risk_category_keywords"].items():
        assert v7_catalog["risk_category_keywords"][category] == keywords
    assert (
        v7_catalog["risk_category_keywords"]["AI and agentic system governance"]
        == EXPECTED_AI_KEYWORDS
    )

    assert "AI and agentic system governance" in entities.detect_risk_categories(
        "Indirect injection against an MCP server exposed agent tool poisoning risks."
    )
    assert "AI and agentic system governance" in entities.detect_risk_categories(
        "Auditors mapped frontier model controls to ISO/IEC 42001 and MITRE ATLAS."
    )
    # Boundary-aware matching prevents short acronym false positives inside unrelated words.
    assert "AI and agentic system governance" not in entities.detect_risk_categories(
        "McPherson regional utility published its annual water quality schedule."
    )


def test_v7_ai_governance_finding_validates_renders_and_grounds_cleanly():
    sources, plan_payload = _ai_governance_fixture()

    parsed = report_plan.parse_report_plan(json.dumps(plan_payload), sources)
    assert parsed.contract_version == 7
    body = report_plan.render_report_plan(parsed, sources, include_digest=True)
    report_plan.validate_rendered_report(body, parsed, sources, include_digest=True)
    assert report_plan.narrative_warnings(parsed, sources) == []

    context = report_plan.finding_evidence_context(body, parsed, sources, include_digest=True)
    assert len(context) == 2
    assert all(ids == [1] for ids in context.values())

    assert "AI and agentic governance" in body
    assert "AI systems and security governance owner" in body
    assert "Agent and tool permission scope, untrusted-context isolation checks" in body
    assert (
        "ISO/IEC 42001:2023 A.6 (AI system lifecycle), A.8 (information for interested parties), "
        "A.9 (use of AI systems); NIST AI RMF 1.0 GOVERN 1, MAP 3, MEASURE 2, MANAGE 2; "
        "OWASP Top 10 for LLM and Agentic Applications; MITRE ATLAS"
    ) in body

    # Historical v6 contract rejects v7-only control_id.
    with pytest.raises(ValueError, match="unsupported selection"):
        report_plan.load_report_plan(plan_payload, sources, contract_version=6)
    with pytest.raises(report_plan.ReportQualityError, match="unsupported selection"):
        report_plan.parse_report_plan(json.dumps(plan_payload), sources, contract_version=6)


def test_archived_v6_and_live_site_verify_without_rewrites(tmp_path):
    checker = runpy.run_path(str(REPO_ROOT / "scripts/site_report_checks.py"))

    # Verify a pinned historical v6 archive snapshot continues to verify without rewrites.
    v6_archive_dir = SITE_DIR / "archive" / "2026-12-23T17-09-42Z"
    v6_report_md = (v6_archive_dir / "report.md").read_text(encoding="utf-8")
    v6_manifest_text = (v6_archive_dir / "evidence-manifest.json").read_text(encoding="utf-8")
    v6_manifest_data = json.loads(v6_manifest_text)
    assert v6_manifest_data["report_contract_version"] == 6

    v6_metadata = checker["report_metadata"](v6_report_md)
    validated_v6 = checker["validate_evidence_manifest"](
        v6_report_md,
        v6_metadata,
        v6_manifest_text,
        require_current_schema=True,
        require_current_contract=False,
    )
    assert validated_v6["report_contract_version"] == 6
    assert checker["find_reader_surface_defect"](v6_report_md, manifest=validated_v6) is None

    # New publication checks still require the current contract when --require-current-contract is set.
    with pytest.raises(SystemExit, match="current report contract"):
        checker["validate_evidence_manifest"](
            v6_report_md,
            v6_metadata,
            v6_manifest_text,
            require_current_schema=True,
            require_current_contract=True,
        )

    # Verify the checked-in rolling root verifies cleanly across contract cutovers (>= v7)
    # without pinning strict equality to a future REPORT_CONTRACT_VERSION before publication.
    index_md = (SITE_DIR / "index.md").read_text(encoding="utf-8")
    live_manifest_text = (SITE_DIR / "evidence-manifest.json").read_text(encoding="utf-8")
    live_metadata = checker["report_metadata"](index_md)
    validated_live = checker["validate_evidence_manifest"](
        index_md,
        live_metadata,
        live_manifest_text,
        require_current_schema=True,
        require_current_contract=False,
    )
    assert validated_live["report_contract_version"] >= 7
    assert checker["find_reader_surface_defect"](index_md, manifest=validated_live) is None

    # Prior coverage accepts v5, v6, and v7 snapshots together.
    assert COMPATIBLE_CONTRACT_VERSIONS == frozenset({5, 6, 7})
    anchor = datetime(2026, 12, 24, 13, 0, 0, tzinfo=timezone.utc)
    shared_url = "https://security.example/advisories/2026/12/23/agent-skill-prompt-injection"
    for offset_hours, version, control_id in (
        (48, 5, "governance"),
        (24, 6, "active_exploitation_response"),
        (6, 7, "ai_and_agentic_governance"),
    ):
        ts = anchor - timedelta(hours=offset_hours)
        slug = ts.strftime("%Y-%m-%dT%H-%M-%SZ")
        snap = tmp_path / slug
        snap.mkdir()
        payload = {
            "schema_version": 3,
            "report_contract_version": version,
            "generated_at": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sources": [{"title": f"Report v{version}", "url": shared_url, "cves": []}],
            "report_plan": {
                "regulatory_changes": [],
                "control_implications": [
                    {
                        "control_id": control_id,
                        "priority": "high",
                        "source_ids": [1],
                        "focus": "shared advisory",
                        "evidence_origin": "summary",
                        "evidence_excerpt": "Shared advisory excerpt.",
                    }
                ],
                "industry_impacts": [],
            },
        }
        (snap / "evidence-manifest.json").write_text(json.dumps(payload), encoding="utf-8")

    matches = load_prior_coverage(
        tmp_path,
        [{"url": shared_url, "cves": []}],
        before_timestamp=anchor,
    )
    assert len(matches) == 3
    assert [entry["control_ids"] for entry in matches] == [
        ["ai_and_agentic_governance"],
        ["active_exploitation_response"],
        ["governance"],
    ]


def test_renderer_gates_ai_governance_coverage_by_catalog_era_and_finding():
    sources, plan_payload = _ai_governance_fixture()
    parsed = report_plan.parse_report_plan(json.dumps(plan_payload), sources)
    body = report_plan.render_report_plan(parsed, sources, include_digest=True)
    rows = [
        {
            "focus": plan_payload["control_implications"][0]["focus"],
            "headline": plan_payload["control_implications"][0]["headline"],
            "control": "AI and agentic governance",
            "owner": "AI systems and security governance owner",
            "priority": "High",
            "evidence": plan_payload["control_implications"][0]["evidence_excerpt"],
        }
    ]
    v7_markdown = (
        "# GRC Intelligence Report - 2026-12-23\n" "**Generated:** 2026-12-23T19:00:00Z\n\n" + body
    )
    script = """
const fs = require('fs'), vm = require('vm');
const context = { window: {} };
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), context);
const { markdown, rows } = JSON.parse(fs.readFileSync(0, 'utf8'));
const html = context.window.GRCInsightRenderer.renderReportDocument(markdown, rows);
process.stdout.write(html);
"""
    result = subprocess.run(
        ["node", "-e", script, str(RENDERER_JS)],
        input=json.dumps({"markdown": v7_markdown, "rows": rows}),
        capture_output=True,
        text=True,
        check=True,
    )
    html = result.stdout
    assert "Findings span 1 of 10 control areas" in html
    assert '<th scope="row">AI and agentic governance</th>' in html
