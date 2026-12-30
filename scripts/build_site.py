#!/usr/bin/env python3
"""Build deterministic, pre-rendered current and archived report pages."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from datetime import date, datetime, timedelta, timezone
import hashlib
from html import escape, unescape
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import NamedTuple
from urllib.parse import urlsplit
from xml.sax.saxutils import escape as xml_escape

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
from site_cache import (  # noqa: E402
    SITE_BUILD_CACHE_VERSION,
    CachedReport,
    load_build_cache,
    save_build_cache,
)
from publication_state import (  # noqa: E402
    PublicationStateError,
    category_label,
    validate_publication_history,
    validate_publication_state,
)

SITE_DIR = REPO_ROOT / "site"
INDEX_MD = SITE_DIR / "index.md"
INDEX_HTML = SITE_DIR / "index.html"
STYLE_CSS = SITE_DIR / "static" / "style.css"
LLMS_TXT = SITE_DIR / "llms.txt"
CONTROL_TRENDS = SITE_DIR / "control-trends.json"
ROBOTS_TXT = SITE_DIR / "robots.txt"
SITEMAP_XML = SITE_DIR / "sitemap.xml"
_DEFAULT_SITE_DIR = SITE_DIR
_DEFAULT_LLMS_TXT = LLMS_TXT
_DEFAULT_CONTROL_TRENDS = CONTROL_TRENDS
_DEFAULT_ROBOTS_TXT = ROBOTS_TXT
_DEFAULT_SITEMAP_XML = SITEMAP_XML
LLMS_ARCHIVE_LIMIT = 10
SITEMAP_WINDOW_DAYS = 30
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
ARCHIVE_SLUG_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z$")
EVIDENCE_MANIFEST = SITE_DIR / "evidence-manifest.json"
CURRENT_FINDINGS = SITE_DIR / "current-findings.json"
PUBLICATION_STATE = SITE_DIR / "publication-state.json"
PUBLICATION_HISTORY = SITE_DIR / "publication-history.json"
PUBLICATION_HISTORY_INDEX = SITE_DIR / "publication-history" / "index.html"
ARCHIVE_DIR = SITE_DIR / "archive"
RENDERER_JS = SITE_DIR / "static" / "renderer.js"
BUILD_SITE_PY = Path(__file__).resolve()
REPORT_PLAN_PY = REPO_ROOT / "agent" / "core" / "report_plan.py"
REPORT_PLAN_TYPES_PY = REPORT_PLAN_PY.with_name("report_plan_types.py")
SITE_CACHE_PY = BUILD_SITE_PY.with_name("site_cache.py")
REPORTING_CONNECTIONS_PY = REPO_ROOT / "agent" / "core" / "reporting_connections.py"
SOURCE_HISTORY_PY = REPO_ROOT / "scripts" / "source_history.py"
SITE_BUILD_CACHE_PATH = REPO_ROOT / ".cache" / "site-build-v1.json"
SITE_BUILD_CACHE_ENV = "GRCINSIGHT_SITE_CACHE_PATH"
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
PUBLIC_DESCRIPTION = (
    "GRCInsight turns security news into audit-ready GRC intelligence, with "
    "control-area findings, framework references, and concise action-oriented "
    "reports."
)
CANONICAL_AUTHOR: dict[str, object] = {
    "@type": "Person",
    "@id": "https://ricomanifesto.com/#michael-rico",
    "name": "Michael Rico",
    "url": "https://ricomanifesto.com/",
    "sameAs": [
        "https://github.com/ricomanifesto",
        "https://www.linkedin.com/in/ricomanifesto",
        "https://x.com/ricomanifesto",
    ],
}
NEWSLETTER_URL = "https://newsletter.ricomanifesto.com/"
THEME_COLOR_LIGHT = "#f7f3ea"
THEME_COLOR_DARK = "#171a18"
THEME_META_TAGS = (
    '    <meta name="color-scheme" content="light dark">\n'
    f'    <meta name="theme-color" content="{THEME_COLOR_LIGHT}">\n'
)
SAVED_THEME_SCRIPT = (
    "<script data-saved-theme>"
    "(function(){"
    "var s=null;"
    "try{s=localStorage.getItem('theme');}catch(e){}"
    "var d=s==='dark'||(s!=='light'&&typeof window!=='undefined'&&Boolean(window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches));"
    "document.body.classList.toggle('dark',d);"
    "var m=document.querySelector&&document.querySelector('meta[name=\"theme-color\"]');"
    f"if(m)m.setAttribute('content',d?'{THEME_COLOR_DARK}':'{THEME_COLOR_LIGHT}');"
    "})();"
    "</script>"
)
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


def display_utc_timestamp(value: datetime) -> str:
    utc = value.astimezone(timezone.utc)
    return f"{display_date(utc)} at {utc.strftime('%H:%M:%S')} UTC"


def archive_detail_title(title: str, generated: datetime) -> str:
    utc = generated.astimezone(timezone.utc)
    utc_date = utc.strftime("%Y-%m-%d")
    utc_time = utc.strftime("%H:%M:%S UTC")
    if title.endswith(utc_date):
        edition_title = f"{title} {utc_time}"
    else:
        edition_title = f"{title} - {utc_date} {utc_time}"
    return f"{edition_title} | GRCInsight Archive"


def archive_detail_description(generated: datetime) -> str:
    return (
        "Archived GRCInsight intelligence report generated "
        f"{display_utc_timestamp(generated)}."
    )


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


def parse_archive_slug(slug: str) -> datetime | None:
    if not ARCHIVE_SLUG_PATTERN.fullmatch(slug):
        return None
    try:
        return datetime.strptime(slug, "%Y-%m-%dT%H-%M-%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def discover_archive_editions(archive_dir: Path) -> list[tuple[str, datetime]]:
    """Discover valid archived editions (<slug>/index.html) with UTC timestamps."""
    if not archive_dir.is_dir():
        return []
    editions: list[tuple[str, datetime]] = []
    for child in sorted(archive_dir.iterdir()):
        if not child.is_dir() or not (child / "index.html").is_file():
            continue
        parsed = parse_archive_slug(child.name)
        if parsed is None:
            continue
        editions.append((child.name, parsed))
    return editions


def select_daily_sitemap_editions(
    editions: Sequence[tuple[str, datetime]],
    *,
    window_days: int = SITEMAP_WINDOW_DAYS,
) -> list[tuple[str, str]]:
    """Select at most one latest-UTC edition per UTC calendar day across a rolling window.

    Returns (slug, YYYY-MM-DD) pairs sorted newest UTC date first.
    Anchored deterministically to the newest valid edition's UTC date.
    """
    if window_days < 1 or not editions:
        return []
    normalized = [
        (
            slug,
            (
                generated.replace(tzinfo=timezone.utc)
                if generated.tzinfo is None
                else generated.astimezone(timezone.utc)
            ),
        )
        for slug, generated in editions
    ]
    max_utc_date = max(ts.date() for _slug, ts in normalized)
    min_utc_date = max_utc_date - timedelta(days=window_days - 1)

    latest_by_day: dict[date, tuple[datetime, str]] = {}
    for slug, ts in normalized:
        day = ts.date()
        if not (min_utc_date <= day <= max_utc_date):
            continue
        candidate = (ts, slug)
        current = latest_by_day.get(day)
        if current is None or candidate > current:
            latest_by_day[day] = candidate

    return [
        (slug, day.isoformat())
        for day, (_ts, slug) in sorted(latest_by_day.items(), reverse=True)
    ]


def sitemap_xml(
    editions: Sequence[tuple[str, datetime]],
    *,
    window_days: int = SITEMAP_WINDOW_DAYS,
) -> str:
    """Build deterministic Sitemaps 0.9 XML for root routes and rolling daily archive editions."""
    origin = PUBLIC_SITE_URL
    daily_editions = select_daily_sitemap_editions(editions, window_days=window_days)
    latest_date = daily_editions[0][1] if daily_editions else None

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<urlset xmlns="{SITEMAP_NAMESPACE}">',
    ]
    for url in (
        origin,
        f"{origin}archive/",
        f"{origin}publication-history/",
    ):
        lines.append("  <url>")
        lines.append(f"    <loc>{xml_escape(url)}</loc>")
        if latest_date is not None:
            lines.append(f"    <lastmod>{xml_escape(latest_date)}</lastmod>")
        lines.append("    <changefreq>daily</changefreq>")
        lines.append("  </url>")

    for slug, utc_date in daily_editions:
        archive_url = f"{origin}archive/{slug}/"
        lines.append("  <url>")
        lines.append(f"    <loc>{xml_escape(archive_url)}</loc>")
        lines.append(f"    <lastmod>{xml_escape(utc_date)}</lastmod>")
        lines.append("  </url>")

    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def robots_txt() -> str:
    """Build deterministic robots.txt advertising the canonical sitemap URL."""
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "\n"
        f"Sitemap: {PUBLIC_SITE_URL}sitemap.xml\n"
    )


def eligible_plan(markdown: str, manifest: object):
    """The review-map gate: a v5, v6 or v7 plan that exactly reproduces this report's body."""
    if not isinstance(manifest, dict) or manifest.get("report_contract_version") not in {5, 6, 7}:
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
    """Project only a v5, v6 or v7 plan that exactly reproduces this report's body."""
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
const {origins, firstIndex, reports} = JSON.parse(fs.readFileSync(0, 'utf8'));
const rendered = reports.map(({markdown, reviewMap}, index) => {
  // A fresh context per report keeps each rendering isolated, exactly as if
  // it ran in its own process; only the compiled script is shared.
  const context = { window: {} };
  vm.createContext(context);
  try {
    renderer.runInContext(context);
    return context.window.GRCInsightRenderer.renderReportDocument(markdown, reviewMap, origins);
  } catch (error) {
    error.message = `report ${firstIndex + index}: ${error.message}`;
    throw error;
  }
});
process.stdout.write(JSON.stringify(rendered));
"""


# Node keeps the contexts of a whole batch in memory, so a cold build of the full
# archive renders in several processes instead of holding every report at once.
RENDER_BATCH_SIZE = 100


def _render_batch(
    origins: object,
    reports: Sequence[tuple[str, object]],
    review_maps: Sequence[list[dict[str, str]]],
    first_index: int,
) -> list[str]:
    result = subprocess.run(
        ["node", "-e", RENDER_BATCH_SCRIPT, str(RENDERER_JS)],
        input=json.dumps({
            "origins": origins,
            "firstIndex": first_index,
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


def render_reports(
    reports: list[tuple[str, object]],
    review_maps: list[list[dict[str, str]]] | None = None,
) -> list[str]:
    """Render (markdown, manifest) pairs in order, one Node process per batch.

    ``review_maps`` lets a caller that already gated each plan pass the rows
    instead of loading and validating every plan a second time.
    """
    if not reports:
        return []
    if review_maps is None:
        review_maps = [review_map_rows(markdown, manifest) for markdown, manifest in reports]
    origins = presentation_origins()
    rendered: list[str] = []
    for start in range(0, len(reports), RENDER_BATCH_SIZE):
        end = start + RENDER_BATCH_SIZE
        rendered += _render_batch(origins, reports[start:end], review_maps[start:end], start)
    return rendered


def render_report(markdown: str, manifest: object = None) -> str:
    return render_reports([(markdown, manifest)])[0]


def _review_map_controls_html(report_html: str) -> str:
    """Pre-render the interactive review-map filter bar matching renderer.js."""
    marker = '<nav class="review-map" aria-label="Review map">'
    if marker not in report_html or 'data-review-map-filter="true"' in report_html:
        return report_html
    table_match = re.search(
        r'<table class="findings-table">.*?<tbody>(.*?)</tbody></table>',
        report_html,
        re.DOTALL,
    )
    if table_match is None:
        return report_html
    row_bodies = re.findall(r"<tr\b[^>]*>(.*?)</tr>", table_match.group(1), re.DOTALL)
    if not row_bodies:
        return report_html
    controls: list[str] = []
    seen: set[str] = set()
    for row_body in row_bodies:
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row_body, re.DOTALL)
        if len(cells) >= 3:
            control = unescape(re.sub(r"<[^>]+>", "", cells[2])).strip()
            if control and control not in seen:
                seen.add(control)
                controls.append(control)
    control_options = '<option value="">All control areas</option>' + "".join(
        f'<option value="{escape(control, quote=True)}">{escape(control)}</option>'
        for control in controls
    )
    priority_options = '<option value="">All priorities</option>' + "".join(
        f'<option value="{level}">{level}</option>' for level in ("High", "Medium", "Low")
    )
    count = len(row_bodies)
    noun = "finding" if count == 1 else "findings"
    controls_html = (
        '<section class="archive-controls" aria-label="Filter review map" '
        'data-review-map-filter="true">'
        '<div class="archive-controls-grid">'
        '<div class="archive-field"><label for="review-map-control">Control area</label>'
        f'<select id="review-map-control">{control_options}</select></div>'
        '<div class="archive-field"><label for="review-map-priority">Inferred priority</label>'
        f'<select id="review-map-priority">{priority_options}</select></div>'
        '<button type="button" id="review-map-reset" class="archive-reset" '
        'aria-label="Show all findings" data-active="false">All</button>'
        "</div>"
        '<p id="review-map-status" class="archive-filter-status" role="status" '
        f'aria-live="polite">Showing {count} of {count} {noun}</p>'
        '<p id="review-map-empty" class="archive-filter-empty" hidden>'
        "No findings in this report match the selected control and priority filter.</p>"
        "</section>"
    )
    return report_html.replace(marker, marker + controls_html, 1)


_MODEL_META_PATTERN = re.compile(
    r'<div class="report-meta-item">(<dt>(?:Authoring model|Requested route|Model)</dt><dd>)'
)
_CARD_SECTION_PATTERN = re.compile(
    r'(<section\b[^>]*\bclass="[^"]*\bcard\b[^"]*"[^>]*>)\s*'
    r'(<h2(?:\s+id="([^"]*)")?[^>]*>(.*?)</h2>)',
    re.DOTALL,
)
_FINDING_HEADING_PATTERN = re.compile(
    r'<h3\b[^>]*\bid="finding-(\d+)"[^>]*>(.*?)</h3>',
    re.DOTALL,
)
_TOC_NAV_PATTERN = re.compile(r'<nav\b[^>]*\bid="toc"[^>]*>.*?</nav>', re.DOTALL)
_ECHO_TITLE_PATTERN = re.compile(
    r"^GRC Intelligence Report(?:\s*-\s*\d{4}-\d{2}-\d{2})?$",
    re.IGNORECASE,
)


def glance_priority_bar_html(high: int, medium: int, low: int) -> str:
    """Render a sharp-edged proportional priority breakdown micro-bar inside .glance."""
    if high < 0 or medium < 0 or low < 0:
        return ""
    total = high + medium + low
    if total <= 0:
        return ""
    levels = (
        ("high", "High", high),
        ("medium", "Medium", medium),
        ("low", "Low", low),
    )
    active = [(slug, label, count) for slug, label, count in levels if count > 0]
    segments: list[str] = []
    legend_parts: list[str] = []
    remaining = 100.0
    for index, (slug, label, count) in enumerate(active):
        if index == len(active) - 1:
            pct = round(remaining, 2)
        else:
            pct = round((count / total) * 100.0, 2)
            remaining = max(0.0, remaining - pct)
        segments.append(
            f'<span class="glance-bar-segment priority-{slug}" '
            f'style="width: {pct:g}%" '
            f'title="{label}: {count} of {total}"></span>'
        )
        legend_parts.append(
            f'<span class="glance-legend-item priority-{slug}">'
            f'<span class="glance-swatch" aria-hidden="true"></span>'
            f"{count} {label.lower()}</span>"
        )
    summary_text = ", ".join(f"{count} {label.lower()}" for _slug, label, count in active)
    aria_label = f"Inferred priority breakdown across {total} findings: {summary_text}"
    return (
        '<div class="glance-breakdown">'
        '<dt class="glance-label">Priority mix</dt>'
        '<dd class="glance-breakdown-body">'
        f'<div class="glance-bar" role="img" aria-label="{escape(aria_label, quote=True)}">'
        f'{"".join(segments)}</div>'
        f'<div class="glance-legend">{"".join(legend_parts)}</div>'
        "</dd></div>"
    )


def _enhance_glance_html(report_html: str) -> str:
    """Append the proportional priority breakdown micro-bar inside .glance."""
    if 'class="glance"' not in report_html or 'class="glance-breakdown"' in report_html:
        return report_html
    table_match = re.search(
        r'<table class="findings-table">.*?<tbody>(.*?)</tbody></table>',
        report_html,
        re.DOTALL,
    )
    if table_match is None:
        return report_html
    counts = {"high": 0, "medium": 0, "low": 0}
    for level in re.findall(
        r'<tr\b[^>]*class="[^"]*\bpriority-(high|medium|low)\b',
        table_match.group(1),
    ):
        counts[level] += 1
    bar_html = glance_priority_bar_html(
        counts["high"], counts["medium"], counts["low"]
    )
    if not bar_html:
        return report_html
    return re.sub(
        r'(<dl class="glance"[^>]*>.*?)(</dl>)',
        lambda match: f"{match.group(1)}{bar_html}{match.group(2)}",
        report_html,
        count=1,
        flags=re.DOTALL,
    )


def _mark_model_route_meta_html(report_html: str) -> str:
    """Tag model/route provenance items so raw identifiers render in muted monospace."""
    return _MODEL_META_PATTERN.sub(
        r'<div class="report-meta-item report-meta-model">\1',
        report_html,
    )


def _slugify_heading(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s-]", "", text.strip().lower())
    return re.sub(r"\s+", "-", cleaned) or "section"


def _prerender_toc_and_anchors(report_html: str) -> tuple[str, str]:
    """Ensure every rendered report card has a stable anchor and build a static nested #toc."""
    used_ids: set[str] = set(re.findall(r'\bid="([^"]+)"', report_html))
    sections: list[tuple[str, str, bool]] = []

    def attach_section_id(match: re.Match[str]) -> str:
        section_tag, heading_html, heading_id, raw_heading = match.groups()
        heading_text = unescape(re.sub(r"<[^>]+>", "", raw_heading)).strip()
        is_evidence = (
            "evidence-section" in section_tag
            or heading_text == "Evidence and Decisions"
        )
        section_id_match = re.search(r'\bid="([^"]+)"', section_tag)
        if heading_id:
            target_id = heading_id
            updated_section = section_tag
        elif section_id_match:
            target_id = section_id_match.group(1)
            updated_section = section_tag
        else:
            base = _slugify_heading(heading_text)
            target_id = base
            suffix = 2
            while target_id in used_ids:
                target_id = f"{base}-{suffix}"
                suffix += 1
            used_ids.add(target_id)
            updated_section = f'{section_tag[:-1]} id="{escape(target_id, quote=True)}">'
        sections.append((target_id, heading_text, is_evidence))
        return f"{updated_section}{heading_html}"

    anchored_html = _CARD_SECTION_PATTERN.sub(attach_section_id, report_html)
    if not sections:
        return anchored_html, '<nav id="toc"></nav>'

    findings = [
        (int(number), unescape(re.sub(r"<[^>]+>", "", raw_title)).strip())
        for number, raw_title in _FINDING_HEADING_PATTERN.findall(anchored_html)
    ]
    evidence_idx = next(
        (idx for idx, (_tid, _title, is_ev) in enumerate(sections) if is_ev),
        -1,
    )

    items_html: list[str] = []
    for index, (target_id, heading_text, _is_evidence) in enumerate(sections, start=1):
        nested_html = ""
        if findings and index - 1 == evidence_idx:
            finding_links = "".join(
                f'<li><a class="toc-finding-link" href="#finding-{num}">'
                f'<span class="toc-finding-num">{num:02d}</span>'
                f'<span class="toc-finding-label">{escape(title)}</span>'
                "</a></li>"
                for num, title in findings
            )
            nested_html = f'<ol class="toc-findings">{finding_links}</ol>'
        item_class = "toc-item has-children" if nested_html else "toc-item"
        items_html.append(
            f'<li class="{item_class}">'
            f'<a class="toc-section-link" href="#{escape(target_id, quote=True)}">'
            f'<span class="toc-num">{index:02d}</span>'
            f'<span class="toc-label">{escape(heading_text)}</span>'
            f"</a>{nested_html}</li>"
        )

    toc_html = (
        '<nav id="toc" data-prerendered="true" aria-label="Report contents">'
        f'<ol class="toc-list">{"".join(items_html)}</ol>'
        "</nav>"
    )
    return anchored_html, toc_html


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
    report_html = _review_map_controls_html(report_html)
    report_html = _enhance_glance_html(report_html)
    report_html = _mark_model_route_meta_html(report_html)
    report_html, after_report = with_earlier_coverage(report_html, history_html)
    has_toc = _TOC_NAV_PATTERN.search(template) is not None
    toc_html = ""
    if has_toc:
        report_html, toc_html = _prerender_toc_and_anchors(report_html)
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
    if has_toc:
        built = _TOC_NAV_PATTERN.sub(lambda _match: toc_html, built, count=1)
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
    return with_root_theme_chrome(
        with_root_footer_links(with_root_json_ld(with_root_alternate_links(built)))
    )


def _serialize_json_ld(payload: dict[str, object]) -> str:
    return (
        json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _root_json_ld() -> str:
    payload: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "GRCInsight",
        "url": PUBLIC_SITE_URL,
        "description": PUBLIC_DESCRIPTION,
        "author": CANONICAL_AUTHOR,
        "publisher": {
            "@type": "Organization",
            "name": "Rico Manifesto",
            "url": "https://ricomanifesto.com/",
        },
        "sameAs": "https://github.com/ricomanifesto/GRCInsight",
    }
    return _serialize_json_ld(payload)


def with_root_json_ld(html: str) -> str:
    """Ensure root index.html exposes the canonical JSON-LD identity payload."""
    pattern = re.compile(
        r'(<script type="application/ld\+json">)(.*?)(</script>)',
        re.DOTALL,
    )
    if pattern.search(html):
        return pattern.sub(
            lambda m: f"{m.group(1)}{_root_json_ld()}{m.group(3)}",
            html,
            count=1,
        )
    return html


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


def page_styles_html(static_path: str) -> str:
    """The shared stylesheet inside the page, so text does not wait for a second download.

    Dated reports still link the file. The prefetch keeps it ready for them.
    """
    css = read_text(STYLE_CSS)
    # Relative addresses would resolve against the page instead of static/.
    if "</" in css or re.search(r"url\(|@import|image-set\(", css, re.IGNORECASE):
        fail("style.css has text that cannot be placed inside a page")
    return (
        f"<style>\n{css.rstrip()}\n    </style>\n"
        f'    <link rel="prefetch" href="{static_path}style.css" as="style">'
    )


def with_root_styles(html: str) -> str:
    """Refresh the styles in the home page, which is its own template."""
    built, count = re.subn(
        r'(?:<style>(?:(?!</style>).)*</style>\s*)?'
        r'<link rel="(?:stylesheet|prefetch)" href="static/style\.css"[^>]*>',
        lambda _match: page_styles_html("static/"),
        html,
        count=1,
        flags=re.DOTALL,
    )
    head = built.partition("</head>")[0]
    if count != 1 or head.count("<style") != 1 or 'rel="stylesheet"' in head:
        fail("index.html must carry the shared styles exactly once")
    return built


def with_root_theme_chrome(html: str) -> str:
    """Ensure root index.html exposes color-scheme, theme-color, and the saved-theme script."""
    if html.count("</head>") == 1:
        for meta_name in ("color-scheme", "theme-color"):
            html = re.sub(
                rf'[ \t]*<meta\b[^>]*\bname="{meta_name}"[^>]*>[ \t]*\n?',
                "",
                html,
            )
        style_anchor = re.compile(r"([ \t]*<style>)")
        if style_anchor.search(html):
            html = style_anchor.sub(lambda m: f"{THEME_META_TAGS}{m.group(1)}", html, count=1)
        else:
            html = re.sub(r"[ \t]*</head>", f"{THEME_META_TAGS}  </head>", html, count=1)
    saved_theme_pattern = re.compile(
        r"<script\b[^>]*\bdata-saved-theme\b[^>]*>.*?</script>",
        re.DOTALL,
    )
    if saved_theme_pattern.search(html):
        html = saved_theme_pattern.sub(lambda _m: SAVED_THEME_SCRIPT, html, count=1)
    elif "<body>" in html:
        html = html.replace("<body>", f"<body>\n    {SAVED_THEME_SCRIPT}", 1)
    return html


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
            f"- Control catalog: {control_names} (mapped to ISO/IEC 27001:2022 Annex A, "
            "NIST CSF 2.0, ISO/IEC 42001:2023, NIST AI RMF 1.0, OWASP Top 10 for LLM and "
            "Agentic Applications, and MITRE ATLAS reference controls as review aids, not "
            "compliance determinations)."
        ),
        (
            "- Grounding contract: New reports use report_plan contract v7 with verbatim "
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
        f"- [30-Day Control-Area Trends (JSON)]({origin}control-trends.json): Schema v1 deterministic 30-day control-area source velocity, prior-window comparison, and UTC coverage gaps across comparable v5/v6/v7 reports.",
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
        f"- [SentryInsight Threat Trends (JSON)]({insight_origin}reports/trends.json): 30-day vulnerability and exploitation trend metrics from SentryInsight.",
        (
            f"- [Security & GRC Notes]({NEWSLETTER_URL}): Email briefings combining active "
            "exploitation, governance shifts, and security radar."
        ),
        (
            f"- [Security & GRC Notes LLM Context Index]({NEWSLETTER_URL}llms.txt): "
            "Machine-readable context index for Security & GRC Notes."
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


def _site_identity_fields() -> dict[str, object]:
    return {
        "isPartOf": {
            "@type": "WebSite",
            "name": "GRCInsight",
            "url": PUBLIC_SITE_URL,
        },
        "author": CANONICAL_AUTHOR,
        "publisher": {
            "@type": "Organization",
            "name": "Rico Manifesto",
            "url": "https://ricomanifesto.com/",
        },
        "sameAs": ["https://github.com/ricomanifesto/GRCInsight"],
    }


def _social_meta_tags_html(
    *,
    og_type: str,
    title: str,
    description: str,
    canonical_url: str,
    image_url: str | None = None,
) -> str:
    resolved_image_url = (
        f"{PUBLIC_SITE_URL}static/social-preview.png" if image_url is None else image_url
    )
    escaped_title = escape(title, quote=True)
    escaped_description = escape(description, quote=True)
    escaped_url = escape(canonical_url, quote=True)
    escaped_image = escape(resolved_image_url, quote=True)
    return (
        f'    <meta property="og:type" content="{escape(og_type, quote=True)}">\n'
        '    <meta property="og:site_name" content="GRCInsight">\n'
        f'    <meta property="og:title" content="{escaped_title}">\n'
        f'    <meta property="og:description" content="{escaped_description}">\n'
        f'    <meta property="og:url" content="{escaped_url}">\n'
        f'    <meta property="og:image" content="{escaped_image}">\n'
        '    <meta name="twitter:card" content="summary_large_image">\n'
        f'    <meta name="twitter:title" content="{escaped_title}">\n'
        f'    <meta name="twitter:description" content="{escaped_description}">\n'
        f'    <meta name="twitter:image" content="{escaped_image}">\n'
    )


def _archive_detail_json_ld(
    *,
    page_title: str,
    description: str,
    canonical_url: str,
    generated: datetime,
) -> str:
    date_published = (
        generated.astimezone(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    payload: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": page_title,
        "name": page_title,
        "description": description,
        "url": canonical_url,
        "datePublished": date_published,
        **_site_identity_fields(),
    }
    return _serialize_json_ld(payload)


def archive_detail_html(
    markdown: str,
    manifest: object = None,
    report_html: str | None = None,
    *,
    report_key: str | None = None,
) -> str:
    fields = report_fields(markdown)
    title = fields.get("title", "GRC Intelligence Report")
    generated_raw = fields.get("generated", "")
    generated = parse_generated(generated_raw)
    slug = report_key if report_key is not None else archive_slug(generated)
    if parse_archive_slug(slug) is None:
        fail(f"invalid archive slug: {slug}")
    if report_html is None:
        report_html = render_report(markdown, manifest)
    page_title = archive_detail_title(title, generated)
    page_description = archive_detail_description(generated)
    canonical_url = f"{PUBLIC_SITE_URL}archive/{slug}/"
    social_meta_html = _social_meta_tags_html(
        og_type="article",
        title=page_title,
        description=page_description,
        canonical_url=canonical_url,
    )
    json_ld = _archive_detail_json_ld(
        page_title=page_title,
        description=page_description,
        canonical_url=canonical_url,
        generated=generated,
    )
    html = f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{escape(page_title)}</title>
    <meta name="description" content="{escape(page_description, quote=True)}">
    <link rel="canonical" href="{escape(canonical_url, quote=True)}">
    <link rel="alternate" type="text/markdown" href="report.md" title="Markdown Twin">
    <link rel="alternate" type="text/plain" href="/llms.txt" title="LLM Context Index">
{social_meta_html}    <script type="application/ld+json">{json_ld}</script>
{THEME_META_TAGS}    <link rel="stylesheet" href="../../static/style.css">
  </head>
  <body>
    {SAVED_THEME_SCRIPT}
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


class ArchiveReportEntry(NamedTuple):
    report_key: str
    title: str
    generated_at: str
    label: str
    controls: tuple[str, ...] = ()
    search_text: str = ""
    finding_count: int = 0
    high_priority_count: int = 0
    lead_headline: str = ""


def _normalize_search_text(parts: Sequence[str]) -> str:
    seen: set[str] = set()
    tokens: list[str] = []
    for part in parts:
        for token in part.lower().split():
            if token not in seen:
                seen.add(token)
                tokens.append(token)
    return " ".join(tokens)


def _extract_source_host(url: str) -> str:
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return ""
    if parsed.scheme.lower() not in {"http", "https"}:
        return ""
    return (parsed.hostname or "").lower()


def archive_report_entry(
    report_key: str,
    title: str,
    generated_at: str,
    label: str,
    markdown: str = "",
    manifest: object = None,
    plan: object = None,
) -> ArchiveReportEntry:
    """Deterministically extract archive filter metadata from control findings and cited sources."""
    control_ids: set[str] = set()
    focus_terms: list[str] = []
    cited_source_ids: set[int] = set()
    finding_count = 0
    high_priority_count = 0
    lead_headline = ""
    sources = (
        manifest["sources"]
        if isinstance(manifest, dict) and isinstance(manifest.get("sources"), list)
        else []
    )

    if plan is not None:
        groups = report_finding_groups(plan)
        finding_count = len(groups)
        high_priority_count = sum(1 for group in groups if group[0].priority == "high")
        if groups:
            lead_headline = (groups[0][0].headline or groups[0][0].focus).strip()
        for row in plan.control_implications:
            if row.control_id not in CONTROLS:
                continue
            control_ids.add(row.control_id)
            if row.focus:
                focus_terms.append(row.focus)
            if row.headline:
                focus_terms.append(row.headline)
            for source_id in row.source_ids:
                if type(source_id) is int and 1 <= source_id <= len(sources):
                    cited_source_ids.add(source_id)
    elif isinstance(manifest, dict) and isinstance(manifest.get("report_plan"), dict):
        raw_controls = manifest["report_plan"].get("control_implications")
        if isinstance(raw_controls, list):
            valid_rows: list[dict[str, object]] = []
            for row in raw_controls:
                if not isinstance(row, dict):
                    continue
                control_id = row.get("control_id")
                if not isinstance(control_id, str) or control_id not in CONTROLS:
                    continue
                valid_rows.append(row)
                control_ids.add(control_id)
                for field_name in ("focus", "headline"):
                    value = row.get(field_name)
                    if isinstance(value, str) and value.strip():
                        focus_terms.append(value.strip())
                for source_id in row.get("source_ids") or []:
                    if type(source_id) is int and 1 <= source_id <= len(sources):
                        cited_source_ids.add(source_id)
            finding_count = len(valid_rows)
            high_priority_count = sum(
                1 for row in valid_rows if row.get("priority") == "high"
            )
            priority_rank = {"high": 0, "medium": 1, "low": 2}
            ordered_rows = sorted(
                valid_rows,
                key=lambda row: priority_rank.get(str(row.get("priority", "")), 3),
            )
            for row in ordered_rows:
                candidate = (
                    str(row.get("headline") or "").strip()
                    or str(row.get("focus") or "").strip()
                )
                if candidate:
                    lead_headline = candidate
                    break
    elif markdown and sources:
        cited_source_ids = _extract_legacy_cited_source_ids(markdown, sources)

    sorted_controls = tuple(sorted(control_ids))
    source_terms: list[str] = []
    for source_id in sorted(cited_source_ids):
        source = sources[source_id - 1]
        if not isinstance(source, dict):
            continue
        source_title = source.get("title")
        if isinstance(source_title, str) and source_title.strip():
            source_terms.append(source_title.strip())
        source_url = source.get("url")
        if isinstance(source_url, str):
            source_host = _extract_source_host(source_url)
            if source_host:
                source_terms.append(source_host)

    search_parts = [
        report_key,
        generated_at[:10],
        title,
        label,
        *sorted_controls,
        *(CONTROLS[cid][0] for cid in sorted_controls),
        *focus_terms,
        *source_terms,
    ]
    return ArchiveReportEntry(
        report_key=report_key,
        title=title,
        generated_at=generated_at,
        label=label,
        controls=sorted_controls,
        search_text=_normalize_search_text(search_parts),
        finding_count=finding_count,
        high_priority_count=high_priority_count,
        lead_headline=lead_headline,
    )


def _coerce_archive_entry(
    entry: tuple[str, str, str, str] | ArchiveReportEntry,
) -> ArchiveReportEntry:
    if isinstance(entry, ArchiveReportEntry):
        controls = tuple(sorted({cid for cid in entry.controls if cid in CONTROLS}))
        search_text = entry.search_text or _normalize_search_text(
            [
                entry.report_key,
                entry.generated_at[:10],
                entry.title,
                entry.label,
                *controls,
                *(CONTROLS[cid][0] for cid in controls),
            ]
        )
        return ArchiveReportEntry(
            entry.report_key,
            entry.title,
            entry.generated_at,
            entry.label,
            controls,
            search_text,
            entry.finding_count,
            entry.high_priority_count,
            entry.lead_headline,
        )
    report_key, title, generated_at, label = entry
    return ArchiveReportEntry(
        report_key=report_key,
        title=title,
        generated_at=generated_at,
        label=label,
        controls=(),
        search_text=_normalize_search_text([report_key, generated_at[:10], title, label]),
    )


def _archive_row_summary(entry: ArchiveReportEntry) -> str:
    if entry.lead_headline:
        return entry.lead_headline
    cleaned_title = entry.title.strip()
    if cleaned_title and not _ECHO_TITLE_PATTERN.fullmatch(cleaned_title):
        return cleaned_title
    if entry.finding_count > 0:
        noun = "finding" if entry.finding_count == 1 else "findings"
        return f"{entry.finding_count} compliance {noun}"
    return "Archived compliance briefing"


def _archive_row_counts_html(entry: ArchiveReportEntry) -> str:
    if entry.finding_count <= 0:
        return ""
    noun = "finding" if entry.finding_count == 1 else "findings"
    parts = [f"{entry.finding_count} {noun}"]
    if entry.high_priority_count > 0:
        parts.append(f"{entry.high_priority_count} high")
    sep = ' <span class="archive-meta-sep" aria-hidden="true">&middot;</span> '
    return f'<span class="archive-item-counts">{sep.join(parts)}</span>'


def _secondary_page_json_ld(
    *,
    schema_type: str,
    name: str,
    description: str,
    canonical_url: str,
) -> str:
    payload: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": schema_type,
        "name": name,
        "description": description,
        "url": canonical_url,
        **_site_identity_fields(),
    }
    return _serialize_json_ld(payload)


def _secondary_page_html(
    *,
    page_title: str,
    description: str,
    canonical_path: str,
    schema_type: str,
    heading: str,
    subtitle: str,
    nav_links_html: str,
    main_class: str,
    main_body: str,
    footer_label: str,
    extra_head_html: str = "",
) -> str:
    canonical_url = f"{PUBLIC_SITE_URL}{canonical_path}"
    social_meta_html = _social_meta_tags_html(
        og_type="website",
        title=page_title,
        description=description,
        canonical_url=canonical_url,
    )
    json_ld = _secondary_page_json_ld(
        schema_type=schema_type,
        name=page_title,
        description=description,
        canonical_url=canonical_url,
    )
    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{escape(page_title)}</title>
    <meta name="description" content="{escape(description, quote=True)}">
    <link rel="canonical" href="{escape(canonical_url, quote=True)}">
{extra_head_html}{social_meta_html}    <script type="application/ld+json">{json_ld}</script>
    <link rel="icon" href="../static/favicon.ico" sizes="48x48">
    <link rel="icon" type="image/svg+xml" href="../static/icon.svg">
    <link rel="apple-touch-icon" href="../static/apple-touch-icon.png">
{THEME_META_TAGS}    {page_styles_html("../static/")}
  </head>
  <body>
    {SAVED_THEME_SCRIPT}
    <header class="app-header">
      <div class="container">
        <div class="brand-line">
          <span class="brand-kicker">GRCInsight</span>
          <span class="brand-note">Briefing for compliance, risk and audit leaders</span>
        </div>
        <h1 class="title">{heading}</h1>
        <p class="subtitle">{subtitle}</p>
        <nav class="header-links" aria-label="Report resources">{nav_links_html}</nav>
        <button id="themeToggle" class="theme-toggle" aria-label="Switch to dark theme" title="Switch to dark theme">Dark mode</button>
      </div>
    </header>
    <main class="container {main_class}">
{main_body}    </main>
    <footer class="app-footer"><div class="container"><span>{footer_label} · A Rico Manifesto project by <a href="https://ricomanifesto.com/">Michael Rico</a>.</span>{portfolio_footer_links_html()}</div></footer>
    <script src="../static/app.js"></script>
  </body>
</html>
"""


def archive_index_html(
    reports: Sequence[tuple[str, str, str, str] | ArchiveReportEntry],
    history_html: str = "",
) -> str:
    entries = [_coerce_archive_entry(item) for item in reports]
    present_controls = sorted(
        {cid for entry in entries for cid in entry.controls},
        key=lambda cid: (CONTROLS[cid][0].lower(), cid),
    )
    control_options = "\n".join(
        [
            '            <option value="">All control areas</option>',
            *(
                f'            <option value="{escape(cid, quote=True)}">{escape(CONTROLS[cid][0])}</option>'
                for cid in present_controls
            ),
        ]
    )
    rendered_items: list[str] = []
    meta_sep = ' <span class="archive-meta-sep" aria-hidden="true">&middot;</span> '
    for entry in entries:
        edition_dt = parse_generated(entry.generated_at)
        edition_date = edition_dt.strftime("%Y-%m-%d")
        edition_time = edition_dt.strftime("%H:%M UTC")
        summary_text = _archive_row_summary(entry)
        counts_html = _archive_row_counts_html(entry)
        controls_html = ""
        if entry.controls:
            control_spans = meta_sep.join(
                f'<span class="archive-control-chip">{escape(CONTROLS[cid][0])}</span>'
                for cid in entry.controls
            )
            controls_html = (
                f'<div class="archive-item-controls" aria-label="Control areas">'
                f"{control_spans}</div>"
            )
        rendered_items.append(
            f'<li class="archive-row" data-report-key="{escape(entry.report_key, quote=True)}" '
            f'data-controls="{escape(",".join(entry.controls), quote=True)}" '
            f'data-search="{escape(entry.search_text, quote=True)}">'
            f'<a class="archive-row-link" href="{escape(entry.report_key, quote=True)}/">'
            f'<time class="archive-row-date" datetime="{escape(entry.generated_at, quote=True)}" '
            f'title="{escape(entry.label, quote=True)}">'
            f'<span class="archive-date-day">{edition_date}</span>'
            f'<span class="archive-date-time">{edition_time}</span>'
            f"</time>"
            f'<span class="archive-row-summary">{escape(summary_text)}</span>'
            f"{counts_html}"
            f"</a>{controls_html}</li>"
        )
    items = "\n".join(rendered_items)
    if not items:
        items = "<li>No archived reports are available yet.</li>"
    historical_note = ""
    if any(
        parse_generated(entry.generated_at) < DATED_DIGEST_HANDOFF_BOUNDARY
        for entry in entries
    ):
        historical_note = f"      {historical_context_note()}\n"
    total_reports = len(entries)
    controls_html = f"""      <section class="archive-controls" aria-label="Filter archived reports">
        <div class="archive-controls-grid">
          <div class="archive-field">
            <label for="archive-search">Search reports</label>
            <input id="archive-search" type="search" name="q" placeholder="Filter by date, control, finding, or source" autocomplete="off">
          </div>
          <div class="archive-field">
            <label for="archive-control">Control area</label>
            <select id="archive-control" name="control">
{control_options}
            </select>
          </div>
          <div class="archive-field archive-field-action">
            <button id="archive-filter-reset" type="button" class="archive-reset">Reset filters</button>
          </div>
        </div>
        <p id="archive-filter-status" class="archive-filter-status" role="status" aria-live="polite">Showing {total_reports} of {total_reports} archived reports.</p>
        <p id="archive-filter-empty" class="archive-filter-empty" hidden>No archived reports match your active filters. Select Reset filters to show every archived report.</p>
      </section>
"""
    main_body = (
        "      <p>History begins August 13, 2026. A report is added only after the model-backed publication gate succeeds.</p>\n"
        f"{historical_note}{history_html}{controls_html}"
        f'      <ol class="archive-list">{items}</ol>\n'
    )
    return _secondary_page_html(
        page_title="Report Archive | GRCInsight",
        description="Dated, model-backed GRCInsight intelligence reports.",
        canonical_path="archive/",
        schema_type="CollectionPage",
        heading="Report Archive",
        subtitle="Dated model-backed reports preserved at publication.",
        nav_links_html='<a href="../">Latest report</a><a href="../publication-history/">Publication history</a>',
        main_class="archive-shell",
        main_body=main_body,
        footer_label="GRCInsight report archive",
        extra_head_html='    <link rel="alternate" type="application/json" href="/control-trends.json" title="30-Day Control-Area Trends (JSON)">\n',
    )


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
    main_body = (
        f'      <p>This bounded journal begins <time datetime="{escape(history_started_raw, quote=True)}">{escape(display_timestamp(history_started))}</time> and retains the newest {history["max_entries"]} terminal outcomes. Earlier outcomes were not reconstructed. {escape(schedule_clause(history))}</p>\n'
        f'      <ol class="publication-history-list">{"".join(items)}</ol>\n'
    )
    return _secondary_page_html(
        page_title="Publication History | GRCInsight",
        description="Recent GRCInsight report publication and retention outcomes.",
        canonical_path="publication-history/",
        schema_type="WebPage",
        heading="Publication History",
        subtitle="Recent report publication and retention outcomes.",
        nav_links_html='<a href="../">Latest report</a><a href="../archive/">Report archive</a><a href="../publication-history.json">Machine-readable history</a>',
        main_class="publication-history-shell",
        main_body=main_body,
        footer_label="GRCInsight publication history",
    )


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
        _hash_part(hasher, "report_plan_types.py", REPORT_PLAN_TYPES_PY.read_bytes())
        _hash_part(hasher, "site_cache.py", SITE_CACHE_PY.read_bytes())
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


def _build_cached_report(
    plan,
    manifest: object,
    report_html: str,
    *,
    archive_controls: tuple[str, ...] = (),
    archive_search_text: str = "",
    archive_finding_count: int = 0,
    archive_high_priority_count: int = 0,
    archive_lead_headline: str = "",
) -> CachedReport:
    if plan is None:
        return CachedReport(
            report_html=report_html,
            comparable=False,
            findings=(),
            anchors=frozenset(),
            exclusion_reason=source_history.exclusion_reason(manifest),
            regulatory_rows=0,
            archive_controls=archive_controls,
            archive_search_text=archive_search_text,
            archive_finding_count=archive_finding_count,
            archive_high_priority_count=archive_high_priority_count,
            archive_lead_headline=archive_lead_headline,
        )
    findings = source_history.findings_from_plan(report_finding_groups(plan), manifest["sources"])
    anchors = frozenset(
        finding.number for finding in findings if f'id="finding-{finding.number}"' in report_html
    )
    return CachedReport(
        report_html=report_html,
        comparable=True,
        findings=findings,
        anchors=anchors,
        exclusion_reason=None,
        regulatory_rows=len(plan.regulatory_changes),
        archive_controls=archive_controls,
        archive_search_text=archive_search_text,
        archive_finding_count=archive_finding_count,
        archive_high_priority_count=archive_high_priority_count,
        archive_lead_headline=archive_lead_headline,
    )


def _history_corpus_from_entries(
    markdown: str,
    current_entry: CachedReport,
    archived: list,
    archived_entries: list[CachedReport],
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


def control_trends_json(
    anchor: datetime,
    reports: Sequence[source_history.Report],
    excluded: Sequence[source_history.Excluded],
) -> str:
    payload = source_history.control_trends_payload(anchor, reports, excluded)
    return json.dumps(payload, indent=2) + "\n"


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
        cached_entries, cache_loaded_cleanly = load_build_cache(resolved_cache_path)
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

    current_fields = report_fields(markdown)
    current_generated = parse_generated(current_fields.get("generated", ""))
    current_meta = (
        archive_slug(current_generated),
        current_fields.get("title", "GRC Intelligence Report"),
        current_generated.isoformat().replace("+00:00", "Z"),
        display_timestamp(current_generated),
    )
    all_specs: list[
        tuple[str, str, bytes, str | None, tuple[str, str, str, str]]
    ] = [
        (
            markdown,
            current_manifest_state,
            current_manifest_bytes,
            current_cache_key,
            current_meta,
        )
    ] + [
        (
            archived_markdown,
            manifest_state,
            manifest_bytes,
            entry_key,
            (
                report_md.parent.name,
                fields.get("title", "GRC Intelligence Report"),
                generated.isoformat().replace("+00:00", "Z"),
                display_timestamp(generated),
            ),
        )
        for report_md, archived_markdown, manifest_state, manifest_bytes, fields, generated, entry_key in archived
    ]

    miss_index_by_key: dict[str, int] = {}
    misses: list[tuple[str, object, str | None, tuple[str, str, str, str]]] = []
    slot_resolution: list[tuple[str, CachedReport | int]] = []
    had_cache_miss = False

    for md_text, manifest_state, manifest_bytes, entry_key, entry_meta in all_specs:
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
        misses.append(
            (md_text, _parse_manifest_bytes(manifest_state, manifest_bytes), entry_key, entry_meta)
        )
        slot_resolution.append(("miss", miss_idx))

    # Gate and batch-render only uncached reports; warm runs spawn zero Node processes.
    missed_plans = [eligible_plan(md_text, manifest) for md_text, manifest, _, _ in misses]
    missed_html = (
        render_reports(
            [(md_text, manifest) for md_text, manifest, _, _ in misses],
            [plan_review_rows(plan) for plan in missed_plans],
        )
        if misses
        else []
    )

    history_failed = False
    missed_entries: list[CachedReport] = []
    for (md_text, manifest, _entry_key, entry_meta), plan, html in zip(
        misses, missed_plans, missed_html
    ):
        report_key_meta, title_meta, generated_at_meta, label_meta = entry_meta
        derived_archive = archive_report_entry(
            report_key_meta,
            title_meta,
            generated_at_meta,
            label_meta,
            md_text,
            manifest,
            plan,
        )
        if history_failed:
            missed_entries.append(
                CachedReport(
                    html,
                    False,
                    (),
                    frozenset(),
                    None,
                    0,
                    derived_archive.controls,
                    derived_archive.search_text,
                    derived_archive.finding_count,
                    derived_archive.high_priority_count,
                    derived_archive.lead_headline,
                )
            )
            continue
        try:
            missed_entries.append(
                _build_cached_report(
                    plan,
                    manifest,
                    html,
                    archive_controls=derived_archive.controls,
                    archive_search_text=derived_archive.search_text,
                    archive_finding_count=derived_archive.finding_count,
                    archive_high_priority_count=derived_archive.high_priority_count,
                    archive_lead_headline=derived_archive.lead_headline,
                )
            )
        except Exception as error:  # noqa: BLE001 - optional projection, never a publication gate
            _omitted("source history", error)
            history_failed = True
            missed_entries.append(
                CachedReport(
                    html,
                    False,
                    (),
                    frozenset(),
                    None,
                    0,
                    derived_archive.controls,
                    derived_archive.search_text,
                    derived_archive.finding_count,
                    derived_archive.high_priority_count,
                    derived_archive.lead_headline,
                )
            )

    resolved: list[CachedReport] = [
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
        active_entries: dict[str, CachedReport] = {}
        for (_, _, _, entry_key, _), entry in zip(all_specs, resolved):
            if entry_key is not None:
                active_entries[entry_key] = entry
        if (
            not cache_loaded_cleanly
            or had_cache_miss
            or len(active_entries) != len(cached_entries)
        ):
            save_build_cache(resolved_cache_path, active_entries)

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
        INDEX_HTML: with_root_styles(
            current_index_html(
                template,
                markdown,
                publication_state,
                publication_history,
                report_html=current_entry.report_html,
                history_html=current_history,
            )
        ),
        CURRENT_FINDINGS: current_findings_json(markdown, current_manifest, current_plan),
        PUBLICATION_HISTORY_INDEX: publication_history_html(publication_history),
    }
    reports: list[tuple[str, str, str, str]] = []
    archive_entries: list[ArchiveReportEntry] = []
    for (
        (report_md, archived_markdown, _manifest_state, _manifest_bytes, fields, generated, _),
        entry,
    ) in zip(archived, archived_entries):
        # Markdown and manifests retain publication-era evidence; HTML is a
        # deterministic reader projection shared with the current report.
        report_key = report_md.parent.name
        outputs[report_md.parent / "index.html"] = archive_detail_html(
            archived_markdown,
            report_html=entry.report_html,
            report_key=report_key,
        )
        title = fields.get("title", "GRC Intelligence Report")
        generated_at = generated.isoformat().replace("+00:00", "Z")
        label = display_timestamp(generated)
        reports.append((report_key, title, generated_at, label))

        archive_entries.append(
            ArchiveReportEntry(
                report_key=report_key,
                title=title,
                generated_at=generated_at,
                label=label,
                controls=entry.archive_controls,
                search_text=entry.archive_search_text,
                finding_count=entry.archive_finding_count,
                high_priority_count=entry.archive_high_priority_count,
                lead_headline=entry.archive_lead_headline,
            )
        )
    outputs[ARCHIVE_DIR / "index.html"] = archive_index_html(archive_entries, archive_history)
    control_trends_path = (
        SITE_DIR / "control-trends.json"
        if CONTROL_TRENDS == _DEFAULT_CONTROL_TRENDS and SITE_DIR != _DEFAULT_SITE_DIR
        else CONTROL_TRENDS
    )
    if corpus is not None:
        outputs[control_trends_path] = control_trends_json(
            corpus.anchor, corpus.reports, corpus.excluded
        )
    else:
        anchor = parse_generated(report_fields(markdown).get("generated", ""))
        outputs[control_trends_path] = control_trends_json(anchor, (), ())
    llms_path = (
        SITE_DIR / "llms.txt"
        if LLMS_TXT == _DEFAULT_LLMS_TXT and SITE_DIR != _DEFAULT_SITE_DIR
        else LLMS_TXT
    )
    outputs[llms_path] = llms_txt(reports)
    robots_path = (
        SITE_DIR / "robots.txt"
        if ROBOTS_TXT == _DEFAULT_ROBOTS_TXT and SITE_DIR != _DEFAULT_SITE_DIR
        else ROBOTS_TXT
    )
    outputs[robots_path] = robots_txt()
    sitemap_path = (
        SITE_DIR / "sitemap.xml"
        if SITEMAP_XML == _DEFAULT_SITEMAP_XML and SITE_DIR != _DEFAULT_SITE_DIR
        else SITEMAP_XML
    )
    outputs[sitemap_path] = sitemap_xml(
        [(report_md.parent.name, generated) for report_md, _, _, _, _, generated, _ in archived]
    )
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
