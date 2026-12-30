"""The reader presents a validated report as an executive briefing for control owners."""

import json
from pathlib import Path
import re
import runpy
import subprocess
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


def briefing(generated_at: str = "2026-12-23T19:00:00Z", *, contract_version: int = 7):
    plan = parse_report_plan(json.dumps(PLAN), SOURCES, contract_version=contract_version)
    body = render_report_plan(plan, SOURCES, include_digest=True)
    report_date = generated_at[:10]
    markdown = (
        f"# GRC Intelligence Report - {report_date}\n**Generated:** {generated_at}\n\n" + body
    )
    manifest = {
        "report_contract_version": contract_version,
        "report_plan": plan,
        "sources": SOURCES,
    }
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

    v6_html, _ = briefing(generated_at="2026-12-10T15:22:02Z", contract_version=6)
    v6_overview = section(v6_html, "Findings at a glance")
    assert "Findings span 4 of 9 control areas" in v6_overview
    assert '<th scope="row">Active exploitation response</th>' in v6_overview
    assert '<th scope="row">AI and agentic governance</th>' not in v6_overview
    assert v6_overview.count('class="coverage-cell is-empty"') == 9 * 3 - 4

    historical_html, _ = briefing(generated_at="2026-10-29T15:22:02Z", contract_version=6)
    historical_overview = section(historical_html, "Findings at a glance")
    assert "Findings span 4 of 8 control areas" in historical_overview
    assert '<th scope="row">Active exploitation response</th>' not in historical_overview
    assert '<th scope="row">AI and agentic governance</th>' not in historical_overview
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


def test_interactive_target_styles():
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
    citation_target = _css_block(css, ".report-citation::after")
    assert 'content: "";' in citation_target
    assert "position: absolute;" in citation_target
    assert "inset: -5px -2px;" in citation_target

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


def test_publication_history_has_navigation_links():
    html = (ROOT / "site" / "publication-history" / "index.html").read_text(
        encoding="utf-8"
    )

    assert 'href="../"' in html
    assert 'href="../archive/"' in html


def test_contract_v7_plan_with_ai_governance_passes_eligible_plan_and_renders():
    excerpt = (
        "Security researchers reported indirect prompt injection in a third-party coding-agent "
        "skill package that invoked shell tools beyond workspace permissions."
    )
    sources = [
        {
            "title": "Indirect Prompt Injection in Coding-Agent Skill Package",
            "url": "https://security.example/advisories/2026/12/23/agent-skill-injection",
            "digest_url": "https://sentrydigest.ricomanifesto.com/archive/2026-12-23/#reporting-0123456789ab",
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
                        "Indirect prompt injection in a third-party coding-agent skill package "
                        "raises tool-permission and provenance questions for AI governance owners, "
                        "who should confirm whether untrusted inputs are isolated before allowing "
                        "shell execution."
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
                "focus": "third-party coding-agent skill package",
                "evidence_origin": "summary",
                "evidence_excerpt": excerpt,
                "headline": (
                    "Third-party coding-agent skill package crosses shell permission boundaries"
                ),
                "significance": (
                    "Indirect prompt injection triggering shell tools beyond workspace bounds "
                    "tests agent tool permissions, skill provenance and pre-deployment evaluation."
                ),
            }
        ],
    }
    plan = parse_report_plan(json.dumps(plan_payload), sources, contract_version=7)
    body = render_report_plan(plan, sources, include_digest=True)
    markdown = (
        "# GRC Intelligence Report - 2026-12-23\n"
        "**Generated:** 2026-12-23T19:00:00Z\n\n"
        + body
    )
    manifest = {
        "report_contract_version": 7,
        "report_plan": plan.as_json(),
        "sources": sources,
    }

    eligible = BUILDER["eligible_plan"](markdown, manifest)
    assert eligible is not None
    assert eligible.contract_version == 7

    rows = BUILDER["review_map_rows"](markdown, manifest)
    assert len(rows) == 1
    assert rows[0]["control"] == "AI and agentic governance"
    assert rows[0]["owner"] == "AI systems and security governance owner"

    html = BUILDER["render_report"](markdown, manifest)
    assert "Findings span 1 of 10 control areas" in html
    assert '<th scope="row">AI and agentic governance</th>' in html
    assert "ISO/IEC 42001:2023" in html


def test_compact_vertical_rhythm_full_width_finding_body_and_zero_radius():
    css = (ROOT / "site" / "static" / "style.css").read_text(encoding="utf-8")

    app_header = _css_block(css, ".app-header")
    assert "padding: 22px 0 18px;" in app_header
    header_title = _css_block(css, ".app-header .title")
    assert "clamp(30px, 3.6vw, 42px)" in header_title
    assert "62px" not in header_title

    card = _css_block(css, ".card")
    assert "padding: 24px 0 28px;" in card
    sidebar = _css_block(css, ".sidebar")
    assert "padding: 24px 0;" in sidebar
    assert "gap: 26px;" in _css_block(css, ".review-map")

    finding = _css_block(css, ".finding")
    assert "margin: 20px 0 0;" in finding
    assert "padding: 18px 0 4px;" in finding

    finding_body = _css_block(css, ".finding-body")
    assert "margin: 16px 0 0;" in finding_body
    assert "82px" not in finding_body

    for selector in (
        ".glance-breakdown",
        ".glance-bar",
        ".glance-bar-segment",
        ".glance-swatch",
        ".archive-control-chip",
    ):
        assert "border-radius: 0;" in _css_block(css, selector)


def test_sentence_case_micro_headers_and_muted_monospace_model_slugs():
    css = (ROOT / "site" / "static" / "style.css").read_text(encoding="utf-8")

    uppercase_selectors: list[str] = []
    for match in re.finditer(r"([^{}@]+)\{([^{}]+)\}", css):
        selector_text = " ".join(match.group(1).split())
        body = match.group(2)
        if re.search(r"text-transform\s*:\s*uppercase\b", body):
            uppercase_selectors.extend(
                part.strip() for part in selector_text.split(",") if part.strip()
            )
    assert sorted(uppercase_selectors) == [".brand-kicker", ".exhibit-label"]

    micro_group = _css_block(
        css,
        ".small-caps-label, .key-messages-title, .glance-label, "
        ".finding-evidence figcaption, .finding-actions dt, "
        ".findings-table th, .coverage-table thead th",
    )
    assert "font: 650 13px/1.3" in micro_group
    assert "text-transform: none;" in micro_group

    for selector in (
        ".report-meta dt",
        ".control-activity-table thead th",
        ".archive-field label",
    ):
        block = _css_block(css, selector)
        assert "font-weight: 650;" in block
        assert "text-transform: none;" in block

    model_dd = _css_block(css, ".report-meta-model dd")
    assert "color: var(--muted);" in model_dd
    assert "font-size: 13px;" in model_dd
    assert "monospace" in model_dd

    sample_meta = (
        '<div class="report-meta-item"><dt>Source</dt><dd>SentryDigest</dd></div>'
        '<div class="report-meta-item"><dt>Authoring model</dt><dd>vendor/model-a</dd></div>'
        '<div class="report-meta-item"><dt>Requested route</dt><dd>openrouter/route-b</dd></div>'
    )
    marked = BUILDER["_mark_model_route_meta_html"](sample_meta)
    assert '<div class="report-meta-item"><dt>Source</dt><dd>SentryDigest</dd></div>' in marked
    assert (
        '<div class="report-meta-item report-meta-model"><dt>Authoring model</dt>'
        "<dd>vendor/model-a</dd></div>"
    ) in marked
    assert (
        '<div class="report-meta-item report-meta-model"><dt>Requested route</dt>'
        "<dd>openrouter/route-b</dd></div>"
    ) in marked

    committed_index = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    assert '<div class="report-meta-item report-meta-model"><dt>Authoring model</dt>' in committed_index
    assert '<div class="report-meta-item report-meta-model"><dt>Requested route</dt>' in committed_index


def test_glance_priority_micro_bar_and_zero_finding_safety():
    bar_fn = BUILDER["glance_priority_bar_html"]
    assert bar_fn(0, 0, 0) == ""
    assert bar_fn(-1, 2, 0) == ""

    bar = bar_fn(3, 2, 1)
    assert "NaN" not in bar
    assert 'class="glance-breakdown"' in bar
    assert 'role="img"' in bar
    assert 'style="width: 50%"' in bar
    assert 'style="width: 33.33%"' in bar
    assert 'style="width: 16.67%"' in bar
    assert "3 high" in bar and "2 medium" in bar and "1 low" in bar

    html, _rows = briefing()
    enhanced = BUILDER["_enhance_glance_html"](html)
    summary = section(enhanced, "Executive Summary")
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
    assert '<div class="glance-breakdown">' in summary
    assert 'style="width: 50%"' in summary
    assert "2 high" in summary and "2 medium" in summary

    committed_index = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    assert '<div class="glance-breakdown">' in committed_index
    assert "NaN%" not in committed_index


def test_prerendered_nested_toc_tree_and_app_js_hydration():
    css = (ROOT / "site" / "static" / "style.css").read_text(encoding="utf-8")
    toc_findings_css = _css_block(css, ".toc-findings")
    assert "border-left: 1px solid var(--rule);" in toc_findings_css

    report_html, rows = briefing()
    template = (
        '<time class="subtitle" id="generated">Loading</time>'
        '<nav id="toc"></nav>'
        "<!-- PUBLICATION_NOTICE_START --><!-- PUBLICATION_NOTICE_END -->"
        "<!-- REPORT_CONTENT_START --><!-- REPORT_CONTENT_END -->"
    )
    markdown = (
        "# GRC Intelligence Report - 2026-12-23\n"
        "**Generated:** 2026-12-23T19:00:00Z\n\n"
        "## Executive Summary\nText."
    )
    built = BUILDER["current_index_html"](template, markdown, report_html=report_html)
    toc_match = re.search(r'<nav id="toc"[^>]*>([\s\S]*?)</nav>', built)
    assert toc_match is not None
    toc_html = toc_match.group(0)
    assert 'data-prerendered="true"' in toc_html
    assert '<span class="toc-num">01</span><span class="toc-label">Executive Summary</span>' in toc_html
    assert '<span class="toc-num">02</span><span class="toc-label">Findings at a glance</span>' in toc_html
    assert '<span class="toc-num">03</span><span class="toc-label">Evidence and Decisions</span>' in toc_html
    assert '<ol class="toc-findings">' in toc_html
    for idx in range(1, len(rows) + 1):
        assert f'class="toc-finding-link" href="#finding-{idx}"' in toc_html
        assert f'<span class="toc-finding-num">{idx:02d}</span>' in toc_html

    # Every pre-rendered #toc href resolves to a unique id in the built document.
    all_ids = re.findall(r'\bid="([^"]+)"', built)
    assert len(all_ids) == len(set(all_ids)), "duplicate element ids found in built index.html"
    for href in re.findall(r'href="#([^"]+)"', toc_html):
        assert href in all_ids

    # Committed site/index.html ships the pre-rendered nested #toc tree.
    committed_index = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    assert '<nav id="toc" data-prerendered="true"' in committed_index
    assert '<ol class="toc-findings">' in committed_index

    # Verify app.js preserves the pre-rendered #toc tree and tracks active sections + findings.
    script = r"""
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[1], 'utf8');

function makeNode(tag, opts = {}) {
  const attrs = { ...(opts.attrs || {}) };
  const classes = new Set((opts.className || '').split(/\s+/).filter(Boolean));
  const children = [];
  const node = {
    tagName: tag.toUpperCase(),
    id: opts.id || attrs.id || '',
    textContent: opts.textContent || '',
    dataset: { ...(opts.dataset || {}) },
    parentElement: null,
    children,
    classList: {
      add(name) { classes.add(name); },
      remove(name) { classes.delete(name); },
      contains(name) { return classes.has(name); },
      toggle(name, force) {
        const active = force === undefined ? !classes.has(name) : Boolean(force);
        if (active) classes.add(name); else classes.delete(name);
        return active;
      },
    },
    appendChild(child) {
      child.parentElement = node;
      children.push(child);
      return child;
    },
    setAttribute(name, val) {
      attrs[name] = String(val);
      if (name === 'id') node.id = String(val);
    },
    getAttribute(name) {
      if (name === 'id' && node.id) return node.id;
      return name in attrs ? attrs[name] : null;
    },
    addEventListener() {},
    querySelector(sel) { return node.querySelectorAll(sel)[0] || null; },
    querySelectorAll(sel) {
      const out = [];
      function matches(el) {
        if (sel === '.card') return el.classList.contains('card');
        if (sel === '.card h2') return el.tagName === 'H2';
        if (sel === 'h3[id^="finding-"]') return el.tagName === 'H3' && el.id.startsWith('finding-');
        if (sel === 'a') return el.tagName === 'A';
        return false;
      }
      function walk(el) {
        for (const child of el.children) {
          if (matches(child)) out.push(child);
          walk(child);
        }
      }
      walk(node);
      return out;
    },
  };
  return node;
}

const report = makeNode('div', { id: 'report', dataset: { prerendered: 'true' } });
const summarySection = makeNode('section', { id: 'executive-summary', className: 'card' });
const summaryH2 = makeNode('h2', { textContent: 'Executive Summary' });
summarySection.appendChild(summaryH2);
const evidenceSection = makeNode('section', { id: 'evidence-and-decisions', className: 'card evidence-section' });
const evidenceH2 = makeNode('h2', { textContent: 'Evidence and Decisions' });
const finding1 = makeNode('h3', { id: 'finding-1', textContent: 'First finding' });
evidenceSection.appendChild(evidenceH2);
evidenceSection.appendChild(finding1);
report.appendChild(summarySection);
report.appendChild(evidenceSection);

const toc = makeNode('nav', { id: 'toc', attrs: { 'data-prerendered': 'true' } });
let innerHtmlWrites = 0;
Object.defineProperty(toc, 'innerHTML', {
  get() { return '<ol class="toc-list">...</ol>'; },
  set() { innerHtmlWrites += 1; },
});
const linkSummary = makeNode('a', { className: 'toc-section-link', attrs: { href: '#executive-summary' } });
const linkEvidence = makeNode('a', { className: 'toc-section-link', attrs: { href: '#evidence-and-decisions' } });
const linkFinding1 = makeNode('a', { className: 'toc-finding-link', attrs: { href: '#finding-1' } });
toc.appendChild(linkSummary);
toc.appendChild(linkEvidence);
toc.appendChild(linkFinding1);

let observerCallback = null;
const observed = [];
const ctx = {
  URLSearchParams,
  IntersectionObserver: function (cb) {
    observerCallback = cb;
    return {
      observe(el) { observed.push(el); },
      disconnect() {},
    };
  },
  window: { addEventListener() {} },
  document: {
    body: makeNode('body'),
    getElementById: id => ({ report, toc }[id] || null),
    querySelector: () => null,
  },
  localStorage: { getItem: () => null, setItem: () => {} },
  fetch: () => { throw new Error('unexpected fetch'); },
};

vm.runInNewContext(source, ctx);

if (innerHtmlWrites !== 0) throw new Error('app.js wiped pre-rendered #toc');
if (summaryH2.id !== '') throw new Error('app.js created duplicate id on h2');
if (observed.length !== 3) throw new Error(`expected 3 observed headings, got ${observed.length}`);

observerCallback([{ target: summaryH2, isIntersecting: true }]);
if (!linkSummary.classList.contains('active')) throw new Error('expected summary link active');

observerCallback([{ target: finding1, isIntersecting: true }]);
if (!linkFinding1.classList.contains('active') || linkSummary.classList.contains('active')) {
  throw new Error('expected finding-1 link active and summary cleared');
}
"""
    result = subprocess.run(
        ["node", "-e", script, str(ROOT / "site" / "static" / "app.js")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_de_echoed_archive_rows_lead_with_timestamp_summary_and_quiet_controls():
    css = (ROOT / "site" / "static" / "style.css").read_text(encoding="utf-8")
    chip_css = _css_block(css, ".archive-control-chip")
    assert "border: 0;" in chip_css
    assert "background: transparent;" in chip_css
    assert "padding: 0;" in chip_css
    row_link_target = _css_block(css, ".archive-list a::after")
    assert 'content: "";' in row_link_target
    assert "position: absolute;" in row_link_target

    manifest = {
        "schema_version": 3,
        "report_contract_version": 7,
        "sources": [{"title": "Advisory A", "url": "https://example.test/a"}],
        "report_plan": {
            "control_implications": [
                {
                    "control_id": "data_protection",
                    "priority": "high",
                    "source_ids": [1],
                    "focus": "Hosted service credentials",
                    "headline": "Hosted service exposes customer credentials",
                },
                {
                    "control_id": "incident_response",
                    "priority": "medium",
                    "source_ids": [1],
                    "focus": "Response readiness",
                    "headline": "Incident response escalation update",
                },
            ]
        },
    }
    modern_entry = BUILDER["archive_report_entry"](
        "2026-12-30T00-28-33Z",
        "GRC Intelligence Report - 2026-12-30",
        "2026-12-30T00:28:33Z",
        "December 30, 2026 at 12:28:33 AM UTC",
        "# GRC Intelligence Report - 2026-12-30\n",
        manifest,
    )
    legacy_entry = BUILDER["archive_report_entry"](
        "2026-08-14T03-10-14Z",
        "GRC Intelligence Report - 2026-08-14",
        "2026-08-14T03:10:14Z",
        "August 14, 2026 at 3:10:14 AM UTC",
    )
    archive_html = BUILDER["archive_index_html"]([modern_entry, legacy_entry])

    assert '<span class="archive-date-day">2026-12-30</span>' in archive_html
    assert '<span class="archive-date-time">00:28 UTC</span>' in archive_html
    assert (
        '<span class="archive-row-summary">Hosted service exposes customer credentials</span>'
        in archive_html
    )
    assert "2 findings" in archive_html and "1 high" in archive_html
    assert '<span class="archive-meta-sep" aria-hidden="true">&middot;</span>' in archive_html
    assert '<span class="archive-row-summary">Archived compliance briefing</span>' in archive_html
    assert "<span>GRC Intelligence Report -" not in archive_html
    assert '<span class="archive-row-summary">GRC Intelligence Report' not in archive_html

    committed_archive = (ROOT / "site" / "archive" / "index.html").read_text(encoding="utf-8")
    assert "<span>GRC Intelligence Report -" not in committed_archive
    assert '<span class="archive-row-summary">GRC Intelligence Report' not in committed_archive
    assert 'class="archive-row-date"' in committed_archive
    assert 'class="archive-meta-sep"' in committed_archive


def test_mobile_sticky_topbar_scroll_margin_clears_all_anchor_targets():
    css = (ROOT / "site" / "static" / "style.css").read_text(encoding="utf-8")

    # Compute the minimum sticky .topbar height from CSS (padding-top + padding-bottom + select min-height + border).
    topbar_css = _css_block(css, ".topbar")
    assert "position: sticky;" in topbar_css
    mobile_toc_css = _css_block(css, ".mobile-toc")
    select_height = int(re.search(r"min-height:\s*(\d+)px;", mobile_toc_css).group(1))
    topbar_pad = int(re.search(r"padding:\s*(\d+)px\s+0;", topbar_css).group(1))
    min_topbar_height = select_height + (2 * topbar_pad) + 1
    assert min_topbar_height >= 65

    # Desktop baseline gives all report anchors breathing room.
    desktop_anchor_margin = int(
        re.search(
            r"scroll-margin-top:\s*(\d+)px;",
            _css_block(css, ".report [id], .archive-report [id]"),
        ).group(1)
    )
    assert desktop_anchor_margin >= 24

    # Mobile/tablet (<=900px) shows sticky .topbar and must clear it for cards, headings, findings, and inline anchors.
    mobile_media = re.search(
        r"@media\s*\(max-width:\s*900px\)\s*\{([\s\S]*?)\n\}",
        css,
    )
    assert mobile_media is not None, "missing @media (max-width: 900px) block"
    mobile_block = mobile_media.group(1)
    assert ".topbar { display: block; }" in mobile_block

    card_and_anchor_match = re.search(
        r"\.report \[id\],\s*\.archive-report \[id\],\s*\.card\[id\],\s*\.card h2\s*\{[^}]*scroll-margin-top:\s*(\d+)px;",
        mobile_block,
    )
    assert card_and_anchor_match is not None, "missing mobile scroll-margin-top override for cards and anchors"
    mobile_card_margin = int(card_and_anchor_match.group(1))
    assert mobile_card_margin >= min_topbar_height + 13

    finding_match = re.search(
        r'\.report h3\[id\^="finding-"\],\s*\.archive-report h3\[id\^="finding-"\]\s*\{[^}]*scroll-margin-top:\s*(\d+)px;',
        mobile_block,
    )
    assert finding_match is not None, "missing mobile scroll-margin-top override for finding headings"
    mobile_finding_margin = int(finding_match.group(1))
    assert mobile_finding_margin >= min_topbar_height + 55

    # Every pre-rendered #toc target in site/index.html is inside #report so it inherits the mobile clearance.
    committed_index = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    toc_match = re.search(r'<nav id="toc"[^>]*>([\s\S]*?)</nav>', committed_index)
    assert toc_match is not None
    report_html = committed_index.split('<div id="report"', 1)[1].split("<!-- REPORT_CONTENT_END -->", 1)[0]
    toc_hrefs = re.findall(r'href="#([^"]+)"', toc_match.group(1))
    assert toc_hrefs, "expected pre-rendered #toc anchor hrefs"
    for target_id in toc_hrefs:
        assert f'id="{target_id}"' in report_html, f"#{target_id} is outside #report"


def test_brand_note_upright_sans_and_color_scheme_tokens():
    css = (ROOT / "site" / "static" / "style.css").read_text(encoding="utf-8")

    root_block = _css_block(css, ":root")
    assert "color-scheme: light;" in root_block
    dark_block = _css_block(css, "body.dark")
    assert "color-scheme: dark;" in dark_block

    brand_note = _css_block(css, ".brand-note")
    assert "color: var(--muted);" in brand_note
    assert "font-size: 14px;" in brand_note
    assert "font-style: normal;" in brand_note
    assert "Georgia" not in brand_note
    assert "serif" not in brand_note
    assert "italic" not in brand_note

    evidence_quote = _css_block(css, ".finding-evidence blockquote")
    assert 'font-family: Georgia, "Times New Roman", serif;' in evidence_quote
    assert "font-style: italic;" in evidence_quote

    italic_selectors: list[str] = []
    for match in re.finditer(r"([^{}@]+)\{([^{}]+)\}", css):
        selector_text = " ".join(match.group(1).split())
        if re.search(r"font-style\s*:\s*italic\b", match.group(2)):
            italic_selectors.extend(
                part.strip() for part in selector_text.split(",") if part.strip()
            )
    assert italic_selectors == [".finding-evidence blockquote"]

    for page in ("index.html", "archive/index.html", "publication-history/index.html"):
        html = (ROOT / "site" / page).read_text(encoding="utf-8")
        assert ".brand-note { color: var(--muted); font-size: 14px; font-style: normal; }" in html
        assert "color-scheme: light;" in html
        assert '<meta name="color-scheme" content="light dark">' in html
        assert '<meta name="theme-color" content="#f7f3ea">' in html
