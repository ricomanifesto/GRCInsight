"""Contract tests for the machine-readable site/current-findings.json feed."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "agent" / "tests"))

import build_site  # noqa: E402
import check_site_report  # noqa: E402
from core.report_plan import load_report_plan, render_report_plan  # noqa: E402
from core.reporting_identity import reporting_fragment  # noqa: E402
from public_site import emitted_origin  # noqa: E402

EXPECTED_KEYS = {
    "schema_version",
    "report_date",
    "generated_at",
    "report_url",
    "finding_count",
    "controls",
    "cited_article_count",
    "reporting_fragments",
}
FRAGMENT_RE = re.compile(r"^reporting-[0-9a-f]{12}$")


def _sample_report(
    generated_at: str = "2026-12-05T13:13:23.203505Z",
) -> tuple[str, dict, dict]:
    """Return (markdown, metadata, manifest) for a valid v6 report with uncited sources."""
    sources = [
        {
            "title": "Critical Flaw in Backup Console Actively Exploited",
            "url": "https://example.test/news/backup-console-flaw",
            "digest_url": (
                "https://sentrydigest.ricomanifesto.com/archive/2026-12-05/#"
                + reporting_fragment("https://example.test/news/backup-console-flaw")
            ),
            "cves": [],
            "snippet": (
                "Security teams warned that an actively exploited flaw in Backup Console "
                "requires immediate patching across managed enterprise environments."
            ),
            "article_evidence": [
                {
                    "origin": "summary",
                    "extraction_version": 1,
                    "raw_text": (
                        "Security teams warned that an actively exploited flaw in Backup Console "
                        "requires immediate patching across managed enterprise environments."
                    ),
                    "text": (
                        "Security teams warned that an actively exploited flaw in Backup Console "
                        "requires immediate patching across managed enterprise environments."
                    ),
                }
            ],
            "effective_date_evidence": None,
        },
        {
            "title": "Browser Certificate Policy Changes Announced for 2027",
            "url": "https://example.test/news/cert-policy-2027",
            "digest_url": (
                "https://sentrydigest.ricomanifesto.com/archive/2026-12-05/#"
                + reporting_fragment("https://example.test/news/cert-policy-2027")
            ),
            "cves": [],
            "snippet": (
                "Major browser vendors announced a certificate policy change affecting legacy "
                "certificate authority chains starting in March 2027."
            ),
            "article_evidence": [
                {
                    "origin": "summary",
                    "extraction_version": 1,
                    "raw_text": (
                        "Major browser vendors announced a certificate policy change affecting legacy "
                        "certificate authority chains starting in March 2027."
                    ),
                    "text": (
                        "Major browser vendors announced a certificate policy change affecting legacy "
                        "certificate authority chains starting in March 2027."
                    ),
                }
            ],
            "effective_date_evidence": None,
        },
        {
            "title": "Uncited Background Industry Roundup",
            "url": "https://example.test/news/uncited-roundup",
            "digest_url": (
                "https://sentrydigest.ricomanifesto.com/archive/2026-12-05/#"
                + reporting_fragment("https://example.test/news/uncited-roundup")
            ),
            "cves": [],
            "snippet": (
                "An industry roundup summarizes general security trends across multiple regions "
                "without naming a specific control gap."
            ),
            "article_evidence": [
                {
                    "origin": "summary",
                    "extraction_version": 1,
                    "raw_text": (
                        "An industry roundup summarizes general security trends across multiple regions "
                        "without naming a specific control gap."
                    ),
                    "text": (
                        "An industry roundup summarizes general security trends across multiple regions "
                        "without naming a specific control gap."
                    ),
                }
            ],
            "effective_date_evidence": None,
        },
        {
            "title": "Second Active Exploitation Report for Identity Portal",
            "url": "https://example.test/news/identity-portal-flaw",
            "digest_url": (
                "https://sentrydigest.ricomanifesto.com/archive/2026-12-05/#"
                + reporting_fragment("https://example.test/news/identity-portal-flaw")
            ),
            "cves": [],
            "snippet": (
                "Attackers are actively exploiting a critical flaw in Identity Portal "
                "deployments exposed to external networks."
            ),
            "article_evidence": [
                {
                    "origin": "summary",
                    "extraction_version": 1,
                    "raw_text": (
                        "Attackers are actively exploiting a critical flaw in Identity Portal "
                        "deployments exposed to external networks."
                    ),
                    "text": (
                        "Attackers are actively exploiting a critical flaw in Identity Portal "
                        "deployments exposed to external networks."
                    ),
                }
            ],
            "effective_date_evidence": None,
        },
    ]
    plan_dict = {
        "regulatory_changes": [],
        "control_implications": [
            {
                "control_id": "vulnerability_management",
                "priority": "high",
                "source_ids": [1],
                "focus": "Backup Console",
                "evidence_origin": "summary",
                "evidence_excerpt": sources[0]["snippet"],
                "headline": "Backup Console flaw actively exploited across managed environments",
                "significance": (
                    "Active exploitation of Backup Console indicates urgent remediation risk. "
                    "Vulnerability owners should verify patch coverage across managed systems."
                ),
            },
            {
                "control_id": "change_management",
                "priority": "medium",
                "source_ids": [2],
                "focus": "certificate policy change",
                "evidence_origin": "summary",
                "evidence_excerpt": sources[1]["snippet"],
                "headline": "certificate policy change affects legacy authority chains in 2027",
                "significance": (
                    "Browser distrust of legacy certificate chains can disrupt external services. "
                    "Change owners should inventory affected certificates and schedule migration."
                ),
            },
            {
                "control_id": "vulnerability_management",
                "priority": "high",
                "source_ids": [4],
                "focus": "Identity Portal",
                "evidence_origin": "summary",
                "evidence_excerpt": sources[3]["snippet"],
                "headline": "Identity Portal flaw actively exploited on external networks",
                "significance": (
                    "Active exploitation of externally exposed identity infrastructure increases "
                    "account compromise risk. Vulnerability owners should confirm patching."
                ),
            },
        ],
        "industry_impacts": [],
        "executive_brief": {
            "paragraphs": [
                {
                    "text": (
                        "Active exploitation of Backup Console and Identity Portal requires "
                        "applicability review and patch verification across managed systems."
                    ),
                    "source_ids": [1, 4],
                },
                {
                    "text": (
                        "Planned browser certificate policy changes in 2027 require change "
                        "owners to check whether legacy certificate chains are in use."
                    ),
                    "source_ids": [2],
                },
            ]
        },
    }
    plan = load_report_plan(plan_dict, sources, contract_version=6)
    body = render_report_plan(plan, sources, include_digest=True)
    markdown = (
        "# GRC Intelligence Report - 2026-12-05\n"
        f"**Generated:** {generated_at}\n"
        "**Date of Issue:** December 2026\n"
        "**Analysis Period:** December 2026\n"
        "**Source:** [SentryDigest](https://sentrydigest.ricomanifesto.com/feed.xml)\n"
        "**Source Issue:** [SentryDigest 2026-12-05](https://sentrydigest.ricomanifesto.com/archive/2026-12-05/)\n"
        "**Articles Analyzed:** 4\n"
        "**GRC-Relevant Articles:** 4\n"
        "**Authoring Model:** example/model\n"
        "**Requested Route:** openrouter/example/model\n"
        "**Analysis Mode:** Model-backed\n\n"
        + body
    )
    manifest = {
        "schema_version": 3,
        "report_contract_version": 6,
        "report_plan": plan_dict,
        "generated_at": generated_at,
        "feed_url": "https://sentrydigest.ricomanifesto.com/feed.xml",
        "feed_home_url": "https://sentrydigest.ricomanifesto.com/",
        "digest_issue_date": "2026-12-05",
        "digest_issue_url": "https://sentrydigest.ricomanifesto.com/archive/2026-12-05/",
        "requested_model": "openrouter/example/model",
        "resolved_model": "example/model",
        "sources": sources,
    }
    metadata = check_site_report.report_metadata(markdown)
    return markdown, metadata, manifest


def test_current_findings_payload_exact_v1_schema_and_cited_sources_only():
    markdown, _metadata, manifest = _sample_report()

    payload = build_site.current_findings_payload(markdown, manifest)

    assert set(payload.keys()) == EXPECTED_KEYS
    assert payload["schema_version"] == 1
    assert payload["report_date"] == "2026-12-05"
    assert payload["generated_at"] == "2026-12-05T13:13:23.203505Z"
    assert payload["report_url"] == emitted_origin("GRCInsight")
    assert payload["finding_count"] == 3
    # Sorted, deduplicated control_ids (vulnerability_management appeared twice).
    assert payload["controls"] == ["change_management", "vulnerability_management"]

    expected_fragments = sorted(
        [
            reporting_fragment(manifest["sources"][0]["url"]),
            reporting_fragment(manifest["sources"][1]["url"]),
            reporting_fragment(manifest["sources"][3]["url"]),
        ]
    )
    uncited_fragment = reporting_fragment(manifest["sources"][2]["url"])
    assert payload["reporting_fragments"] == expected_fragments
    assert uncited_fragment not in payload["reporting_fragments"]
    assert payload["cited_article_count"] == len(expected_fragments)
    assert all(FRAGMENT_RE.fullmatch(frag) for frag in payload["reporting_fragments"])


def test_current_findings_deduplicates_grouped_findings_and_includes_regulatory_rows():
    markdown, _metadata, manifest = _sample_report()
    sources = manifest["sources"]
    # Make finding 3 share focus/excerpt/control_id/priority with finding 1 so
    # report_finding_groups merges them into one group while citing both sources 1 and 4.
    sources[3]["snippet"] = sources[0]["snippet"]
    sources[3]["article_evidence"][0]["text"] = sources[0]["snippet"]
    sources[3]["article_evidence"][0]["raw_text"] = sources[0]["snippet"]
    plan_dict = manifest["report_plan"]
    plan_dict["control_implications"][2] = {
        **plan_dict["control_implications"][0],
        "source_ids": [4],
    }
    # Add a primary-source regulatory change citing source 3 (previously uncited).
    sources[2]["title"] = "Final reporting rule"
    sources[2]["url"] = "https://www.sec.gov/rules/final/example"
    sources[2]["digest_url"] = (
        "https://sentrydigest.ricomanifesto.com/archive/2026-12-05/#"
        + reporting_fragment(sources[2]["url"])
    )
    sources[2]["snippet"] = (
        "The United States final reporting rule takes effect on 2027-01-01."
    )
    sources[2]["article_evidence"][0]["text"] = sources[2]["snippet"]
    sources[2]["article_evidence"][0]["raw_text"] = sources[2]["snippet"]
    sources[2]["effective_date_evidence"] = None
    plan_dict["regulatory_changes"] = [
        {
            "source_id": 3,
            "change": "final reporting rule",
            "jurisdiction": "United States",
            "evidence_excerpt": sources[2]["snippet"],
        }
    ]
    plan = load_report_plan(plan_dict, sources, contract_version=6)
    body = render_report_plan(plan, sources, include_digest=True)
    header = markdown.split("\n## ", 1)[0]
    updated_markdown = header + "\n\n" + body

    payload = build_site.current_findings_payload(updated_markdown, manifest, plan)

    # 2 grouped control findings + 1 regulatory change = 3 total findings.
    assert payload["finding_count"] == 3
    assert payload["controls"] == ["change_management", "vulnerability_management"]
    expected_fragments = sorted(reporting_fragment(src["url"]) for src in sources)
    assert payload["reporting_fragments"] == expected_fragments
    assert payload["cited_article_count"] == 4


def test_current_findings_normalizes_utc_timestamp_and_date():
    markdown, _metadata, manifest = _sample_report(generated_at="2026-12-05T01:30:00+02:00")

    payload = build_site.current_findings_payload(markdown, manifest)

    assert payload["generated_at"] == "2026-12-04T23:30:00Z"
    assert payload["report_date"] == "2026-12-04"


def test_build_site_check_detects_missing_or_tampered_current_findings(tmp_path, monkeypatch):
    markdown, _metadata, manifest = _sample_report()
    site_dir = tmp_path / "site"
    archive_dir = site_dir / "archive"
    archive_dir.mkdir(parents=True)
    (site_dir / "index.md").write_text(markdown, encoding="utf-8")
    (site_dir / "index.html").write_text(
        (ROOT / "site" / "index.html").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    manifest_text = json.dumps(manifest, indent=2) + "\n"
    (site_dir / "evidence-manifest.json").write_text(manifest_text, encoding="utf-8")
    manifest_sha = check_site_report.hashlib.sha256(manifest_text.encode("utf-8")).hexdigest()
    state = {
        "schema_version": 1,
        "outcome": "published",
        "report_generated_at": manifest["generated_at"],
        "evidence_manifest_sha256": manifest_sha,
    }
    history = {
        "schema_version": 1,
        "max_entries": 30,
        "history_started_at": manifest["generated_at"],
        "schedule": {"cadence": "daily", "time_utc": "13:00"},
        "events": [
            {
                "event_at": manifest["generated_at"],
                "outcome": "published",
                "report_generated_at": manifest["generated_at"],
                "evidence_manifest_sha256": manifest_sha,
            }
        ],
    }
    (site_dir / "publication-state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    (site_dir / "publication-history.json").write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")

    monkeypatch.setattr(build_site, "REPO_ROOT", tmp_path)
    # Keep this small site out of the full site's shared build cache.
    monkeypatch.setattr(
        build_site, "SITE_BUILD_CACHE_PATH", tmp_path / ".cache" / "site-build-v1.json"
    )
    monkeypatch.setattr(build_site, "SITE_DIR", site_dir)
    monkeypatch.setattr(build_site, "INDEX_MD", site_dir / "index.md")
    monkeypatch.setattr(build_site, "INDEX_HTML", site_dir / "index.html")
    monkeypatch.setattr(build_site, "EVIDENCE_MANIFEST", site_dir / "evidence-manifest.json")
    monkeypatch.setattr(build_site, "CURRENT_FINDINGS", site_dir / "current-findings.json")
    monkeypatch.setattr(build_site, "PUBLICATION_STATE", site_dir / "publication-state.json")
    monkeypatch.setattr(build_site, "PUBLICATION_HISTORY", site_dir / "publication-history.json")
    monkeypatch.setattr(
        build_site,
        "PUBLICATION_HISTORY_INDEX",
        site_dir / "publication-history" / "index.html",
    )
    monkeypatch.setattr(build_site, "ARCHIVE_DIR", archive_dir)

    # Initial build writes current-findings.json formatted with indent=2 + trailing newline.
    monkeypatch.setattr(sys, "argv", ["build_site.py"])
    build_site.main()
    findings_path = site_dir / "current-findings.json"
    assert findings_path.is_file()
    raw = findings_path.read_text(encoding="utf-8")
    assert raw == json.dumps(json.loads(raw), indent=2) + "\n"

    # --check succeeds when untouched.
    monkeypatch.setattr(sys, "argv", ["build_site.py", "--check"])
    build_site.main()

    # --check fails when tampered.
    tampered = json.loads(raw)
    tampered["finding_count"] = 99
    findings_path.write_text(json.dumps(tampered, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match=r"stale generated artifact\(s\):.*site/current-findings\.json"):
        build_site.main()

    # --check fails when missing.
    findings_path.unlink()
    with pytest.raises(SystemExit, match=r"stale generated artifact\(s\):.*site/current-findings\.json"):
        build_site.main()


@pytest.mark.parametrize(
    ("mutator", "pattern"),
    [
        (lambda _p: "{not json", r"invalid JSON"),
        (lambda _p: "[]", r"must be an object"),
        (lambda p: json.dumps({**p, "extra_key": 1}), r"exact schema keys|unsupported|missing"),
        (
            lambda p: json.dumps({k: v for k, v in p.items() if k != "report_date"}),
            r"exact schema keys|unsupported|missing",
        ),
        (lambda p: json.dumps({**p, "schema_version": 2}), r"schema_version"),
        (lambda p: json.dumps({**p, "schema_version": True}), r"schema_version"),
        (lambda p: json.dumps({**p, "report_date": "2026-12-04"}), r"report_date"),
        (lambda p: json.dumps({**p, "report_date": "December 5, 2026"}), r"report_date"),
        (
            lambda p: json.dumps({**p, "generated_at": "2026-12-05T13:13:23.203505+00:00"}),
            r"generated_at",
        ),
        (
            lambda p: json.dumps({**p, "generated_at": "2026-12-04T13:13:23.203505Z"}),
            r"generated_at",
        ),
        (
            lambda p: json.dumps({**p, "report_url": "https://example.invalid/"}),
            r"report_url",
        ),
        (lambda p: json.dumps({**p, "finding_count": 0}), r"finding_count"),
        (lambda p: json.dumps({**p, "finding_count": True}), r"finding_count"),
        (lambda p: json.dumps({**p, "finding_count": 2}), r"finding_count"),
        (
            lambda p: json.dumps({**p, "controls": ["unknown_control"]}),
            r"controls",
        ),
        (
            lambda p: json.dumps(
                {**p, "controls": ["vulnerability_management", "change_management"]}
            ),
            r"controls",
        ),
        (
            lambda p: json.dumps({**p, "controls": ["change_management"]}),
            r"controls",
        ),
        (
            lambda p: json.dumps(
                {
                    **p,
                    "reporting_fragments": [f"#{frag}" for frag in p["reporting_fragments"]],
                }
            ),
            r"reporting_fragments",
        ),
        (
            lambda p: json.dumps(
                {
                    **p,
                    "reporting_fragments": list(reversed(p["reporting_fragments"])),
                }
            ),
            r"reporting_fragments",
        ),
        (
            lambda p: json.dumps({**p, "cited_article_count": 99}),
            r"cited_article_count",
        ),
        (
            lambda p: json.dumps({**p, "cited_article_count": True}),
            r"cited_article_count",
        ),
        (
            lambda p: json.dumps(
                {
                    **p,
                    "reporting_fragments": sorted(
                        p["reporting_fragments"] + ["reporting-000000000000"]
                    ),
                    "cited_article_count": len(p["reporting_fragments"]) + 1,
                }
            ),
            r"reporting_fragments",
        ),
    ],
)
def test_check_site_report_rejects_invalid_current_findings(mutator, pattern):
    markdown, metadata, manifest = _sample_report()
    valid_payload = build_site.current_findings_payload(markdown, manifest)
    # Sanity check: valid payload passes.
    check_site_report.validate_current_findings(
        json.dumps(valid_payload, indent=2) + "\n",
        markdown,
        metadata,
        manifest,
    )

    invalid_text = mutator(deepcopy(valid_payload))
    with pytest.raises(SystemExit, match=pattern):
        check_site_report.validate_current_findings(
            invalid_text,
            markdown,
            metadata,
            manifest,
        )


def test_current_findings_legacy_fallback_without_report_plan():
    sources = [
        {
            "title": "Cited Legacy Article",
            "url": "https://example.test/legacy/cited",
        },
        {
            "title": "Uncited Legacy Article",
            "url": "https://example.test/legacy/uncited",
        },
    ]
    markdown = (
        "# GRC Intelligence Report - 2026-08-13\n"
        "**Generated:** 2026-08-13T13:00:00Z\n\n"
        "## Executive Summary\n"
        "See [Cited Legacy Article](https://example.test/legacy/cited).\n\n"
        "## Source Highlights\n"
        "- [Cited Legacy Article](https://example.test/legacy/cited)\n"
        "- [Uncited Legacy Article](https://example.test/legacy/uncited)\n"
    )
    manifest = {
        "schema_version": 1,
        "generated_at": "2026-08-13T13:00:00Z",
        "sources": sources,
    }

    payload = build_site.current_findings_payload(markdown, manifest)

    assert set(payload.keys()) == EXPECTED_KEYS
    assert payload["schema_version"] == 1
    assert payload["report_date"] == "2026-08-13"
    assert payload["generated_at"] == "2026-08-13T13:00:00Z"
    assert payload["finding_count"] == 1
    assert payload["controls"] == []
    assert payload["reporting_fragments"] == [
        reporting_fragment("https://example.test/legacy/cited")
    ]
    assert payload["cited_article_count"] == 1


def test_generate_report_workflow_stages_current_findings():
    workflow = (ROOT / ".github" / "workflows" / "generate-report.yml").read_text(encoding="utf-8")
    publish_adds = [
        line.strip()
        for line in workflow.splitlines()
        if "git add site/index.md" in line
    ]
    assert len(publish_adds) >= 2
    for line in publish_adds:
        assert "site/current-findings.json" in line
