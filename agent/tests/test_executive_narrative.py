"""The v5 executive decision agenda, retained to verify historical publications."""

from copy import deepcopy
from functools import partial
import json
from pathlib import Path
import runpy

import pytest

from core import report_plan as report_plan_module
from test_report_substance import V5_PLAN as FINDING_PLAN, SOURCE

# Contract version 5 is immutable history; pin these checks to it explicitly.
parse_report_plan = partial(report_plan_module.parse_report_plan, contract_version=5)
load_report_plan = partial(report_plan_module.load_report_plan, contract_version=5)
render_report_plan = report_plan_module.render_report_plan
validate_rendered_report = report_plan_module.validate_rendered_report


def narrative_plan():
    plan = deepcopy(FINDING_PLAN)
    plan["industry_impacts"] = []
    plan["executive_brief"] = {"decision_frame": "exposure", "source_ids": [1]}
    return plan


def test_source_identity_text_is_not_misclassified_as_repeated_analysis():
    plan = narrative_plan()
    sources = [SOURCE, {**SOURCE, "title": SOURCE["snippet"], "url": "https://example.com/related"}]
    body = render_report_plan(load_report_plan(plan, sources), sources)
    assert body.count("**Source evidence:**") == 1
    assert "https://example.com/related" in body
    validate_rendered_report(body, load_report_plan(plan, sources), sources)


def test_shared_regulatory_quote_keeps_literal_ampersands_without_a_false_duplicate():
    from test_report_evidence import SOURCE as primary, v5_selection_plan as selection_plan

    excerpt = "The United States final reporting rule covers risk & compliance disclosures."
    source = {
        **primary,
        "snippet": excerpt,
        "article_evidence": [
            {
                "origin": "summary",
                "raw_text": excerpt,
                "text": excerpt,
                "extraction_version": 1,
            }
        ],
    }
    plan = selection_plan()
    plan["regulatory_changes"][0]["evidence_excerpt"] = excerpt
    plan["control_implications"][0]["evidence_excerpt"] = excerpt
    body = render_report_plan(load_report_plan(plan, [source]), [source])
    assert body.count(excerpt) == 1
    validate_rendered_report(body, load_report_plan(plan, [source]), [source])


def test_historical_v4_publication_still_validates_exactly():
    fixture = Path(__file__).parent / "fixtures/report-v4-2026-10-06"
    markdown = (fixture / "report.md").read_text()
    manifest = json.loads((fixture / "evidence-manifest.json").read_text())
    body = markdown[markdown.index("## Executive Summary") :].strip()
    assert (
        render_report_plan(
            load_report_plan(manifest["report_plan"], manifest["sources"], contract_version=4),
            manifest["sources"],
            include_digest=True,
        )
        == body
    )
    checker = runpy.run_path(
        str(Path(__file__).resolve().parents[2] / "scripts/check_site_report.py")
    )
    builder = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/build_site.py"))
    checker["validate_evidence_manifest"](
        markdown, builder["report_fields"](markdown), json.dumps(manifest)
    )
    with pytest.raises(SystemExit, match="current report contract"):
        checker["validate_evidence_manifest"](
            markdown,
            builder["report_fields"](markdown),
            json.dumps(manifest),
            require_current_contract=True,
        )


def test_overlapping_source_excerpts_validate_as_independent_evidence_blocks():
    plan = narrative_plan()
    longer = SOURCE["snippet"] + " Additional source context describes the review scope."
    second = {
        **SOURCE,
        "title": "Syndicated follow-up",
        "url": "https://example.com/follow-up",
        "snippet": longer,
        "article_evidence": [
            {"origin": "summary", "raw_text": longer, "text": longer, "extraction_version": 1}
        ],
    }
    plan["control_implications"].append(
        {**plan["control_implications"][0], "source_ids": [2], "evidence_excerpt": longer}
    )
    plan["executive_brief"]["source_ids"] = [1, 2]
    body = render_report_plan(load_report_plan(plan, [SOURCE, second]), [SOURCE, second])
    assert body.count("**Source evidence:**") == 2
    assert SOURCE["url"] in body and second["url"] in body
    validate_rendered_report(body, load_report_plan(plan, [SOURCE, second]), [SOURCE, second])


def test_control_excerpt_inside_longer_regulatory_quote_is_not_duplicate_analysis():
    from test_report_evidence import SOURCE as primary, v5_selection_plan as selection_plan

    longer = primary["snippet"] + " " + SOURCE["snippet"]
    primary = {
        **primary,
        "snippet": longer,
        "article_evidence": [
            {"origin": "summary", "raw_text": longer, "text": longer, "extraction_version": 1}
        ],
    }
    plan = narrative_plan()
    regulation = selection_plan()["regulatory_changes"][0]
    plan["regulatory_changes"] = [{**regulation, "source_id": 2, "evidence_excerpt": longer}]
    body = render_report_plan(load_report_plan(plan, [SOURCE, primary]), [SOURCE, primary])
    assert body.count("**Source evidence:**") == 1
    validate_rendered_report(body, load_report_plan(plan, [SOURCE, primary]), [SOURCE, primary])


def test_duplicate_explicit_evidence_block_still_fails_editorial_quality():
    from core.report_plan import validate_editorial_quality

    plan = narrative_plan()
    body = render_report_plan(load_report_plan(plan, [SOURCE]), [SOURCE])
    block = next(line for line in body.splitlines() if line.startswith("**Source evidence:**"))
    bad = body.replace("## Source Highlights", block + "\n\n## Source Highlights")
    with pytest.raises(ValueError, match="source excerpts"):
        validate_editorial_quality(bad, load_report_plan(plan, [SOURCE]), [SOURCE])
