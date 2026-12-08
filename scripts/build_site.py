#!/usr/bin/env python3
"""Build deterministic, pre-rendered current and archived report pages."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import NamedTuple

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "agent"))

from core.content_policy import contains_virtual_event  # noqa: E402
from core.report_plan import (  # noqa: E402
    CONTROL_REVIEWS,
    CONTROLS,
    PRIORITIES,
    _quoted_text,
    load_report_plan,
    report_finding_groups,
    validate_rendered_report,
)
from core.reporting_identity import (  # noqa: E402
    ReportingIdentityError,
    normalize_reporting_url,
    reporting_fragment,
)

from public_site import emitted_origin, presentation_origins  # noqa: E402
import source_history  # noqa: E402
from publication_state import (  # noqa: E402
    PublicationStateError,
    category_label,
    validate_publication_history,
    validate_publication_state,
)

SITE_DIR = REPO_ROOT / "site"
INDEX_MD = SITE_DIR / "index.md"
INDEX_HTML = SITE_DIR / "index.html"
LLMS_TXT = SITE_DIR / "llms.txt"
_DEFAULT_SITE_DIR = SITE_DIR
_DEFAULT_LLMS_TXT = LLMS_TXT
LLMS_ARCHIVE_LIMIT = 10
EVIDENCE_MANIFEST = SITE_DIR / "evidence-manifest.json"
CURRENT_FINDINGS = SITE_DIR / "current-findings.json"
PUBLICATION_STATE = SITE_DIR / "publication-state.json"
PUBLICATION_HISTORY = SITE_DIR / "publication-history.json"
PUBLICATION_HISTORY_INDEX = SITE_DIR / "publication-history" / "index.html"
ARCHIVE_DIR = SITE_DIR / "archive"
RENDERER_JS = SITE_DIR / "static" / "renderer.js"
BUILD_SITE_PY = Path(__file__).resolve()
REPORT_PLAN_PY = REPO_ROOT / "agent" / "core" / "report_plan.py"
REPORTING_CONNECTIONS_PY = REPO_ROOT / "agent" / "core" / "reporting_connections.py"
SOURCE_HISTORY_PY = REPO_ROOT / "scripts" / "source_history.py"
SITE_BUILD_CACHE_PATH = REPO_ROOT / ".cache" / "site-build-v1.json"
SITE_BUILD_CACHE_ENV = "GRCINSIGHT_SITE_CACHE_PATH"
SITE_BUILD_CACHE_VERSION = "site-build-cache/v2"
_CACHE_DISABLED_VALUES = frozenset({"", "0", "false", "no", "none", "off"})
_USE_DEFAULT_CACHE = object()
REPORT_START = "<!-- REPORT_CONTENT_START -->"
REPORT_END = "<!-- REPORT_CONTENT_END -->"
PUBLICATION_NOTICE_START = "<!-- PUBLICATION_NOTICE_START -->"
PUBLICATION_NOTICE_END = "<!-- PUBLICATION_NOTICE_END -->"
PROVENANCE_BOUNDARY = '<section class="card report-provenance"><h2>About this report</h2>'
ARCHIVE_CONTEXT_START = "<!-- ARCHIVE_CONTEXT_START -->"
ARCHIVE_CONTEXT_END = "<!-- ARCHIVE_CONTEXT_END -->"
PUBLIC_SITE_URL = emitted_origin("GRCInsight")
NEWSLETTER_URL = "https://newsletter.ricomanifesto.com/"
DATED_DIGEST_HANDOFF_BOUNDARY = datetime(
    2026, 8, 14, 4, 49, 12, 35_399, tzinfo=timezone.utc
)


def fail(message: str) -> None:
    raise SystemExit(f"site build failed: {message}")


def read_text(path: Path) -> str:
    if not path.exists():
        fail(f"missing {path.relative_to(REPO_ROOT)}")
    return path.read_text(encoding="utf-8")


def report_fields(markdown: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in markdown.splitlines():
        if line.startswith("## "):
            break
        if line.startswith("# ") and "title" not in fields:
            fields["title"] = line[2:].strip()
            continue
        match = re.match(r"^\*\*([^*]+?):\*\*\s*(.+?)\s*$", line)
        if match is None:
            match = re.match(r"^\*\*([^*]+?):\s*(.+?)\*\*\s*$", line)
        if match:
            fields[match.group(1).strip().lower()] = match.group(2).strip()
    return fields


def parse_generated(value: str) -> datetime:
    if not value:
        fail("report is missing Generated metadata")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        fail(f"invalid Generated timestamp: {error}")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def display_date(value: datetime) -> str:
    return f"{value.strftime('%B')} {value.day}, {value.year}"


def display_timestamp(value: datetime) -> str:
    hour = value.strftime("%I").lstrip("0") or "0"
    return f"{display_date(value)} at {hour}{value.strftime(':%M:%S %p')} UTC"


def schedule_clause(history: dict[str, object]) -> str:
    schedule = history["schedule"]
    assert isinstance(schedule, dict)
    return (
        f"The next regular attempt runs {schedule['cadence']} at "
        f"{schedule['time_utc']} UTC."
    )


def publication_notice_html(
    state: dict[str, object] | None,
    history: dict[str, object] | None = None,
) -> str:
    if state is None or state["outcome"] != "retained":
        return ""
    if history is None:
        fail("retained publication notice requires publication history")
    attempted = parse_generated(str(state["attempted_at"]))
    generated_raw = str(state["report_generated_at"])
    generated = parse_generated(generated_raw)
    label = category_label(state["refusal_category"])
    reason = (
        "an unclassified provider failure"
        if label == "unclassified provider failure"
        else f"a {label} refusal"
    )
    attempted_raw = str(state["attempted_at"])
    return f"""          <aside class="publication-notice" aria-labelledby="publication-notice-title">
            <h2 id="publication-notice-title">Publication update</h2>
            <p>Showing the report generated on <time datetime="{escape(generated_raw, quote=True)}">{escape(display_date(generated))} at {generated.strftime('%H:%M:%S')} UTC</time>. The <time datetime="{escape(attempted_raw, quote=True)}">{escape(display_date(attempted))} at {attempted.strftime('%H:%M:%S')} UTC</time> refresh failed.</p>
            <details><summary>Refresh details and publication history</summary>
              <p>The previous report remains available because of {escape(reason)}. {escape(schedule_clause(history))} <a href="publication-history/">Recent publication history</a> · <a href="publication-state.json">Machine-readable status</a>.</p>
            </details>
          </aside>
"""


def load_publication_artifacts(
    manifest_bytes: bytes,
) -> tuple[dict[str, object], dict[str, object]]:
    try:
        state = json.loads(PUBLICATION_STATE.read_text(encoding="utf-8"))
        history = json.loads(PUBLICATION_HISTORY.read_text(encoding="utf-8"))
        validated_state = validate_publication_state(state, manifest_bytes)
        validated_history = validate_publication_history(
            history, validated_state, manifest_bytes
        )
        return validated_state, validated_history
    except FileNotFoundError as error:
        fail(f"missing {Path(error.filename).relative_to(REPO_ROOT)}")
    except (json.JSONDecodeError, PublicationStateError) as error:
        fail(f"invalid publication artifacts: {error}")


def archive_slug(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H-%M-%SZ")


def eligible_plan(markdown: str, manifest: object):
    """The review-map gate: a v5 or v6 plan that exactly reproduces this report's body."""
    if not isinstance(manifest, dict) or manifest.get("report_contract_version") not in {5, 6}:
        return None
    body_start = re.search(r"^## ", markdown, re.MULTILINE)
    if body_start is None:
        return None
    try:
        plan = load_report_plan(
            manifest["report_plan"],
            manifest["sources"],
            contract_version=manifest["report_contract_version"],
        )
        validate_rendered_report(
            markdown[body_start.start() :], plan, manifest["sources"], include_digest=True
        )
        return plan
    except (ValueError, KeyError, TypeError, IndexError):
        # This optional projection never repairs or substitutes report evidence.
        return None


def plan_review_rows(plan) -> list[dict[str, str]]:
    if plan is None:
        return []
    return [
        {
            "focus": group[0].focus,
            "headline": group[0].headline or group[0].focus,
            "control": CONTROLS[group[0].control_id][0],
            "owner": CONTROL_REVIEWS[group[0].control_id][0],
            "priority": PRIORITIES[group[0].priority],
            # The finding's own passage, quoted exactly as the generator quotes it, so
            # the page can show it where the template pointed at the regulatory table.
            "evidence": _quoted_text(group[0].evidence_excerpt),
        }
        for group in report_finding_groups(plan)
    ]


def review_map_rows(markdown: str, manifest: object) -> list[dict[str, str]]:
    """Project only a v5 or v6 plan that exactly reproduces this report's body."""
    return plan_review_rows(eligible_plan(markdown, manifest))


def read_manifest(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


RENDER_BATCH_SCRIPT = r"""
const fs = require('fs');
const vm = require('vm');
const rendererPath = process.argv[1];
const renderer = new vm.Script(fs.readFileSync(rendererPath, 'utf8'), { filename: 'renderer.js' });
const {origins, reports} = JSON.parse(fs.readFileSync(0, 'utf8'));
const rendered = reports.map(({markdown, reviewMap}, index) => {
  // A fresh context per report keeps each rendering isolated, exactly as if
  // it ran in its own process; only the compiled script is shared.
  const context = { window: {} };
  vm.createContext(context);
  try {
    renderer.runInContext(context);
    return context.window.GRCInsightRenderer.renderReportDocument(markdown, reviewMap, origins);
  } catch (error) {
    error.message = `report ${index}: ${error.message}`;
    throw error;
  }
});
process.stdout.write(JSON.stringify(rendered));
"""


def render_reports(
    reports: list[tuple[str, object]],
    review_maps: list[list[dict[str, str]]] | None = None,
) -> list[str]:
    """Render (markdown, manifest) pairs with one Node process for the batch.

    ``review_maps`` lets a caller that already gated each plan pass the rows
    instead of loading and validating every plan a second time.
    """
    if not reports:
        return []
    if review_maps is None:
        review_maps = [review_map_rows(markdown, manifest) for markdown, manifest in reports]
    result = subprocess.run(
        ["node", "-e", RENDER_BATCH_SCRIPT, str(RENDERER_JS)],
        input=json.dumps({
            "origins": presentation_origins(),
            "reports": [
                {"markdown": markdown, "reviewMap": review_map}
                for (markdown, _manifest), review_map in zip(reports, review_maps)
            ],
        }),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        fail((result.stderr or result.stdout).strip() or "renderer failed")
    rendered = json.loads(result.stdout)
    if not isinstance(rendered, list) or len(rendered) != len(reports):
        fail("renderer returned an unexpected number of reports")
    return rendered


def render_report(markdown: str, manifest: object = None) -> str:
    return render_reports([(markdown, manifest)])[0]


def current_index_html(
    template: str,
    markdown: str,
    publication_state: dict[str, object] | None = None,
    publication_history: dict[str, object] | None = None,
    manifest: object = None,
    report_html: str | None = None,
    history_html: str = "",
) -> str:
    fields = report_fields(markdown)
    generated_raw = fields.get("generated", "")
    generated = parse_generated(generated_raw)
    if report_html is None:
        report_html = render_report(markdown, manifest)
    report_html, after_report = with_earlier_coverage(report_html, history_html)
    report_node = (
        f"{REPORT_START}\n"
        f'          <div id="report" class="report" data-prerendered="true" '
        f'data-public-origins="{escape(json.dumps(presentation_origins()), quote=True)}" '
        f'data-generated-at="{escape(generated_raw, quote=True)}">{report_html}</div>\n'
        f"{after_report}"
        f"          {REPORT_END}"
    )
    region = re.compile(rf"{re.escape(REPORT_START)}.*?{re.escape(REPORT_END)}", re.DOTALL)
    if len(region.findall(template)) != 1:
        fail("index.html must contain one report content marker pair")
    # A generated report may legitimately contain backslashes (for example,
    # Windows paths). A callable replacement keeps re.sub from interpreting
    # them as replacement-string escapes or group references.
    built = region.sub(lambda _match: report_node, template)
    generated_node = (
        f'<time class="subtitle" id="generated" '
        f'datetime="{escape(generated_raw, quote=True)}">'
        f"Generated {display_date(generated)}</time>"
    )
    built, count = re.subn(
        r'<time class="subtitle" id="generated"(?: datetime="[^"]*")?>.*?</time>',
        generated_node,
        built,
        count=1,
    )
    if count != 1:
        fail("index.html is missing the generated time element")
    notice_region = re.compile(
        rf"{re.escape(PUBLICATION_NOTICE_START)}.*?" rf"{re.escape(PUBLICATION_NOTICE_END)}",
        re.DOTALL,
    )
    if len(notice_region.findall(built)) != 1:
        fail("index.html must contain one publication notice marker pair")
    notice_node = (
        f"{PUBLICATION_NOTICE_START}\n"
        f"{publication_notice_html(publication_state, publication_history)}"
        f"          {PUBLICATION_NOTICE_END}"
    )
    built = notice_region.sub(lambda _match: notice_node, built)
    return with_root_footer_links(with_root_alternate_links(built))


def with_root_alternate_links(html: str) -> str:
    """Ensure root index.html exposes Markdown and llms.txt alternate links."""
    if html.count("</head>") != 1:
        return html
    for href in ("/index.md", "/llms.txt"):
        if f'href="{href}"' not in html:
            continue
        html = re.sub(
            rf'[ \t]*<link\b[^>]*\brel="alternate"[^>]*\bhref="{re.escape(href)}"[^>]*>[ \t]*\n?',
            "",
            html,
        )
    alternate_links = (
        '    <link rel="alternate" type="text/markdown" href="/index.md" title="Markdown Twin">\n'
        '    <link rel="alternate" type="text/plain" href="/llms.txt" title="LLM Context Index">\n'
    )
    canonical_pattern = re.compile(r'([ \t]*<link\b[^>]*\brel="canonical"[^>]*>[ \t]*\n?)')
    if canonical_pattern.search(html):
        return canonical_pattern.sub(lambda m: f"{m.group(1)}{alternate_links}", html, count=1)
    return re.sub(r"[ \t]*</head>", f"{alternate_links}  </head>", html, count=1)


def _portfolio_link_tags() -> str:
    digest_origin = emitted_origin("SentryDigest")
    insight_origin = emitted_origin("SentryInsight")
    return (
        f'<a href="{escape(digest_origin, quote=True)}">SentryDigest</a>'
        f'<a href="{escape(insight_origin, quote=True)}">SentryInsight</a>'
        f'<a href="{escape(NEWSLETTER_URL, quote=True)}" '
        'title="Email briefings combining active exploitation, governance shifts, '
        'and security radar">Security &amp; GRC Notes</a>'
    )


def root_footer_links_html() -> str:
    return (
        '<nav class="footer-links" aria-label="Report and portfolio links">'
        '<a href="archive/">Report archive</a>'
        '<a href="publication-history/">Publication history</a>'
        '<a href="index.md">Markdown</a>'
        f"{_portfolio_link_tags()}"
        "</nav>"
    )


def portfolio_footer_links_html() -> str:
    return (
        '<nav class="footer-links" aria-label="Portfolio links">'
        '<a href="https://ricomanifesto.com/">Rico Manifesto</a>'
        f"{_portfolio_link_tags()}"
        "</nav>"
    )


def with_root_footer_links(html: str) -> str:
    """Ensure root index.html exposes report and sibling portfolio footer links."""
    footer_links_pattern = re.compile(
        r'<(?:span|nav)\b[^>]*\bclass="footer-links"[^>]*>.*?</(?:span|nav)>',
        re.DOTALL,
    )
    if footer_links_pattern.search(html):
        return footer_links_pattern.sub(lambda _m: root_footer_links_html(), html, count=1)
    return html


def llms_txt(reports: list[tuple[str, str, str, str]]) -> str:
    """Build deterministic, truthful machine-context index for /llms.txt."""
    origin = PUBLIC_SITE_URL
    digest_origin = emitted_origin("SentryDigest")
    insight_origin = emitted_origin("SentryInsight")
    control_names = ", ".join(entry[0] for entry in CONTROLS.values())

    archive_lines: list[str] = []
    for report_key, title, generated_at, _label in reports:
        if len(archive_lines) >= LLMS_ARCHIVE_LIMIT:
            break
        clean_title = title.replace("\u2014", "-").strip()
        if contains_virtual_event(clean_title):
            continue
        archive_lines.append(
            f"- [{report_key}]({origin}archive/{report_key}/report.md): "
            f"{clean_title} ({generated_at})"
        )
    if not archive_lines:
        archive_lines.append("- No archived reports are available yet.")

    lines = [
        "# GRCInsight",
        "",
        (
            "> Audit-ready governance, risk, and compliance intelligence derived from "
            "curated security reporting, with verified direct-quote grounding and "
            "bounded control-area findings."
        ),
        "",
        (
            "GRCInsight publishes model-backed GRC briefings for compliance, risk, "
            f"audit, and control owners at {origin}."
        ),
        "",
        "## Scope and Verification Boundaries",
        "",
        (
            f"- Control catalog: {control_names} (mapped to ISO/IEC 27001:2022 Annex A "
            "and NIST CSF 2.0 reference controls as review aids, not compliance determinations)."
        ),
        (
            "- Grounding contract: New reports use report_plan contract v6 with verbatim "
            "direct-quote extraction from retained source receipts, exact source-title/URL "
            "linking, and whole-report recomposition checks."
        ),
        (
            "- Publication discipline: Only model-backed reports with attested upstream "
            "model provenance and complete source records are published. Refused runs "
            "retain the last verified report and record a safe refusal category in "
            "publication-state.json."
        ),
        (
            "- Review priorities are inferred review orderings based on quoted evidence, "
            "not measured severity or legal applicability."
        ),
        "",
        "## Current Report and Machine Endpoints",
        "",
        f"- [Latest Report (Markdown)]({origin}index.md): Current published GRC intelligence report in Markdown.",
        f"- [Current Findings (JSON)]({origin}current-findings.json): Schema v1 summary of active control areas, finding count, and canonical reporting-identity-v1 fragments.",
        f"- [Evidence Manifest (JSON)]({origin}evidence-manifest.json): Retained source titles, URLs, CVEs, report_plan, model provenance, and dated SentryDigest issue handoff.",
        f"- [Publication State (JSON)]({origin}publication-state.json): Latest publish or retention outcome bound to the current evidence manifest digest.",
        f"- [Publication History (JSON)]({origin}publication-history.json): Bounded newest-first journal of up to 30 terminal publication outcomes.",
        "",
        "## Recent Archive Issues (Markdown)",
        "",
        *archive_lines,
        "",
        "## Related Portfolio Context",
        "",
        "- [Rico Manifesto](https://ricomanifesto.com/llms.txt): Portfolio overview and project index.",
        f"- [SentryDigest]({digest_origin}llms.txt): Upstream curated security news feed and dated reporting archive.",
        f"- [SentryInsight]({insight_origin}llms.txt): Technical vulnerability and threat intelligence briefings.",
        (
            f"- [Security & GRC Notes]({NEWSLETTER_URL}): Email briefings combining active "
            "exploitation, governance shifts, and security radar."
        ),
        "",
    ]
    return "\n".join(lines).replace("\u2014", "-")


def with_earlier_coverage(report_html: str, history_html: str) -> tuple[str, str]:
    """Place the optional history card immediately before About this report.

    Returns the report HTML and anything to place directly after the report
    container. History never precedes the report: without exactly one
    provenance boundary the card follows the container, with a diagnostic.
    """
    if not history_html:
        return report_html, ""
    if report_html.count(PROVENANCE_BOUNDARY) == 1:
        return report_html.replace(PROVENANCE_BOUNDARY, history_html + PROVENANCE_BOUNDARY, 1), ""
    print(
        "site build: earlier coverage placed after the report "
        "(provenance boundary not found exactly once)",
        file=sys.stderr,
    )
    return report_html, f"          {history_html}\n"


def historical_context_note(archive_href: str | None = None) -> str:
    boundary_iso = DATED_DIGEST_HANDOFF_BOUNDARY.isoformat().replace("+00:00", "Z")
    archive_link = (
        f' <a href="{escape(archive_href, quote=True)}">Read the archive history</a>.'
        if archive_href is not None
        else ""
    )
    return f"""<aside class="archive-note" aria-label="Historical context links">
        <strong>Historical context note:</strong> Reports published before <time datetime="{boundary_iso}">{escape(display_timestamp(DATED_DIGEST_HANDOFF_BOUNDARY))}</time> retain their publication-era rolling SentryDigest links. Those links may no longer land on the original card; the archived reports remain unchanged.{archive_link}
      </aside>"""


def with_site_icons(html: str, static_prefix: str) -> str:
    favicon_href = f'{static_prefix}/favicon.ico'
    if html.count("</head>") != 1:
        return html

    icon_hrefs = (
        favicon_href,
        f"{static_prefix}/icon.svg",
        f"{static_prefix}/apple-touch-icon.png",
    )
    for href in icon_hrefs:
        # The pattern needs this literal attribute; skip the whole-page scan
        # when it is absent (archive pages never carry these links).
        if f'href="{href}"' not in html:
            continue
        html = re.sub(
            rf'[ \t]*<link\b[^>]*\bhref="{re.escape(href)}"[^>]*>[ \t]*\n?',
            "",
            html,
        )
    icon_links = (
        f'    <link rel="icon" href="{favicon_href}" sizes="48x48">\n'
        f'    <link rel="icon" type="image/svg+xml" href="{static_prefix}/icon.svg">\n'
        f'    <link rel="apple-touch-icon" href="{static_prefix}/apple-touch-icon.png">\n'
    )
    return re.sub(r"[ \t]*</head>", f"{icon_links}  </head>", html, count=1)


def with_archive_detail_chrome(html: str, generated: datetime) -> str:
    html = with_site_icons(html, "../../static")
    region = re.compile(
        rf"{re.escape(ARCHIVE_CONTEXT_START)}.*?{re.escape(ARCHIVE_CONTEXT_END)}",
        re.DOTALL,
    )
    matches = region.findall(html)
    if len(matches) > 1 or (
        (ARCHIVE_CONTEXT_START in html) != (ARCHIVE_CONTEXT_END in html)
    ):
        fail("archive detail page has invalid historical-context markers")
    if generated >= DATED_DIGEST_HANDOFF_BOUNDARY:
        return region.sub("", html) if matches else html

    context_node = (
        f"{ARCHIVE_CONTEXT_START}\n"
        f'    <div class="container archive-context">\n'
        f"      {historical_context_note('../')}\n"
        f"    </div>\n"
        f"    {ARCHIVE_CONTEXT_END}"
    )
    if matches:
        return region.sub(lambda _match: context_node, html)
    main_node = '<main class="container archive-report">'
    if html.count(main_node) != 1:
        fail("archive detail page must contain one report body")
    return html.replace(main_node, f"{context_node}\n    {main_node}", 1)


def archive_detail_html(
    markdown: str, manifest: object = None, report_html: str | None = None
) -> str:
    fields = report_fields(markdown)
    title = fields.get("title", "GRC Intelligence Report")
    generated_raw = fields.get("generated", "")
    generated = parse_generated(generated_raw)
    if report_html is None:
        report_html = render_report(markdown, manifest)
    html = f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{escape(title)} | GRCInsight Archive</title>
    <meta name="description" content="Archived GRCInsight intelligence report generated {escape(display_date(generated))}.">
    <link rel="stylesheet" href="../../static/style.css">
  </head>
  <body>
    <header class="app-header">
      <div class="container">
        <h1 class="title">{escape(title)}</h1>
        <time class="subtitle" datetime="{escape(generated_raw, quote=True)}">Generated {escape(display_date(generated))}</time>
        <nav class="header-links" aria-label="Report resources"><a href="../../">Latest report</a><a href="../">Archive</a><a href="report.md">Markdown</a></nav>
      </div>
    </header>
    <main class="container archive-report">{report_html}</main>
    <footer class="app-footer"><div class="container"><span>GRCInsight report archive</span></div></footer>
  </body>
</html>
"""
    return with_archive_detail_chrome(html, generated)


def archive_index_html(
    reports: list[tuple[str, str, str, str]], history_html: str = ""
) -> str:
    items = "\n".join(
        f'<li><a href="{escape(report_key, quote=True)}/"><span>{escape(title)}</span><time datetime="{escape(generated_at, quote=True)}">{escape(label)}</time></a></li>'
        for report_key, title, generated_at, label in reports
    )
    if not items:
        items = "<li>No archived reports are available yet.</li>"
    historical_note = ""
    if any(
        parse_generated(generated_at) < DATED_DIGEST_HANDOFF_BOUNDARY
        for _, _, generated_at, _ in reports
    ):
        historical_note = f"      {historical_context_note()}\n"
    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Report Archive | GRCInsight</title>
    <meta name="description" content="Dated, model-backed GRCInsight intelligence reports.">
    <link rel="canonical" href="{PUBLIC_SITE_URL}archive/">
    <link rel="icon" href="../static/favicon.ico" sizes="48x48">
    <link rel="icon" type="image/svg+xml" href="../static/icon.svg">
    <link rel="apple-touch-icon" href="../static/apple-touch-icon.png">
    <link rel="stylesheet" href="../static/style.css">
  </head>
  <body>
    <header class="app-header"><div class="container"><h1 class="title">Report Archive</h1><p class="subtitle">Dated model-backed reports preserved at publication.</p><nav class="header-links" aria-label="Report resources"><a href="../">Latest report</a></nav></div></header>
    <main class="container archive-shell">
      <p>History begins August 13, 2026. A report is added only after the model-backed publication gate succeeds.</p>
{historical_note}{history_html}      <ol class="archive-list">{items}</ol>
    </main>
    <footer class="app-footer"><div class="container"><span>GRCInsight report archive</span></div></footer>
  </body>
</html>
"""


def publication_history_html(history: dict[str, object]) -> str:
    events = history["events"]
    assert isinstance(events, list)
    items: list[str] = []
    for event in events:
        assert isinstance(event, dict)
        event_at_raw = str(event["event_at"])
        event_at = parse_generated(event_at_raw)
        report_generated = parse_generated(str(event["report_generated_at"]))
        report_href = f"../archive/{archive_slug(report_generated)}/"
        if event["outcome"] == "retained":
            label = category_label(event["refusal_category"])
            outcome_text = (
                "Current model-backed report retained because of "
                f"a {label} refusal."
            )
        else:
            outcome_text = "Model-backed report published."
        items.append(
            f'<li class="publication-history-entry" data-outcome="{escape(str(event["outcome"]), quote=True)}">'
            f'<div><strong>{escape(outcome_text)}</strong>'
            f'<time datetime="{escape(event_at_raw, quote=True)}">{escape(display_timestamp(event_at))}</time></div>'
            f'<a href="{escape(report_href, quote=True)}">Report generated {escape(display_timestamp(report_generated))}</a>'
            "</li>"
        )
    history_started_raw = str(history["history_started_at"])
    history_started = parse_generated(history_started_raw)
    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Publication History | GRCInsight</title>
    <meta name="description" content="Recent GRCInsight report publication and retention outcomes.">
    <link rel="canonical" href="{PUBLIC_SITE_URL}publication-history/">
    <link rel="icon" href="../static/favicon.ico" sizes="48x48">
    <link rel="icon" type="image/svg+xml" href="../static/icon.svg">
    <link rel="apple-touch-icon" href="../static/apple-touch-icon.png">
    <link rel="stylesheet" href="../static/style.css">
  </head>
  <body>
    <header class="app-header">
      <div class="container">
        <div class="brand-line">
          <span class="brand-kicker">GRCInsight</span>
          <span class="brand-note">Briefing for compliance, risk and audit leaders</span>
        </div>
        <h1 class="title">Publication History</h1>
        <p class="subtitle">Recent report publication and retention outcomes.</p>
        <nav class="header-links" aria-label="Report resources"><a href="../">Latest report</a><a href="../archive/">Report archive</a><a href="../publication-history.json">Machine-readable history</a></nav>
        <button id="themeToggle" class="theme-toggle" aria-label="Switch to dark theme" title="Switch to dark theme">Dark mode</button>
      </div>
    </header>
    <main class="container publication-history-shell">
      <p>This bounded journal begins <time datetime="{escape(history_started_raw, quote=True)}">{escape(display_timestamp(history_started))}</time> and retains the newest {history['max_entries']} terminal outcomes. Earlier outcomes were not reconstructed. {escape(schedule_clause(history))}</p>
      <ol class="publication-history-list">{"".join(items)}</ol>
    </main>
    <footer class="app-footer"><div class="container"><span>GRCInsight publication history</span>{portfolio_footer_links_html()}</div></footer>
    <script src="../static/app.js"></script>
  </body>
</html>
"""


def _history_report(key: str, generated: datetime, plan, sources: list, html: str):
    findings = source_history.findings_from_plan(report_finding_groups(plan), sources)
    return source_history.Report(
        key=key,
        generated=generated,
        findings=findings,
        anchors=frozenset(f.number for f in findings if f'id="finding-{f.number}"' in html),
    )


class HistoryCorpus(NamedTuple):
    anchor: datetime
    current: object  # source_history.Report, or None when the current plan is not comparable
    reports: list
    excluded: list


def _omitted(surface: str, error: BaseException) -> None:
    print(f"site build: optional {surface} omitted ({type(error).__name__})", file=sys.stderr)


def history_corpus(
    markdown: str,
    current_manifest: object,
    current_plan,
    current_html: str,
    archived: list,
    archived_plans: list,
    archived_html: list[str],
) -> HistoryCorpus:
    """The comparable reports shared by every history surface; raises on unreadable input."""
    anchor = parse_generated(report_fields(markdown).get("generated", ""))
    reports, excluded = [], []
    for (report_md, _markdown, manifest, _fields, generated), plan, html in zip(
        archived, archived_plans, archived_html
    ):
        key = report_md.parent.name
        if plan is None:
            excluded.append(
                source_history.Excluded(
                    key=key,
                    generated=generated,
                    reason=source_history.exclusion_reason(manifest),
                )
            )
        else:
            reports.append(_history_report(key, generated, plan, manifest["sources"], html))
    current = None
    if current_plan is not None:
        current = _history_report(
            archive_slug(anchor), anchor, current_plan, current_manifest["sources"], current_html
        )
    return HistoryCorpus(anchor, current, reports, excluded)


def source_history_html(corpus: HistoryCorpus | None) -> tuple[str, str]:
    """Optional history surfaces; on any error both are omitted and the build continues."""
    if corpus is None:
        return "", ""
    try:
        return source_history.build_views(
            corpus.current, corpus.anchor, corpus.reports, corpus.excluded
        )
    except Exception as error:  # noqa: BLE001 - optional projection, never a publication gate
        _omitted("source history", error)
        return "", ""


def _note_unpresented_regulatory_rows_count(rows: int) -> None:
    if rows:
        print(
            f"site build: the current report carries {rows} regulatory "
            f"{'row' if rows == 1 else 'rows'} that the site does not present",
            file=sys.stderr,
        )


def note_unpresented_regulatory_rows(plan) -> None:
    """A tripwire, not a gate: the site never presents regulatory rows."""
    _note_unpresented_regulatory_rows_count(
        len(plan.regulatory_changes) if plan is not None else 0
    )


class _CachedReport(NamedTuple):
    report_html: str
    comparable: bool
    findings: tuple[source_history.Finding, ...]
    anchors: frozenset[int]
    exclusion_reason: str | None
    regulatory_rows: int


def _resolve_cache_path(cache_path: Path | str | None | object) -> Path | None:
    if cache_path is _USE_DEFAULT_CACHE:
        env_value = os.environ.get(SITE_BUILD_CACHE_ENV)
        if env_value is None:
            return SITE_BUILD_CACHE_PATH
        if env_value.strip().lower() in _CACHE_DISABLED_VALUES:
            return None
        return Path(env_value)
    if cache_path is None:
        return None
    return Path(cache_path)


def _hash_part(hasher, tag: str, data: bytes) -> None:
    hasher.update(tag.encode("utf-8"))
    hasher.update(b"\0")
    hasher.update(str(len(data)).encode("ascii"))
    hasher.update(b":")
    hasher.update(data)
    hasher.update(b"\0")


def _cache_base_hasher():
    try:
        hasher = hashlib.sha256()
        _hash_part(hasher, "schema", SITE_BUILD_CACHE_VERSION.encode("utf-8"))
        _hash_part(hasher, "build_site.py", BUILD_SITE_PY.read_bytes())
        _hash_part(hasher, "report_plan.py", REPORT_PLAN_PY.read_bytes())
        _hash_part(hasher, "reporting_connections.py", REPORTING_CONNECTIONS_PY.read_bytes())
        _hash_part(hasher, "source_history.py", SOURCE_HISTORY_PY.read_bytes())
        _hash_part(hasher, "renderer.js", RENDERER_JS.read_bytes())
        origins_bytes = json.dumps(
            presentation_origins(), sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        _hash_part(hasher, "presentation_origins", origins_bytes)
        return hasher
    except OSError:
        return None


def _read_markdown_bytes_and_text(path: Path) -> tuple[bytes, str]:
    if not path.exists():
        fail(f"missing {path.relative_to(REPO_ROOT)}")
    raw = path.read_bytes()
    text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    return raw, text


def _read_manifest_raw(path: Path) -> tuple[str, bytes]:
    try:
        return "present", path.read_bytes()
    except FileNotFoundError:
        return "missing", b""
    except OSError:
        return "unreadable", b""


def _parse_manifest_bytes(state: str, raw: bytes) -> object:
    if state != "present":
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def _report_cache_key(
    base_hasher, markdown_bytes: bytes, manifest_state: str, manifest_bytes: bytes
) -> str | None:
    if base_hasher is None:
        return None
    hasher = base_hasher.copy()
    _hash_part(hasher, "report.md", markdown_bytes)
    _hash_part(hasher, "manifest_state", manifest_state.encode("ascii"))
    _hash_part(hasher, "evidence-manifest.json", manifest_bytes)
    return hasher.hexdigest()


def _serialize_cache_entry(entry: _CachedReport) -> dict[str, object]:
    if entry.comparable:
        return {
            "report_html": entry.report_html,
            "comparable": True,
            "findings": [
                {
                    "number": finding.number,
                    "control_id": finding.control_id,
                    "label": finding.label,
                    "summary": finding.summary,
                    "sources": [
                        {
                            "url": source.url,
                            "title": source.title,
                            "cves": list(source.cves),
                            "summary": source.summary,
                            "referenced_urls": list(source.referenced_urls),
                        }
                        for source in finding.sources
                    ],
                }
                for finding in entry.findings
            ],
            "anchors": sorted(entry.anchors),
            "regulatory_rows": entry.regulatory_rows,
        }
    return {
        "report_html": entry.report_html,
        "comparable": False,
        "exclusion_reason": entry.exclusion_reason,
    }


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _deserialize_cache_entry(raw: object) -> _CachedReport | None:
    if not isinstance(raw, dict):
        return None
    report_html = raw.get("report_html")
    comparable = raw.get("comparable")
    if not isinstance(report_html, str) or not isinstance(comparable, bool):
        return None
    if comparable:
        raw_findings = raw.get("findings")
        raw_anchors = raw.get("anchors")
        regulatory_rows = raw.get("regulatory_rows", 0)
        if (
            not isinstance(raw_findings, list)
            or not isinstance(raw_anchors, list)
            or not _is_strict_int(regulatory_rows)
            or regulatory_rows < 0
        ):
            return None
        findings: list[source_history.Finding] = []
        for item in raw_findings:
            if not isinstance(item, dict):
                return None
            number = item.get("number")
            control_id = item.get("control_id")
            label = item.get("label")
            finding_summary = item.get("summary", "")
            raw_sources = item.get("sources")
            if (
                not _is_strict_int(number)
                or not isinstance(control_id, str)
                or not isinstance(label, str)
                or not isinstance(finding_summary, str)
                or not isinstance(raw_sources, list)
            ):
                return None
            sources: list[source_history.Source] = []
            for source in raw_sources:
                if not isinstance(source, dict):
                    return None
                s_url = source.get("url")
                s_title = source.get("title")
                s_cves = source.get("cves", [])
                s_summary = source.get("summary", "")
                s_refs = source.get("referenced_urls", [])
                if (
                    not isinstance(s_url, str)
                    or not isinstance(s_title, str)
                    or not isinstance(s_cves, list)
                    or not all(isinstance(cve, str) for cve in s_cves)
                    or not isinstance(s_summary, str)
                    or not isinstance(s_refs, list)
                    or not all(isinstance(ref, str) for ref in s_refs)
                ):
                    return None
                sources.append(
                    source_history.Source(
                        url=s_url,
                        title=s_title,
                        cves=tuple(s_cves),
                        summary=s_summary,
                        referenced_urls=tuple(s_refs),
                    )
                )
            findings.append(
                source_history.Finding(
                    number=number,
                    control_id=control_id,
                    label=label,
                    sources=tuple(sources),
                    summary=finding_summary,
                )
            )
        if not all(_is_strict_int(anchor) for anchor in raw_anchors):
            return None
        return _CachedReport(
            report_html=report_html,
            comparable=True,
            findings=tuple(findings),
            anchors=frozenset(raw_anchors),
            exclusion_reason=None,
            regulatory_rows=regulatory_rows,
        )
    reason = raw.get("exclusion_reason")
    if not isinstance(reason, str) or not reason:
        return None
    return _CachedReport(
        report_html=report_html,
        comparable=False,
        findings=(),
        anchors=frozenset(),
        exclusion_reason=reason,
        regulatory_rows=0,
    )


def _load_build_cache(cache_path: Path) -> tuple[dict[str, _CachedReport], bool]:
    try:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        return {}, False
    if (
        not isinstance(payload, dict)
        or payload.get("schema_version") != SITE_BUILD_CACHE_VERSION
        or not isinstance(payload.get("entries"), dict)
    ):
        return {}, False
    entries: dict[str, _CachedReport] = {}
    clean = True
    for key, value in payload["entries"].items():
        if not isinstance(key, str):
            clean = False
            continue
        parsed = _deserialize_cache_entry(value)
        if parsed is None:
            clean = False
            continue
        entries[key] = parsed
    return entries, clean


def _save_build_cache(cache_path: Path, entries: dict[str, _CachedReport]) -> None:
    tmp_path: str | None = None
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": SITE_BUILD_CACHE_VERSION,
            "entries": {key: _serialize_cache_entry(entry) for key, entry in entries.items()},
        }
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=cache_path.parent,
            prefix=f".{cache_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = handle.name
            json.dump(payload, handle, separators=(",", ":"))
            handle.flush()
        os.replace(tmp_path, cache_path)
        tmp_path = None
    except OSError:
        return
    finally:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _build_cached_report(plan, manifest: object, report_html: str) -> _CachedReport:
    if plan is None:
        return _CachedReport(
            report_html=report_html,
            comparable=False,
            findings=(),
            anchors=frozenset(),
            exclusion_reason=source_history.exclusion_reason(manifest),
            regulatory_rows=0,
        )
    findings = source_history.findings_from_plan(report_finding_groups(plan), manifest["sources"])
    anchors = frozenset(
        finding.number for finding in findings if f'id="finding-{finding.number}"' in report_html
    )
    return _CachedReport(
        report_html=report_html,
        comparable=True,
        findings=findings,
        anchors=anchors,
        exclusion_reason=None,
        regulatory_rows=len(plan.regulatory_changes),
    )


def _history_corpus_from_entries(
    markdown: str,
    current_entry: _CachedReport,
    archived: list,
    archived_entries: list[_CachedReport],
) -> HistoryCorpus:
    anchor = parse_generated(report_fields(markdown).get("generated", ""))
    reports, excluded = [], []
    for (report_md, _md, _state, _bytes, _fields, generated, _key), entry in zip(
        archived, archived_entries
    ):
        key = report_md.parent.name
        if entry.comparable:
            reports.append(
                source_history.Report(
                    key=key,
                    generated=generated,
                    findings=entry.findings,
                    anchors=entry.anchors,
                )
            )
        else:
            assert entry.exclusion_reason is not None
            excluded.append(
                source_history.Excluded(
                    key=key,
                    generated=generated,
                    reason=entry.exclusion_reason,
                )
            )
    current = None
    if current_entry.comparable:
        current = source_history.Report(
            key=archive_slug(anchor),
            generated=anchor,
            findings=current_entry.findings,
            anchors=current_entry.anchors,
        )
    return HistoryCorpus(anchor, current, reports, excluded)


def _canonical_utc_timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _extract_legacy_cited_source_ids(markdown: str, sources: list[object]) -> set[int]:
    body_start = re.search(r"^## ", markdown, re.MULTILINE)
    body = markdown[body_start.start() :] if body_start is not None else markdown
    highlights = re.search(r"(?m)^##\s+Source Highlights\s*$", body)
    scope = body[: highlights.start()] if highlights is not None else body
    linked_urls = set(re.findall(r"https?://[^\s)\]>\"']+", scope))
    normalized_linked: set[str] = set()
    for url in linked_urls:
        try:
            normalized_linked.add(normalize_reporting_url(url))
        except ReportingIdentityError:
            continue
    cited: set[int] = set()
    for index, source in enumerate(sources, start=1):
        if not isinstance(source, dict):
            continue
        url = source.get("url")
        if not isinstance(url, str):
            continue
        try:
            if normalize_reporting_url(url) in normalized_linked:
                cited.add(index)
        except ReportingIdentityError:
            continue
    return cited


def current_findings_payload(
    markdown: str,
    manifest: object,
    plan: object = None,
) -> dict[str, object]:
    """Deterministically project the schema v1 current-findings payload."""
    fields = report_fields(markdown)
    generated_raw = fields.get("generated", "")
    if not generated_raw and isinstance(manifest, dict):
        generated_raw = str(manifest.get("generated_at", "") or "")
    parsed_generated = parse_generated(generated_raw)
    generated_at = _canonical_utc_timestamp(parsed_generated)
    report_date = parsed_generated.strftime("%Y-%m-%d")

    if not isinstance(manifest, dict) or not isinstance(manifest.get("sources"), list):
        fail("current findings requires an evidence manifest with sources")
    sources = manifest["sources"]

    resolved_plan = plan if plan is not None else eligible_plan(markdown, manifest)
    if resolved_plan is None and manifest.get("report_plan") is not None:
        try:
            resolved_plan = load_report_plan(
                manifest["report_plan"],
                sources,
                contract_version=manifest.get("report_contract_version", 1),
            )
        except (ValueError, KeyError, TypeError, IndexError):
            resolved_plan = None

    control_ids: set[str] = set()
    cited_source_ids: set[int] = set()
    finding_count = 0

    if resolved_plan is not None:
        if resolved_plan.executive_brief is not None:
            finding_count = len(report_finding_groups(resolved_plan)) + len(
                resolved_plan.regulatory_changes
            )
        else:
            finding_count = len(resolved_plan.control_implications) + len(
                resolved_plan.regulatory_changes
            )
        for row in resolved_plan.control_implications:
            if row.control_id not in CONTROLS:
                fail(f"unsupported control_id in report plan: {row.control_id}")
            control_ids.add(row.control_id)
            cited_source_ids.update(row.source_ids)
        for row in resolved_plan.regulatory_changes:
            cited_source_ids.add(row.source_id)
    elif isinstance(manifest.get("report_plan"), dict):
        raw_plan = manifest["report_plan"]
        raw_controls = raw_plan.get("control_implications") or []
        raw_regulatory = raw_plan.get("regulatory_changes") or []
        if not isinstance(raw_controls, list) or not isinstance(raw_regulatory, list):
            fail("current findings report_plan lists are invalid")
        grouped_keys: set[tuple[str, str, str, str]] = set()
        has_focus = any(isinstance(row, dict) and row.get("focus") for row in raw_controls)
        for row in raw_controls:
            if not isinstance(row, dict):
                fail("current findings control_implications row must be an object")
            control_id = row.get("control_id")
            if not isinstance(control_id, str) or control_id not in CONTROLS:
                fail(f"unsupported control_id in report plan: {control_id}")
            control_ids.add(control_id)
            if has_focus:
                grouped_keys.add(
                    (
                        str(row.get("focus", "")),
                        str(row.get("evidence_excerpt", "")),
                        control_id,
                        str(row.get("priority", "")),
                    )
                )
            for source_id in row.get("source_ids") or []:
                if type(source_id) is int:
                    cited_source_ids.add(source_id)
        for row in raw_regulatory:
            if not isinstance(row, dict):
                fail("current findings regulatory_changes row must be an object")
            if type(row.get("source_id")) is int:
                cited_source_ids.add(row["source_id"])
            for source_id in row.get("source_ids") or []:
                if type(source_id) is int:
                    cited_source_ids.add(source_id)
        control_count = len(grouped_keys) if has_focus else len(raw_controls)
        finding_count = control_count + len(raw_regulatory)
    else:
        cited_source_ids = _extract_legacy_cited_source_ids(markdown, sources)
        finding_count = max(1, len(cited_source_ids))

    if finding_count < 1:
        fail("current findings requires at least one finding")

    fragments: set[str] = set()
    for source_id in sorted(cited_source_ids):
        if type(source_id) is not int or not 1 <= source_id <= len(sources):
            fail(f"current findings cited source_id out of range: {source_id}")
        source = sources[source_id - 1]
        url = source.get("url") if isinstance(source, dict) else None
        if not isinstance(url, str) or not url.strip():
            fail(f"current findings cited source {source_id} is missing a URL")
        try:
            fragments.add(reporting_fragment(url))
        except ReportingIdentityError as error:
            fail(f"current findings cited source URL is invalid: {error}")

    sorted_controls = sorted(control_ids)
    sorted_fragments = sorted(fragments)
    return {
        "schema_version": 1,
        "report_date": report_date,
        "generated_at": generated_at,
        "report_url": PUBLIC_SITE_URL,
        "finding_count": finding_count,
        "controls": sorted_controls,
        "cited_article_count": len(sorted_fragments),
        "reporting_fragments": sorted_fragments,
    }


def current_findings_json(
    markdown: str,
    manifest: object,
    plan: object = None,
) -> str:
    return json.dumps(current_findings_payload(markdown, manifest, plan), indent=2) + "\n"


def expected_outputs(
    markdown: str,
    template: str,
    publication_state: dict[str, object] | None = None,
    publication_history: dict[str, object] | None = None,
    *,
    cache_path: Path | str | None | object = _USE_DEFAULT_CACHE,
) -> dict[Path, str]:
    if publication_history is None:
        fail("publication history is required")

    resolved_cache_path = _resolve_cache_path(cache_path)
    base_hasher = _cache_base_hasher() if resolved_cache_path is not None else None
    if resolved_cache_path is not None and base_hasher is not None:
        cached_entries, cache_loaded_cleanly = _load_build_cache(resolved_cache_path)
    else:
        cached_entries, cache_loaded_cleanly = {}, False

    current_manifest_state, current_manifest_bytes = _read_manifest_raw(EVIDENCE_MANIFEST)
    current_cache_key = _report_cache_key(
        base_hasher, markdown.encode("utf-8"), current_manifest_state, current_manifest_bytes
    )

    archived: list[tuple[Path, str, str, bytes, dict[str, str], datetime, str | None]] = []
    if ARCHIVE_DIR.exists():
        for report_md in sorted(ARCHIVE_DIR.glob("????-??-??T??-??-??Z/report.md"), reverse=True):
            raw_md_bytes, archived_markdown = _read_markdown_bytes_and_text(report_md)
            fields = report_fields(archived_markdown)
            generated = parse_generated(fields.get("generated", ""))
            if archive_slug(generated) != report_md.parent.name:
                fail(
                    "archive timestamp does not match Generated metadata: "
                    f"{report_md.relative_to(REPO_ROOT)}"
                )
            manifest_state, manifest_bytes = _read_manifest_raw(
                report_md.parent / "evidence-manifest.json"
            )
            entry_key = _report_cache_key(
                base_hasher, raw_md_bytes, manifest_state, manifest_bytes
            )
            archived.append(
                (
                    report_md,
                    archived_markdown,
                    manifest_state,
                    manifest_bytes,
                    fields,
                    generated,
                    entry_key,
                )
            )

    all_specs: list[tuple[str, str, bytes, str | None]] = [
        (markdown, current_manifest_state, current_manifest_bytes, current_cache_key)
    ] + [
        (archived_markdown, manifest_state, manifest_bytes, entry_key)
        for _, archived_markdown, manifest_state, manifest_bytes, _, _, entry_key in archived
    ]

    miss_index_by_key: dict[str, int] = {}
    misses: list[tuple[str, object, str | None]] = []
    slot_resolution: list[tuple[str, _CachedReport | int]] = []
    had_cache_miss = False

    for md_text, manifest_state, manifest_bytes, entry_key in all_specs:
        if entry_key is not None and entry_key in cached_entries:
            slot_resolution.append(("hit", cached_entries[entry_key]))
            continue
        had_cache_miss = True
        if entry_key is not None and entry_key in miss_index_by_key:
            slot_resolution.append(("miss", miss_index_by_key[entry_key]))
            continue
        miss_idx = len(misses)
        if entry_key is not None:
            miss_index_by_key[entry_key] = miss_idx
        misses.append((md_text, _parse_manifest_bytes(manifest_state, manifest_bytes), entry_key))
        slot_resolution.append(("miss", miss_idx))

    # Gate and batch-render only uncached reports; warm runs spawn zero Node processes.
    missed_plans = [eligible_plan(md_text, manifest) for md_text, manifest, _ in misses]
    missed_html = (
        render_reports(
            [(md_text, manifest) for md_text, manifest, _ in misses],
            [plan_review_rows(plan) for plan in missed_plans],
        )
        if misses
        else []
    )

    history_failed = False
    missed_entries: list[_CachedReport] = []
    for (_md_text, manifest, _entry_key), plan, html in zip(misses, missed_plans, missed_html):
        if history_failed:
            missed_entries.append(_CachedReport(html, False, (), frozenset(), None, 0))
            continue
        try:
            missed_entries.append(_build_cached_report(plan, manifest, html))
        except Exception as error:  # noqa: BLE001 - optional projection, never a publication gate
            _omitted("source history", error)
            history_failed = True
            missed_entries.append(_CachedReport(html, False, (), frozenset(), None, 0))

    resolved: list[_CachedReport] = [
        value if kind == "hit" else missed_entries[value]  # type: ignore[index]
        for kind, value in slot_resolution
    ]
    current_entry, *archived_entries = resolved

    if slot_resolution[0][0] == "hit":
        _note_unpresented_regulatory_rows_count(current_entry.regulatory_rows)
    else:
        note_unpresented_regulatory_rows(missed_plans[slot_resolution[0][1]])  # type: ignore[index]

    if history_failed:
        corpus = None
    else:
        try:
            corpus = _history_corpus_from_entries(
                markdown, current_entry, archived, archived_entries
            )
        except Exception as error:  # noqa: BLE001 - optional projection, never a publication gate
            _omitted("source history", error)
            corpus = None

    if resolved_cache_path is not None and base_hasher is not None and not history_failed:
        active_entries: dict[str, _CachedReport] = {}
        for (_, _, _, entry_key), entry in zip(all_specs, resolved):
            if entry_key is not None:
                active_entries[entry_key] = entry
        if (
            not cache_loaded_cleanly
            or had_cache_miss
            or len(active_entries) != len(cached_entries)
        ):
            _save_build_cache(resolved_cache_path, active_entries)

    if slot_resolution[0][0] == "hit":
        current_manifest = _parse_manifest_bytes(current_manifest_state, current_manifest_bytes)
        current_plan = None
    else:
        current_miss_index = slot_resolution[0][1]
        assert isinstance(current_miss_index, int)
        current_manifest = misses[current_miss_index][1]
        current_plan = missed_plans[current_miss_index]

    current_history, archive_history = source_history_html(corpus)
    outputs = {
        INDEX_HTML: current_index_html(
            template,
            markdown,
            publication_state,
            publication_history,
            report_html=current_entry.report_html,
            history_html=current_history,
        ),
        CURRENT_FINDINGS: current_findings_json(markdown, current_manifest, current_plan),
        PUBLICATION_HISTORY_INDEX: publication_history_html(publication_history),
    }
    reports: list[tuple[str, str, str, str]] = []
    for (report_md, archived_markdown, _, _, fields, generated, _), entry in zip(
        archived, archived_entries
    ):
        # Markdown and manifests retain publication-era evidence; HTML is a
        # deterministic reader projection shared with the current report.
        outputs[report_md.parent / "index.html"] = archive_detail_html(
            archived_markdown, report_html=entry.report_html
        )
        reports.append(
            (
                report_md.parent.name,
                fields.get("title", "GRC Intelligence Report"),
                generated.isoformat().replace("+00:00", "Z"),
                display_timestamp(generated),
            )
        )
    outputs[ARCHIVE_DIR / "index.html"] = archive_index_html(reports, archive_history)
    llms_path = (
        SITE_DIR / "llms.txt"
        if LLMS_TXT == _DEFAULT_LLMS_TXT and SITE_DIR != _DEFAULT_SITE_DIR
        else LLMS_TXT
    )
    outputs[llms_path] = llms_txt(reports)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--archive-current",
        action="store_true",
        help="Store the current report under its generated UTC timestamp before building.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Fail instead of writing when generated site artifacts are stale.",
    )
    args = parser.parse_args()

    markdown = read_text(INDEX_MD)
    fields = report_fields(markdown)
    generated = parse_generated(fields.get("generated", ""))
    if args.archive_current:
        report_md = ARCHIVE_DIR / archive_slug(generated) / "report.md"
        archive_manifest = report_md.parent / "evidence-manifest.json"
        if args.check:
            fail("--archive-current and --check cannot be combined")
        report_md.parent.mkdir(parents=True, exist_ok=True)
        report_md.write_text(markdown.rstrip() + "\n", encoding="utf-8")
        archive_manifest.write_text(read_text(EVIDENCE_MANIFEST), encoding="utf-8")

    template = read_text(INDEX_HTML)
    manifest_bytes = EVIDENCE_MANIFEST.read_bytes()
    publication_state, publication_history = load_publication_artifacts(manifest_bytes)
    outputs = expected_outputs(
        markdown, template, publication_state, publication_history
    )
    stale = []
    for path, content in outputs.items():
        if path.exists() and path.read_text(encoding="utf-8") == content:
            continue
        if args.check:
            stale.append(str(path.relative_to(REPO_ROOT)))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    if stale:
        fail("stale generated artifact(s): " + ", ".join(stale))
    print("site build passed" if args.check else "site build completed")


if __name__ == "__main__":
    main()
