"""The reader presents a validated report as an executive briefing for control owners."""

import json
from pathlib import Path
import re
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
# The builder puts the agent package on the import path for the report contract.
BUILDER = runpy.run_path(str(ROOT / "scripts/build_site.py"))
sys.path.insert(0, str(ROOT / "agent" / "tests"))
NARRATIVE = runpy.run_path(str(ROOT / "agent/tests/test_grc_narrative.py"))
PLAN, SOURCES = NARRATIVE["PLAN"], NARRATIVE["SOURCES"]

from core.report_plan import (  # noqa: E402
    CONTROL_REVIEWS,
    CONTROLS,
    parse_report_plan,
    render_report_plan,
)
from core.report_plan import load_report_plan  # noqa: E402


def briefing(generated_at: str = "2026-12-10T15:22:02Z"):
    plan = parse_report_plan(json.dumps(PLAN), SOURCES)
    body = render_report_plan(plan, SOURCES, include_digest=True)
    report_date = generated_at[:10]
    markdown = (
        f"# GRC Intelligence Report - {report_date}\n**Generated:** {generated_at}\n\n" + body
    )
    manifest = {"report_contract_version": 6, "report_plan": plan, "sources": SOURCES}
    return BUILDER["render_report"](markdown, manifest), BUILDER["review_map_rows"](
        markdown, manifest
    )


def section(html, heading):
    match = re.search(
        rf"<h2[^>]*>{re.escape(heading)}</h2>([\s\S]*?)(?=<section class=\"card|$)", html
    )
    assert match, heading
    return match.group(1)


def test_rows_carry_headline_and_accountable_owner():
    _html, rows = briefing()
    assert [row["headline"] for row in rows] == [
        row["headline"] for row in PLAN["control_implications"]
    ]
    assert rows[0]["owner"] == CONTROL_REVIEWS["monitoring"][0]
    assert rows[0]["control"] == CONTROLS["monitoring"][0]


def test_summary_leads_with_figures_then_numbered_key_messages():
    html, _rows = briefing()
    summary = section(html, "Executive Summary")
    figures = re.findall(
        r'<div class="glance-item"><dt class="glance-label">([^<]+)</dt><dd class="glance-value">(\d+)</dd></div>',
        summary,
    )
    assert figures == [
        ("Findings", "4"),
        ("High priority", "2"),
        ("Control areas", "4"),
        ("Sources reviewed", "12"),
    ]
    messages = re.findall(
        r'<li class="key-message"><p><strong class="key-lead">(.*?)</strong>', summary
    )
    assert messages == [
        "Two intrusions this period aimed at the records and keys that assurance depends on.",
        "Exposed administrative surfaces are the second theme.",
    ]
    assert summary.index('class="glance"') < summary.index('class="key-messages"')
    assert '<p class="summary-scope">Scope: 4 findings' in summary


def test_overview_exhibits_rank_findings_and_show_control_coverage():
    html, rows = briefing()
    overview = section(html, "Findings at a glance")
    assert 'aria-label="Review map"' in overview and 'class="review-map"' in overview
    assert '<p class="exhibit-label">Exhibit 1</p>' in overview
    assert "2 of 4 findings carry high review priority" in overview
    assert "not measured risk" in overview
    for index, row in enumerate(rows, 1):
        assert f'href="#finding-{index}"' in overview
        assert f'<span class="finding-index">{index:02d}</span>' in overview
    assert '<p class="exhibit-label">Exhibit 2</p>' in overview
    assert f"Findings span 4 of {len(CONTROLS)} control areas" in overview
    for label, *_rest in CONTROLS.values():
        assert f'<th scope="row">{label}</th>' in overview
    assert overview.count('class="coverage-cell is-empty"') == len(CONTROLS) * 3 - 4

    historical_html, _ = briefing(generated_at="2026-10-29T15:22:02Z")
    historical_overview = section(historical_html, "Findings at a glance")
    assert "Findings span 4 of 8 control areas" in historical_overview
    assert '<th scope="row">Active exploitation response</th>' not in historical_overview
    assert historical_overview.count('class="coverage-cell is-empty"') == 8 * 3 - 4


def test_each_finding_becomes_a_numbered_briefing_block():
    html, rows = briefing()
    evidence = section(html, "Evidence and Decisions")
    articles = re.findall(r'<article class="finding priority-(high|medium|low)">', evidence)
    assert articles == ["high", "high", "medium", "medium"]
    for index, row in enumerate(rows, 1):
        assert f'<span class="finding-number">{index:02d}</span>' in evidence
        assert f'id="finding-{index}" tabindex="-1"' in evidence
    first = evidence.split('<article class="finding')[1]
    assert '<span class="priority-pill">High priority</span>' in first
    assert '<p class="finding-lead">' in first and '<figure class="finding-evidence">' in first
    for label in (
        "Accountable owner",
        "Evidence to request",
        "Decision trigger",
        "Reference controls",
    ):
        assert f"<dt>{label}</dt>" in first
    assert "Detection and monitoring owner" in first
    assert "Review priority:" not in evidence


def _css_block(css: str, selector: str) -> str:
    match = re.search(rf"(?m)^\s*{re.escape(selector)}\s*\{{([^}}]*)\}}", css)
    assert match, f"missing CSS rule for {selector}"
    return match.group(1)


def test_interactive_targets_and_citation_feedback_styles():
    css = (ROOT / "site" / "static" / "style.css").read_text(encoding="utf-8")

    header_link = _css_block(css, ".header-links a")
    assert "position: relative;" in header_link
    header_link_target = _css_block(css, ".header-links a::after")
    assert 'content: "";' in header_link_target
    assert "position: absolute;" in header_link_target
    assert "inset: -8px -6px;" in header_link_target

    theme_toggle = _css_block(css, ".theme-toggle")
    assert "position: absolute;" in theme_toggle
    theme_toggle_target = _css_block(css, ".theme-toggle::after")
    assert 'content: "";' in theme_toggle_target
    assert "position: absolute;" in theme_toggle_target
    assert "inset: -8px;" in theme_toggle_target

    citation = _css_block(css, ".report-citation")
    assert "position: relative;" in citation
    assert "border-radius: 2px;" in citation
    assert "transition: background-color 120ms ease;" in citation
    citation_target = _css_block(css, ".report-citation::after")
    assert 'content: "";' in citation_target
    assert "position: absolute;" in citation_target
    assert "inset: -5px -2px;" in citation_target
    citation_feedback = _css_block(css, ".report-citation:hover, .report-citation:focus-visible")
    assert "background: var(--accent-soft);" in citation_feedback

    reduced_motion = re.search(
        r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{([\s\S]*?)\n\}",
        css,
    )
    assert reduced_motion, "missing prefers-reduced-motion media query"
    assert re.search(
        r"\.report-citation\s*\{[^}]*transition:\s*none;",
        reduced_motion.group(1),
    )

    assert "padding: 4px 0;" in _css_block(css, ".publication-notice summary")
    assert "padding: 4px 0;" in _css_block(css, ".history-control summary")


def test_reduced_motion_parity_in_css_and_app_js():
    css = (ROOT / "site" / "static" / "style.css").read_text(encoding="utf-8")
    app_js = (ROOT / "site" / "static" / "app.js").read_text(encoding="utf-8")

    reduced_motion = re.search(
        r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{([\s\S]*?)\n\}",
        css,
    )
    assert reduced_motion, "missing prefers-reduced-motion media query"
    reduced_block = reduced_motion.group(1)
    assert re.search(r"html\s*\{[^}]*scroll-behavior:\s*auto;", reduced_block)
    for declaration in (
        "animation-duration: 0.01ms !important;",
        "animation-iteration-count: 1 !important;",
        "transition-duration: 0.01ms !important;",
        "scroll-behavior: auto !important;",
    ):
        assert declaration in reduced_block

    assert "matchMedia('(prefers-reduced-motion: reduce)')" in app_js
    assert "behavior: prefersReduced ? 'auto' : 'smooth'" in app_js


def test_publication_history_has_masthead_kicker_and_theme_toggle():
    html = (ROOT / "site" / "publication-history" / "index.html").read_text(
        encoding="utf-8"
    )

    assert '<div class="brand-line">' in html
    assert '<span class="brand-kicker">GRCInsight</span>' in html
    assert '<span class="brand-note">Briefing for compliance, risk and audit leaders</span>' in html
    assert '<h1 class="title">Publication History</h1>' in html
    assert 'id="themeToggle"' in html
    assert 'class="theme-toggle"' in html
    assert 'src="../static/app.js"' in html
    assert 'href="../"' in html
    assert 'href="../archive/"' in html
    assert 'href="../publication-history.json"' in html
    assert 'href="https://ricomanifesto.com/">Rico Manifesto</a>' in html
    assert 'href="https://sentrydigest.ricomanifesto.com/">SentryDigest</a>' in html
    assert 'href="https://sentryinsight.ricomanifesto.com/">SentryInsight</a>' in html
    assert 'href="https://newsletter.ricomanifesto.com/"' in html
    assert "Security &amp; GRC Notes</a>" in html
