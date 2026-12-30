#!/usr/bin/env python3
"""Validate the committed GitHub Pages report artifact."""

from concurrent.futures import ProcessPoolExecutor
import hashlib
from html import escape
import json
import multiprocessing
import os
import re
import struct
import threading
import xml.etree.ElementTree as ET
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "agent"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from core.content_policy import contains_virtual_event  # noqa: E402
from core.report_evidence import (  # noqa: E402
    LEGACY_REPORT_SECTION_TITLES,
    REPORT_SECTION_TITLES,
)
from core.report_plan import CONTROLS  # noqa: E402
from build_site import (  # noqa: E402
    ARCHIVE_CONTEXT_END,
    ARCHIVE_CONTEXT_START,
    CANONICAL_AUTHOR,
    DATED_DIGEST_HANDOFF_BOUNDARY,
    NEWSLETTER_URL,
    SITEMAP_NAMESPACE,
    SITEMAP_WINDOW_DAYS,
    archive_detail_description,
    archive_detail_title,
    current_findings_payload,
    discover_archive_editions,
    parse_archive_slug,
    parse_generated,
    report_fields,
    select_daily_sitemap_editions,
)
from public_site import emitted_origin  # noqa: E402
from publication_state import (  # noqa: E402
    PublicationStateError,
    category_label,
    validate_publication_history,
    validate_publication_state,
)
from report_labels import (  # noqa: E402
    find_public_report_forbidden_label,
    normalize_label_text,
)
from site_report_checks import (  # noqa: E402
    canonical_public_url as canonical_public_url,
    fail,
    find_reader_surface_defect,
    has_http_scheme,
    legacy_sentrydigest_item_url as legacy_sentrydigest_item_url,
    markdown_links,
    parse_manifest_schema_version,
    report_metadata,
    sentrydigest_item_url as sentrydigest_item_url,
    validate_evidence_manifest,
)

SITE_DIR = REPO_ROOT / "site"
INDEX_HTML = SITE_DIR / "index.html"
INDEX_MD = SITE_DIR / "index.md"
LLMS_TXT = SITE_DIR / "llms.txt"
LLMS_ARCHIVE_LIMIT = 10
EVIDENCE_MANIFEST = SITE_DIR / "evidence-manifest.json"
CURRENT_FINDINGS = SITE_DIR / "current-findings.json"
CONTROL_TRENDS = SITE_DIR / "control-trends.json"
PUBLICATION_STATE = SITE_DIR / "publication-state.json"
PUBLICATION_HISTORY = SITE_DIR / "publication-history.json"
PUBLICATION_HISTORY_INDEX = SITE_DIR / "publication-history" / "index.html"
ROBOTS_TXT = SITE_DIR / "robots.txt"
SITEMAP_XML = SITE_DIR / "sitemap.xml"
APP_JS = SITE_DIR / "static" / "app.js"
RENDERER_JS = SITE_DIR / "static" / "renderer.js"
STYLE_CSS = SITE_DIR / "static" / "style.css"
SOCIAL_PREVIEW_PNG = SITE_DIR / "static" / "social-preview.png"
ASSETS_IMAGES_DIR = REPO_ROOT / "assets" / "images"
SITE_ICON_SVG = SITE_DIR / "static" / "icon.svg"
ASSET_ICON_SVG = ASSETS_IMAGES_DIR / "icon.svg"
SITE_FAVICON_ICO = SITE_DIR / "static" / "favicon.ico"
ASSET_FAVICON_ICO = ASSETS_IMAGES_DIR / "favicon.ico"
SITE_APPLE_TOUCH_ICON_PNG = SITE_DIR / "static" / "apple-touch-icon.png"
ASSET_APPLE_TOUCH_ICON_PNG = ASSETS_IMAGES_DIR / "apple-touch-icon.png"
ASSET_SOCIAL_PREVIEW_PNG = ASSETS_IMAGES_DIR / "social-preview.png"
ASSET_LOCKUP_LIGHT_PNG = ASSETS_IMAGES_DIR / "logo-lockup-light.png"
ASSET_LOCKUP_DARK_PNG = ASSETS_IMAGES_DIR / "logo-lockup-dark.png"
ICO_THREE_FRAME_HEADER = b"\x00\x00\x01\x00\x03\x00"
SOCIAL_PREVIEW_WIDTH = 1280
SOCIAL_PREVIEW_HEIGHT = 640
SOCIAL_PREVIEW_MIN_BYTES = 20_000
SOCIAL_PREVIEW_MAX_BYTES = 900_000
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
ARCHIVE_DIR = SITE_DIR / "archive"
ARCHIVE_INDEX = ARCHIVE_DIR / "index.html"
PUBLIC_SITE_URL = emitted_origin("GRCInsight")
PUBLIC_DESCRIPTION = (
    "GRCInsight turns security news into audit-ready GRC intelligence, with "
    "control-area findings, framework references, and concise action-oriented "
    "reports."
)
REPORT_SECTION_LABELS = {
    "Evidence and Decisions",
    "Executive Summary",
    "Key Regulatory Developments",
    "Sourced Regulatory Changes",
    "Inferred Control and Governance Implications",
    "Industry Impact Analysis",
    "Risk Assessment",
    "Recommendations for Action",
    "Source Highlights",
}
FORBIDDEN_REPORT_SECTION_LABELS = {
    "cve and vulnerability highlights",
    "threat actor activities",
}
NUMBERED_SECTION_PATTERN = re.compile(r"^\d+[\).]\s+(.+)$")
LEAKED_DELIBERATION_PATTERN = re.compile(
    r"^(?:let me\b|actually\b|hmm\b|i need\b|i should\b|now i need\b|wait\b)",
    re.IGNORECASE,
)
UNRESOLVED_REPORT_PLACEHOLDER_PATTERN = re.compile(
    r"^\[(?:table|analysis(?:\s+with.*)?|actionable items)\]$", re.IGNORECASE
)
MAX_REPORT_PREAMBLE_LINES = 30
CURRENT_FINDINGS_KEYS = frozenset(
    {
        "schema_version",
        "report_date",
        "generated_at",
        "report_url",
        "finding_count",
        "controls",
        "cited_article_count",
        "reporting_fragments",
    }
)
CONTROL_TRENDS_KEYS = frozenset(
    {
        "schema_version",
        "generated_at",
        "window_days",
        "window_start",
        "window_end",
        "epistemic_disclosure",
        "coverage",
        "controls",
    }
)
CONTROL_TRENDS_COVERAGE_KEYS = frozenset(
    {
        "comparable_reports_in_window",
        "comparable_reports_in_prior_window",
        "older_comparable_reports",
        "excluded_counts",
        "missing_utc_dates_in_window",
        "missing_utc_dates_in_prior_window",
        "prior_window_comparable",
    }
)
CONTROL_TRENDS_EXCLUDED_KEYS = frozenset(
    {"no_plan", "older_version", "not_reproduced", "manifest_unavailable"}
)
CONTROL_TRENDS_CONTROL_KEYS = frozenset(
    {
        "control_id",
        "control_label",
        "distinct_sources_30d",
        "findings_30d",
        "prior_distinct_sources_30d",
        "distinct_sources_delta",
        "comparison_state",
        "unmeasured_reason",
    }
)
CONTROL_TRENDS_STATES = frozenset({"measured", "partial_date_coverage", "unmeasured"})
REPORTING_FRAGMENT_PATTERN = re.compile(r"^reporting-[0-9a-f]{12}$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED_PUBLIC_METADATA = {
    "analysis mode",
    "analysis period",
    "articles analyzed",
    "authoring model",
    "date of issue",
    "generated",
    "requested route",
    "source",
}
LEGACY_REQUIRED_PUBLIC_METADATA = (
    REQUIRED_PUBLIC_METADATA - {"authoring model", "requested route"}
) | {"model"}


def find_public_report_integrity_failure(markdown: str) -> str | None:
    lines = [line.strip() for line in markdown.splitlines() if line.strip()]
    for line in lines:
        if LEAKED_DELIBERATION_PATTERN.match(line):
            return f"leaked model deliberation: {line[:80]}"
        if UNRESOLVED_REPORT_PLACEHOLDER_PATTERN.match(line):
            return f"unresolved report placeholder: {line}"

    first_section_index = next(
        (index for index, line in enumerate(lines) if is_report_section(line)), None
    )
    if (
        first_section_index is not None
        and first_section_index > MAX_REPORT_PREAMBLE_LINES
    ):
        return "first report section appears after an excessive preamble"
    return None


def read_text(path: Path) -> str:
    if not path.exists():
        fail(f"missing {path.relative_to(REPO_ROOT)}")
    return path.read_text(encoding="utf-8")


def report_section_label(line: str) -> str | None:
    if line.startswith("## "):
        label = line[3:].strip()
        return label if label in REPORT_SECTION_LABELS else None

    match = NUMBERED_SECTION_PATTERN.match(line)
    if not match:
        return None

    label = match.group(1).strip()
    return label if label in REPORT_SECTION_LABELS else None


def is_report_section(line: str) -> bool:
    return report_section_label(line) is not None


def _parse_json_ld(html: str, page_name: str) -> dict:
    match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL
    )
    if match is None:
        fail(f"{page_name} missing JSON-LD project identity")
    try:
        identity = json.loads(match.group(1))
    except json.JSONDecodeError as error:
        fail(f"{page_name} JSON-LD is invalid: {error}")
    if not isinstance(identity, dict):
        fail(f"{page_name} JSON-LD must be a JSON object")
    return identity


def validate_robots_txt(robots: str | bytes) -> None:
    if isinstance(robots, bytes):
        try:
            robots_text = robots.decode("utf-8")
        except UnicodeDecodeError as error:
            fail(f"robots.txt is not valid UTF-8: {error}")
    else:
        robots_text = robots
    if not robots_text.strip():
        fail("robots.txt is empty")

    groups: list[tuple[list[str], list[tuple[str, str]]]] = []
    current_group: tuple[list[str], list[tuple[str, str]]] | None = None
    seen_rule_in_group = False
    sitemaps: list[str] = []

    for raw_line in robots_text.splitlines():
        if not raw_line.strip():
            current_group = None
            seen_rule_in_group = False
            continue
        stripped = raw_line.split("#", 1)[0].strip()
        if not stripped:
            continue
        field, sep, value = stripped.partition(":")
        if not sep:
            fail(f"robots.txt contains malformed directive: {stripped}")
        key = field.strip().lower()
        val = value.strip()

        if key == "user-agent":
            if not val:
                fail("robots.txt contains empty User-agent directive")
            if current_group is None or seen_rule_in_group:
                current_group = ([val], [])
                groups.append(current_group)
                seen_rule_in_group = False
            else:
                current_group[0].append(val)
        elif key == "disallow":
            if current_group is None:
                fail("robots.txt contains Disallow directive before User-agent")
            if val:
                fail(f"robots.txt must not disallow public routes: Disallow: {val}")
            current_group[1].append(("disallow", val))
            seen_rule_in_group = True
        elif key == "allow":
            if current_group is None:
                fail("robots.txt contains Allow directive before User-agent")
            if not val:
                fail("robots.txt contains empty Allow directive")
            current_group[1].append(("allow", val))
            seen_rule_in_group = True
        elif key == "sitemap":
            if not val:
                fail("robots.txt contains empty Sitemap directive")
            sitemaps.append(val)
        else:
            fail(f"robots.txt contains unsupported directive: {field.strip()}")

    wildcard_groups = [rules for agents, rules in groups if "*" in agents]
    if not wildcard_groups:
        fail("robots.txt missing required directive: User-agent: *")
    if not any(("allow", "/") in rules for rules in wildcard_groups):
        fail("robots.txt User-agent: * group missing required directive: Allow: /")

    expected_sitemap_url = f"{PUBLIC_SITE_URL}sitemap.xml"
    if not sitemaps:
        fail(f"robots.txt missing required directive: Sitemap: {expected_sitemap_url}")
    if len(sitemaps) != 1 or sitemaps[0] != expected_sitemap_url:
        fail(
            f"robots.txt must contain exactly one canonical Sitemap directive: "
            f"Sitemap: {expected_sitemap_url}"
        )


def validate_sitemap_xml(
    sitemap_xml: str,
    archive_dir: Path | None = None,
) -> None:
    resolved_archive_dir = ARCHIVE_DIR if archive_dir is None else archive_dir
    try:
        sitemap = ET.fromstring(sitemap_xml)
    except ET.ParseError as error:
        fail(f"sitemap.xml is invalid XML: {error}")

    ns_prefix = f"{{{SITEMAP_NAMESPACE}}}"
    if sitemap.tag != f"{ns_prefix}urlset":
        fail("sitemap.xml root element must be Sitemaps 0.9 <urlset>")

    url_elements = list(sitemap)
    if not url_elements or any(child.tag != f"{ns_prefix}url" for child in url_elements):
        fail("sitemap.xml must contain only Sitemaps 0.9 <url> entries")

    allowed_tags = {
        f"{ns_prefix}loc",
        f"{ns_prefix}lastmod",
        f"{ns_prefix}changefreq",
        f"{ns_prefix}priority",
    }
    entries: list[tuple[str, str | None]] = []
    for url_element in url_elements:
        children = list(url_element)
        if any(child.tag not in allowed_tags for child in children):
            fail("sitemap.xml <url> contains unsupported child elements")
        loc_elements = [c for c in children if c.tag == f"{ns_prefix}loc"]
        lastmod_elements = [c for c in children if c.tag == f"{ns_prefix}lastmod"]
        if len(loc_elements) != 1 or not (loc_elements[0].text or "").strip():
            fail("sitemap.xml <url> must contain exactly one non-empty <loc>")
        loc_text = loc_elements[0].text or ""
        if loc_text != loc_text.strip():
            fail("sitemap.xml <loc> must not contain surrounding whitespace")
        if len(lastmod_elements) > 1:
            fail("sitemap.xml <url> must contain at most one <lastmod>")
        lastmod_text: str | None = None
        if lastmod_elements:
            lastmod_text = lastmod_elements[0].text or ""
            if not ISO_DATE_PATTERN.fullmatch(lastmod_text):
                fail(f"sitemap.xml <lastmod> must use YYYY-MM-DD format: {lastmod_text!r}")
            try:
                datetime.strptime(lastmod_text, "%Y-%m-%d")
            except ValueError as error:
                fail(f"sitemap.xml <lastmod> is not a valid calendar date: {error}")
        entries.append((loc_text, lastmod_text))

    canonical_roots = [
        PUBLIC_SITE_URL,
        f"{PUBLIC_SITE_URL}archive/",
        f"{PUBLIC_SITE_URL}publication-history/",
    ]
    if len(entries) < 3 or [loc for loc, _ in entries[:3]] != canonical_roots:
        fail("sitemap.xml does not match the canonical GRCInsight public routes")

    locations = [loc for loc, _ in entries]
    if len(locations) != len(set(locations)):
        fail("sitemap.xml contains duplicate <loc> entries")

    archive_entries = entries[3:]
    if len(archive_entries) > SITEMAP_WINDOW_DAYS or len(entries) > 3 + SITEMAP_WINDOW_DAYS:
        fail(
            f"sitemap.xml exceeds rolling {SITEMAP_WINDOW_DAYS}-day archive URL bound"
        )

    expected_daily = select_daily_sitemap_editions(
        discover_archive_editions(resolved_archive_dir),
        window_days=SITEMAP_WINDOW_DAYS,
    )
    expected_latest_date = expected_daily[0][1] if expected_daily else None
    for root_loc, root_lastmod in entries[:3]:
        if expected_latest_date is None:
            if root_lastmod is not None:
                fail(
                    f"sitemap.xml root entry {root_loc} must omit <lastmod> when archive is empty"
                )
        elif root_lastmod != expected_latest_date:
            fail(
                f"sitemap.xml root entry {root_loc} <lastmod> does not match latest archive UTC date"
            )

    archive_prefix = f"{PUBLIC_SITE_URL}archive/"
    seen_dates: set[str] = set()
    previous_date: str | None = None
    actual_archive_pairs: list[tuple[str, str]] = []
    min_expected_date = (
        datetime.strptime(expected_latest_date, "%Y-%m-%d").date()
        - timedelta(days=SITEMAP_WINDOW_DAYS - 1)
        if expected_latest_date is not None
        else None
    )
    max_expected_date = (
        datetime.strptime(expected_latest_date, "%Y-%m-%d").date()
        if expected_latest_date is not None
        else None
    )

    for loc, lastmod in archive_entries:
        if not loc.startswith(archive_prefix) or not loc.endswith("/"):
            fail(f"sitemap.xml contains unexpected non-archive URL: {loc}")
        slug = loc[len(archive_prefix) : -1]
        parsed = parse_archive_slug(slug)
        if parsed is None:
            fail(f"sitemap.xml contains invalid archive slug: {slug}")
        utc_date = parsed.strftime("%Y-%m-%d")
        if lastmod != utc_date:
            fail(
                f"sitemap.xml archive entry {slug} <lastmod> must equal its UTC date {utc_date}"
            )
        if utc_date in seen_dates:
            fail(f"sitemap.xml lists multiple archive editions for UTC date {utc_date}")
        if previous_date is not None and utc_date >= previous_date:
            fail("sitemap.xml archive editions must be sorted newest UTC date first")
        if not (resolved_archive_dir / slug / "index.html").is_file():
            fail(f"sitemap.xml references missing archive edition: {slug}")
        if (
            min_expected_date is not None
            and max_expected_date is not None
            and not (min_expected_date <= parsed.date() <= max_expected_date)
        ):
            fail(
                f"sitemap.xml contains archive edition outside the rolling {SITEMAP_WINDOW_DAYS}-day UTC window: {slug}"
            )
        seen_dates.add(utc_date)
        previous_date = utc_date
        actual_archive_pairs.append((slug, utc_date))

    if actual_archive_pairs != expected_daily:
        fail(
            f"sitemap.xml archive editions do not match the expected rolling {SITEMAP_WINDOW_DAYS}-day daily representatives"
        )


def validate_site_identity(
    html: str,
    sitemap_xml: str,
    archive_dir: Path | None = None,
) -> None:
    expected_html = (
        f'<meta name="description" content="{PUBLIC_DESCRIPTION}">',
        f'<link rel="canonical" href="{PUBLIC_SITE_URL}">',
        '<link rel="alternate" type="text/markdown" href="/index.md" title="Markdown Twin">',
        '<link rel="alternate" type="text/plain" href="/llms.txt" title="LLM Context Index">',
        f'<meta property="og:url" content="{PUBLIC_SITE_URL}">',
        '<meta name="twitter:card" content="summary_large_image">',
        'href="https://ricomanifesto.com/">Michael Rico</a>',
        f'href="{NEWSLETTER_URL}"',
        "Security &amp; GRC Notes</a>",
        "<noscript>",
    )
    for expected in expected_html:
        if expected not in html:
            fail(f"index.html missing public identity contract: {expected}")

    identity = _parse_json_ld(html, "index.html")
    expected_author = CANONICAL_AUTHOR
    if (
        identity.get("@context") != "https://schema.org"
        or identity.get("@type") != "WebSite"
        or identity.get("name") != "GRCInsight"
        or identity.get("url") != PUBLIC_SITE_URL
        or identity.get("description") != PUBLIC_DESCRIPTION
        or identity.get("author") != expected_author
        or identity.get("sameAs") != "https://github.com/ricomanifesto/GRCInsight"
    ):
        fail(
            "index.html JSON-LD does not match the public GRCInsight identity contract"
        )

    validate_sitemap_xml(sitemap_xml, archive_dir=archive_dir)


def _expected_page_identity_common() -> dict[str, object]:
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


def _validate_social_meta_tags(
    page_html: str,
    page_name: str,
    *,
    og_type: str,
    title: str,
    description: str,
    canonical_url: str,
) -> None:
    social_image_url = f"{PUBLIC_SITE_URL}static/social-preview.png"
    expected_tags = (
        ("og:type", f'<meta property="og:type" content="{escape(og_type, quote=True)}">'),
        ("og:site_name", '<meta property="og:site_name" content="GRCInsight">'),
        ("og:title", f'<meta property="og:title" content="{escape(title, quote=True)}">'),
        (
            "og:description",
            f'<meta property="og:description" content="{escape(description, quote=True)}">',
        ),
        (
            "og:url",
            f'<meta property="og:url" content="{escape(canonical_url, quote=True)}">',
        ),
        (
            "og:image",
            f'<meta property="og:image" content="{escape(social_image_url, quote=True)}">',
        ),
        ("twitter:card", '<meta name="twitter:card" content="summary_large_image">'),
        (
            "twitter:title",
            f'<meta name="twitter:title" content="{escape(title, quote=True)}">',
        ),
        (
            "twitter:description",
            f'<meta name="twitter:description" content="{escape(description, quote=True)}">',
        ),
        (
            "twitter:image",
            f'<meta name="twitter:image" content="{escape(social_image_url, quote=True)}">',
        ),
    )
    for label, expected_tag in expected_tags:
        if expected_tag not in page_html:
            fail(f"{page_name} missing required {label} metadata")


def validate_secondary_page_identity(
    archive_html: str, publication_history_html: str
) -> None:
    common_identity = _expected_page_identity_common()
    pages = (
        (
            "archive/index.html",
            archive_html,
            "CollectionPage",
            "Report Archive | GRCInsight",
            "Dated, model-backed GRCInsight intelligence reports.",
            f"{PUBLIC_SITE_URL}archive/",
        ),
        (
            "publication-history/index.html",
            publication_history_html,
            "WebPage",
            "Publication History | GRCInsight",
            "Recent GRCInsight report publication and retention outcomes.",
            f"{PUBLIC_SITE_URL}publication-history/",
        ),
    )
    for page_name, page_html, schema_type, name, description, url in pages:
        if 'href="https://ricomanifesto.com/">Michael Rico</a>' not in page_html:
            fail(f"{page_name} missing visible Michael Rico authorship link")
        if f'<link rel="canonical" href="{escape(url, quote=True)}">' not in page_html:
            fail(f"{page_name} missing canonical URL link")
        _validate_social_meta_tags(
            page_html,
            page_name,
            og_type="website",
            title=name,
            description=description,
            canonical_url=url,
        )
        identity = _parse_json_ld(page_html, page_name)
        expected_identity = {
            "@context": "https://schema.org",
            "@type": schema_type,
            "name": name,
            "description": description,
            "url": url,
            **common_identity,
        }
        if identity != expected_identity:
            fail(f"{page_name} JSON-LD does not match the public identity contract")


def validate_archive_metadata_uniqueness(archive_dir: Path) -> None:
    snapshots = sorted(path for path in archive_dir.iterdir() if path.is_dir())
    if not snapshots:
        fail("archive contains no timestamped report snapshots")
    common_identity = _expected_page_identity_common()
    seen_titles: dict[str, str] = {}
    seen_descriptions: dict[str, str] = {}
    for snapshot in snapshots:
        markdown = (snapshot / "report.md").read_text(encoding="utf-8")
        page = (snapshot / "index.html").read_text(encoding="utf-8")
        fields = report_fields(markdown)
        generated = parse_generated(fields.get("generated", ""))
        expected_title = archive_detail_title(
            fields.get("title", "GRC Intelligence Report"), generated
        )
        expected_description = archive_detail_description(generated)
        canonical_url = f"{PUBLIC_SITE_URL}archive/{snapshot.name}/"
        page_name = f"archive {snapshot.name}"

        title_match = re.search(r"<title>(.*?)</title>", page, re.DOTALL)
        if title_match is None or title_match.group(1) != escape(expected_title):
            fail(
                f"archive {snapshot.name} page title does not include its UTC timestamp"
            )
        desc_match = re.search(
            r'<meta name="description" content="([^"]*)">', page
        )
        if desc_match is None or desc_match.group(1) != escape(
            expected_description, quote=True
        ):
            fail(
                f"archive {snapshot.name} page description does not include its UTC timestamp"
            )
        title_value = title_match.group(1)
        desc_value = desc_match.group(1)
        if title_value in seen_titles:
            fail(
                f"archive {snapshot.name} duplicates title of {seen_titles[title_value]}"
            )
        if desc_value in seen_descriptions:
            fail(
                f"archive {snapshot.name} duplicates description of {seen_descriptions[desc_value]}"
            )
        seen_titles[title_value] = snapshot.name
        seen_descriptions[desc_value] = snapshot.name

        required_links = (
            ("canonical URL", f'<link rel="canonical" href="{escape(canonical_url, quote=True)}">'),
            (
                "Markdown alternate",
                '<link rel="alternate" type="text/markdown" href="report.md" title="Markdown Twin">',
            ),
            (
                "llms.txt alternate",
                '<link rel="alternate" type="text/plain" href="/llms.txt" title="LLM Context Index">',
            ),
            ("favicon.ico", '<link rel="icon" href="../../static/favicon.ico" sizes="48x48">'),
            ("icon.svg", '<link rel="icon" type="image/svg+xml" href="../../static/icon.svg">'),
            ("apple-touch-icon", '<link rel="apple-touch-icon" href="../../static/apple-touch-icon.png">'),
        )
        for label, expected_link in required_links:
            if expected_link not in page:
                fail(f"{page_name} missing required {label} link")

        _validate_social_meta_tags(
            page,
            page_name,
            og_type="article",
            title=expected_title,
            description=expected_description,
            canonical_url=canonical_url,
        )

        expected_date_published = (
            generated.astimezone(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z")
        )
        expected_identity = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": expected_title,
            "name": expected_title,
            "description": expected_description,
            "url": canonical_url,
            "datePublished": expected_date_published,
            **common_identity,
        }
        identity = _parse_json_ld(page, page_name)
        if identity != expected_identity:
            fail(
                f"{page_name} JSON-LD does not match the public Article identity contract"
            )


def validate_required_report_sections(markdown: str, artifact: str) -> None:
    lines = [line.strip() for line in markdown.splitlines() if line.strip()]
    section_counts = {
        label: sum(1 for line in lines if report_section_label(line) == label)
        for label in (
            REPORT_SECTION_TITLES
            if "## Evidence and Decisions" in markdown
            else (
                LEGACY_REPORT_SECTION_TITLES
                if "## Sourced Regulatory Changes" in markdown
                else REPORT_SECTION_LABELS
                - {
                    "Sourced Regulatory Changes",
                    "Inferred Control and Governance Implications",
                    "Evidence and Decisions",
                }
            )
        )
    }
    missing = [label for label, count in section_counts.items() if count == 0]
    repeated = [label for label, count in section_counts.items() if count > 1]
    if missing:
        fail(f"{artifact} missing required report section: " + sorted(missing)[0])
    if repeated:
        fail(f"{artifact} repeats report section: " + sorted(repeated)[0])


def validate_archived_report(snapshot: Path, linked: bool) -> None:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z", snapshot.name):
        fail(f"archive contains invalid snapshot directory: {snapshot.name}")
    required = {
        "report": snapshot / "report.md",
        "manifest": snapshot / "evidence-manifest.json",
        "page": snapshot / "index.html",
    }
    missing_files = [name for name, path in required.items() if not path.is_file()]
    if missing_files:
        fail(f"archive {snapshot.name} missing {sorted(missing_files)[0]} file")

    archived_markdown = required["report"].read_text(encoding="utf-8")
    archived_manifest = required["manifest"].read_text(encoding="utf-8")
    archived_page = required["page"].read_text(encoding="utf-8")
    metadata = report_metadata(archived_markdown)
    try:
        archived_manifest_data = json.loads(archived_manifest)
    except json.JSONDecodeError as error:
        fail(f"evidence-manifest.json is invalid JSON: {error}")
    if not isinstance(archived_manifest_data, dict):
        fail("evidence-manifest.json must be an object")
    manifest_schema = parse_manifest_schema_version(archived_manifest_data)
    required_metadata = (
        REQUIRED_PUBLIC_METADATA
        if manifest_schema in {2, 3}
        else LEGACY_REQUIRED_PUBLIC_METADATA
    )
    missing_metadata = required_metadata - metadata.keys()
    if missing_metadata:
        fail(
            f"archive {snapshot.name} missing provenance metadata: "
            + ", ".join(sorted(missing_metadata))
        )
    if metadata["analysis mode"].lower() != "model-backed":
        fail(f"archive {snapshot.name} is not model-backed")
    try:
        generated = datetime.fromisoformat(
            metadata["generated"].replace("Z", "+00:00")
        )
        if generated.tzinfo is None:
            generated = generated.replace(tzinfo=timezone.utc)
    except ValueError:
        fail(f"archive {snapshot.name} has an invalid Generated timestamp")
    expected_name = generated.astimezone(timezone.utc).strftime(
        "%Y-%m-%dT%H-%M-%SZ"
    )
    if snapshot.name != expected_name:
        fail(f"archive {snapshot.name} does not match its Generated timestamp")
    validate_required_report_sections(
        archived_markdown, f"archive {snapshot.name}/report.md"
    )
    validated_manifest = validate_evidence_manifest(
        archived_markdown, metadata, archived_manifest
    )
    if defect := find_reader_surface_defect(
        archived_markdown, manifest=validated_manifest
    ):
        fail(f"archive {snapshot.name} contains reader-surface defect: {defect}")
    if integrity := find_public_report_integrity_failure(archived_markdown):
        fail(
            f"archive {snapshot.name} contains report-integrity failure: {integrity}"
        )
    if '<main class="container archive-report">' not in archived_page:
        fail(f"archive {snapshot.name} page is not pre-rendered")
    if generated < DATED_DIGEST_HANDOFF_BOUNDARY:
        if (
            archived_page.count(ARCHIVE_CONTEXT_START) != 1
            or archived_page.count(ARCHIVE_CONTEXT_END) != 1
            or "publication-era rolling SentryDigest links" not in archived_page
            or 'href="../">Read the archive history</a>' not in archived_page
        ):
            fail(f"archive {snapshot.name} page is missing historical-link chrome")
        if archived_page.index(ARCHIVE_CONTEXT_START) > archived_page.index(
            '<main class="container archive-report">'
        ):
            fail(
                f"archive {snapshot.name} historical-link note is inside its report body"
            )
    elif (
        ARCHIVE_CONTEXT_START in archived_page
        or ARCHIVE_CONTEXT_END in archived_page
    ):
        fail(
            f"archive {snapshot.name} page has inapplicable historical-link chrome"
        )
    if 'class="card report-provenance"' not in archived_page:
        fail(f"archive {snapshot.name} page is missing provenance")
    if 'href="evidence-manifest.json"' not in archived_page:
        fail(f"archive {snapshot.name} page does not link its evidence manifest")
    if not linked:
        fail(f"archive index does not link snapshot {snapshot.name}")


def _exit_with_parent() -> None:
    """Stop this worker if the check is killed, so its caller is not left waiting."""

    def wait() -> None:
        multiprocessing.parent_process().join()
        os._exit(1)

    threading.Thread(target=wait, daemon=True).start()


def validate_archive_history(
    archive_dir: Path, archive_html: str, *, workers: int | None = None
) -> None:
    snapshots = sorted(path for path in archive_dir.iterdir() if path.is_dir())
    if not snapshots:
        fail("archive contains no timestamped report snapshots")
    linked = [f'href="{snapshot.name}/"' in archive_html for snapshot in snapshots]
    if workers is None:
        workers = min(4, os.cpu_count() or 1, len(snapshots) // 50)
    if workers < 2:
        for snapshot, is_linked in zip(snapshots, linked, strict=True):
            validate_archived_report(snapshot, is_linked)
        return
    # Each report is checked on its own. Results come back in archive order, so
    # the first bad report is the one that fails the check.
    with ProcessPoolExecutor(workers, initializer=_exit_with_parent) as pool:
        for _ in pool.map(validate_archived_report, snapshots, linked, chunksize=20):
            pass


def validate_current_findings(
    current_findings_text: str,
    markdown: str,
    metadata: dict[str, str],
    manifest: dict,
) -> dict:
    try:
        payload = json.loads(current_findings_text)
    except json.JSONDecodeError as error:
        fail(f"current-findings.json is invalid JSON: {error}")
    if not isinstance(payload, dict):
        fail("current-findings.json must be an object")
    if set(payload.keys()) != CURRENT_FINDINGS_KEYS:
        fail("current-findings.json must contain the exact schema keys")

    schema_version = payload["schema_version"]
    if type(schema_version) is not int or schema_version != 1:
        fail("current-findings.json schema_version must be 1")

    generated_at = payload["generated_at"]
    if not isinstance(generated_at, str) or not generated_at.endswith("Z"):
        fail(
            "current-findings.json generated_at must be a UTC ISO-8601 string ending in Z"
        )
    try:
        parsed_generated = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
    except ValueError as error:
        fail(f"current-findings.json generated_at is invalid: {error}")
    if parsed_generated.tzinfo is None:
        fail("current-findings.json generated_at must include UTC timezone")
    parsed_generated = parsed_generated.astimezone(timezone.utc)

    report_date = payload["report_date"]
    if not isinstance(report_date, str) or not ISO_DATE_PATTERN.fullmatch(report_date):
        fail("current-findings.json report_date must use YYYY-MM-DD")
    try:
        datetime.strptime(report_date, "%Y-%m-%d")
    except ValueError as error:
        fail(f"current-findings.json report_date is invalid: {error}")
    if report_date != parsed_generated.strftime("%Y-%m-%d"):
        fail("current-findings.json report_date does not match generated_at UTC date")

    report_url = payload["report_url"]
    if not isinstance(report_url, str) or report_url != PUBLIC_SITE_URL:
        fail("current-findings.json report_url does not match canonical site origin")

    finding_count = payload["finding_count"]
    if type(finding_count) is not int or finding_count < 1:
        fail("current-findings.json finding_count must be a positive integer")

    controls = payload["controls"]
    if not isinstance(controls, list) or not all(
        isinstance(item, str) and item in CONTROLS for item in controls
    ):
        fail("current-findings.json controls must list valid control IDs")
    if controls != sorted(set(controls)):
        fail("current-findings.json controls must be sorted and unique")

    reporting_fragments = payload["reporting_fragments"]
    if not isinstance(reporting_fragments, list) or not all(
        isinstance(item, str) and REPORTING_FRAGMENT_PATTERN.fullmatch(item)
        for item in reporting_fragments
    ):
        fail(
            "current-findings.json reporting_fragments must contain canonical fragments"
        )
    if reporting_fragments != sorted(set(reporting_fragments)):
        fail("current-findings.json reporting_fragments must be sorted and unique")

    cited_article_count = payload["cited_article_count"]
    if (
        type(cited_article_count) is not int
        or cited_article_count < 0
        or cited_article_count != len(reporting_fragments)
    ):
        fail(
            "current-findings.json cited_article_count must equal len(reporting_fragments)"
        )

    try:
        expected_generated = datetime.fromisoformat(
            metadata["generated"].replace("Z", "+00:00")
        )
        if expected_generated.tzinfo is None:
            expected_generated = expected_generated.replace(tzinfo=timezone.utc)
        expected_generated = expected_generated.astimezone(timezone.utc)
    except (KeyError, ValueError) as error:
        fail(f"current-findings.json report provenance timestamp is invalid: {error}")
    expected_generated_str = expected_generated.isoformat().replace("+00:00", "Z")
    if generated_at != expected_generated_str:
        fail("current-findings.json generated_at does not match report provenance")

    try:
        expected = current_findings_payload(markdown, manifest)
    except SystemExit as error:
        fail(
            f"current-findings.json could not be derived from report evidence: {error}"
        )

    if finding_count != expected["finding_count"]:
        fail(
            "current-findings.json finding_count does not match current report findings"
        )
    if controls != expected["controls"]:
        fail("current-findings.json controls do not match current report findings")
    if reporting_fragments != expected["reporting_fragments"]:
        fail(
            "current-findings.json reporting_fragments do not match cited report sources"
        )
    if cited_article_count != expected["cited_article_count"]:
        fail(
            "current-findings.json cited_article_count does not match cited report sources"
        )

    return payload


def _parse_utc_z_timestamp(value: object, label: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        fail(f"{label} must be a UTC ISO-8601 string ending in Z")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        fail(f"{label} is invalid: {error}")
    if parsed.tzinfo is None:
        fail(f"{label} must include UTC timezone")
    return parsed.astimezone(timezone.utc)


def _validate_iso_date_list(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or not all(
        isinstance(item, str) and ISO_DATE_PATTERN.fullmatch(item) for item in value
    ):
        fail(f"{label} must be a list of YYYY-MM-DD strings")
    for item in value:
        try:
            datetime.strptime(item, "%Y-%m-%d")
        except ValueError as error:
            fail(f"{label} contains invalid date {item}: {error}")
    if value != sorted(set(value)):
        fail(f"{label} must be sorted and unique")
    return value


def _validate_control_trends_coverage(
    coverage: object,
) -> tuple[bool, list[str], list[str]]:
    if not isinstance(coverage, dict) or set(coverage.keys()) != CONTROL_TRENDS_COVERAGE_KEYS:
        fail("control-trends.json coverage must contain the exact schema keys")
    for count_key in (
        "comparable_reports_in_window",
        "comparable_reports_in_prior_window",
        "older_comparable_reports",
    ):
        val = coverage[count_key]
        if type(val) is not int or val < 0:
            fail(f"control-trends.json coverage.{count_key} must be a non-negative integer")
    excluded_counts = coverage["excluded_counts"]
    if (
        not isinstance(excluded_counts, dict)
        or set(excluded_counts.keys()) != CONTROL_TRENDS_EXCLUDED_KEYS
        or not all(type(v) is int and v >= 0 for v in excluded_counts.values())
    ):
        fail("control-trends.json coverage.excluded_counts must map the 4 reasons to non-negative ints")
    missing_window = _validate_iso_date_list(
        coverage["missing_utc_dates_in_window"],
        "control-trends.json coverage.missing_utc_dates_in_window",
    )
    missing_prior = _validate_iso_date_list(
        coverage["missing_utc_dates_in_prior_window"],
        "control-trends.json coverage.missing_utc_dates_in_prior_window",
    )
    prior_comparable = coverage["prior_window_comparable"]
    if type(prior_comparable) is not bool:
        fail("control-trends.json coverage.prior_window_comparable must be a boolean")
    if prior_comparable and coverage["comparable_reports_in_prior_window"] == 0:
        fail("control-trends.json prior_window_comparable cannot be true with zero prior reports")
    return prior_comparable, missing_window, missing_prior


def _validate_control_trends_row(
    row: object,
    expected_id: str,
    *,
    prior_comparable: bool,
    has_missing_dates: bool,
) -> dict:
    if not isinstance(row, dict) or set(row.keys()) != CONTROL_TRENDS_CONTROL_KEYS:
        fail(f"control-trends.json control entry for {expected_id} has invalid keys")
    if row["control_id"] != expected_id or row["control_label"] != CONTROLS[expected_id][0]:
        fail(f"control-trends.json control ordering or label mismatch for {expected_id}")
    distinct_30d = row["distinct_sources_30d"]
    findings_30d = row["findings_30d"]
    prior_30d = row["prior_distinct_sources_30d"]
    delta = row["distinct_sources_delta"]
    state = row["comparison_state"]
    reason = row["unmeasured_reason"]
    if type(distinct_30d) is not int or distinct_30d < 0:
        fail(f"control-trends.json {expected_id} distinct_sources_30d must be a non-negative int")
    if type(findings_30d) is not int or findings_30d < 0:
        fail(f"control-trends.json {expected_id} findings_30d must be a non-negative int")
    if state not in CONTROL_TRENDS_STATES:
        fail(f"control-trends.json {expected_id} has invalid comparison_state: {state}")
    if state == "unmeasured":
        if prior_30d is not None or delta is not None:
            fail(f"control-trends.json {expected_id} unmeasured control must use null prior/delta")
        if not isinstance(reason, str) or not reason.strip():
            fail(f"control-trends.json {expected_id} unmeasured control requires unmeasured_reason")
        return row
    if not prior_comparable:
        fail(
            f"control-trends.json {expected_id} cannot be {state} when prior_window_comparable is false"
        )
    if type(prior_30d) is not int or prior_30d < 0:
        fail(f"control-trends.json {expected_id} prior_distinct_sources_30d must be a non-negative int")
    if type(delta) is not int or delta != distinct_30d - prior_30d:
        fail(f"control-trends.json {expected_id} distinct_sources_delta is inconsistent")
    if reason is not None:
        fail(f"control-trends.json {expected_id} measured control must have null unmeasured_reason")
    if state == "measured" and has_missing_dates:
        fail(f"control-trends.json {expected_id} cannot report measured state with missing UTC dates")
    if state == "partial_date_coverage" and not has_missing_dates:
        fail(
            f"control-trends.json {expected_id} cannot report partial_date_coverage without missing UTC dates"
        )
    return row


def _validate_control_trends_rows(
    controls: object,
    *,
    prior_comparable: bool,
    missing_window: list[str],
    missing_prior: list[str],
) -> list[dict]:
    expected_ids = list(CONTROLS.keys())
    if not isinstance(controls, list) or len(controls) != len(expected_ids):
        fail("control-trends.json controls must list all canonical controls")
    has_missing_dates = bool(missing_window or missing_prior)
    return [
        _validate_control_trends_row(
            row,
            expected_id,
            prior_comparable=prior_comparable,
            has_missing_dates=has_missing_dates,
        )
        for row, expected_id in zip(controls, expected_ids)
    ]


def _validate_control_trends_archive_html(
    archive_html: str,
    controls: list[dict],
) -> None:
    alt_link = (
        '<link rel="alternate" type="application/json" '
        'href="/control-trends.json" title="30-Day Control-Area Trends (JSON)">'
    )
    if alt_link not in archive_html:
        fail("archive/index.html missing control-trends.json alternate link")
    if 'id="control-activity-title"' not in archive_html:
        fail("archive/index.html missing control-area activity summary table")
    if 'href="/control-trends.json"' not in archive_html:
        fail("archive/index.html missing link to /control-trends.json")
    if 'id="sources-by-control"' not in archive_html:
        return
    section = archive_html.split('id="sources-by-control"', 1)[1].split("</section>", 1)[0]
    shown = {
        label: int(count)
        for label, count in re.findall(
            r"<summary>([^<]+?) · (\d+) sources?</summary>", section
        )
    }
    expected_active = {
        row["control_label"]: row["distinct_sources_30d"]
        for row in controls
        if row["distinct_sources_30d"] > 0
    }
    if shown != expected_active:
        fail("control-trends.json active source counts do not match archive/index.html")


def validate_control_trends(
    control_trends_text: str,
    metadata: dict[str, str],
    archive_html: str | None = None,
) -> dict:
    try:
        payload = json.loads(control_trends_text)
    except json.JSONDecodeError as error:
        fail(f"control-trends.json is invalid JSON: {error}")
    if not isinstance(payload, dict):
        fail("control-trends.json must be an object")
    if set(payload.keys()) != CONTROL_TRENDS_KEYS:
        fail("control-trends.json must contain the exact schema keys")

    if type(payload["schema_version"]) is not int or payload["schema_version"] != 1:
        fail("control-trends.json schema_version must be integer 1")
    if type(payload["window_days"]) is not int or payload["window_days"] != 30:
        fail("control-trends.json window_days must be 30")

    generated_at = _parse_utc_z_timestamp(
        payload["generated_at"], "control-trends.json generated_at"
    )
    window_start = _parse_utc_z_timestamp(
        payload["window_start"], "control-trends.json window_start"
    )
    window_end = _parse_utc_z_timestamp(
        payload["window_end"], "control-trends.json window_end"
    )
    if window_end != generated_at or window_end - window_start != timedelta(days=30):
        fail("control-trends.json window bounds do not match 30 days ending at generated_at")

    try:
        expected_generated = datetime.fromisoformat(
            metadata["generated"].replace("Z", "+00:00")
        )
        if expected_generated.tzinfo is None:
            expected_generated = expected_generated.replace(tzinfo=timezone.utc)
        expected_generated = expected_generated.astimezone(timezone.utc)
    except (KeyError, ValueError) as error:
        fail(f"control-trends.json report provenance timestamp is invalid: {error}")
    if payload["generated_at"] != expected_generated.isoformat().replace("+00:00", "Z"):
        fail("control-trends.json generated_at does not match report provenance")

    disclosure = payload["epistemic_disclosure"]
    if not isinstance(disclosure, str) or not disclosure.strip() or "\u2014" in disclosure:
        fail("control-trends.json epistemic_disclosure must be plain text without em-dashes")
    disclosure_lower = disclosure.lower()
    for phrase in (
        "canonical source urls",
        "within each 30-day window",
        "v5/v6/v7",
        "both windows",
        "review topics",
        "missing utc dates",
    ):
        if phrase not in disclosure_lower:
            fail(f"control-trends.json epistemic_disclosure missing phrase: {phrase}")

    prior_comparable, missing_window, missing_prior = _validate_control_trends_coverage(
        payload["coverage"]
    )
    controls = _validate_control_trends_rows(
        payload["controls"],
        prior_comparable=prior_comparable,
        missing_window=missing_window,
        missing_prior=missing_prior,
    )
    if archive_html is not None:
        _validate_control_trends_archive_html(archive_html, controls)
    return payload


def validate_publication_surface(
    html: str,
    manifest_bytes: bytes,
    publication_state_text: str,
    publication_history_text: str,
    publication_history_html: str,
) -> None:
    try:
        state = json.loads(publication_state_text)
        history = json.loads(publication_history_text)
        validated_state = validate_publication_state(state, manifest_bytes)
        validate_publication_history(history, validated_state, manifest_bytes)
    except (json.JSONDecodeError, PublicationStateError) as error:
        fail(f"publication artifacts are invalid: {error}")

    events = history["events"]
    if publication_history_html.count('class="publication-history-entry"') != len(
        events
    ):
        fail("publication history page does not render every journal event")
    if 'href="../publication-history.json"' not in publication_history_html:
        fail("publication history page does not link its machine-readable journal")
    if "Earlier outcomes were not reconstructed" not in publication_history_html:
        fail("publication history page does not disclose its honest start")
    if (
        "The next regular attempt runs daily at 13:00 UTC."
        not in publication_history_html
    ):
        fail("publication history page does not name the enforced cadence")

    previous_position = publication_history_html.find(
        'class="publication-history-list"'
    )
    if previous_position < 0:
        fail("publication history page is missing its event list")
    for event in events:
        event_at = str(event["event_at"])
        position = publication_history_html.find(
            f'datetime="{event_at}"', previous_position + 1
        )
        if position <= previous_position:
            fail("publication history page is not newest first")
        previous_position = position
        generated = datetime.fromisoformat(
            str(event["report_generated_at"]).replace("Z", "+00:00")
        ).astimezone(timezone.utc)
        archive_key = generated.strftime("%Y-%m-%dT%H-%M-%SZ")
        archived_manifest_path = ARCHIVE_DIR / archive_key / "evidence-manifest.json"
        if not archived_manifest_path.is_file():
            fail("publication history event does not resolve to an archived report")
        archived_manifest = archived_manifest_path.read_bytes()
        if (
            hashlib.sha256(archived_manifest).hexdigest()
            != event["evidence_manifest_sha256"]
        ):
            fail("publication history event does not match its archived manifest")
        try:
            archived_manifest_data = json.loads(archived_manifest)
        except json.JSONDecodeError:
            fail("publication history archived manifest is invalid JSON")
        if archived_manifest_data.get("generated_at") != event["report_generated_at"]:
            fail("publication history event names the wrong archived report")

    notice_count = html.count('class="publication-notice"')
    if state["outcome"] == "retained":
        if notice_count != 1:
            fail("current page must render one retained-publication notice")
        if 'href="publication-state.json"' not in html:
            fail("retained-publication notice does not link its machine-readable state")
        if 'href="publication-history/"' not in html:
            fail("retained-publication notice does not link recent outcome history")
        if "The next regular attempt runs daily at 13:00 UTC." not in html:
            fail("retained-publication notice does not name the recovery horizon")
        if category_label(state["refusal_category"]) not in html:
            fail("retained-publication notice does not name its safe refusal category")
        if str(state["attempted_at"]) not in html:
            fail("retained-publication notice does not expose its attempt timestamp")
    elif notice_count:
        fail("published report must not render a retained-publication notice")
    if html.count('href="publication-history/"') < 2:
        fail("current page does not make publication history discoverable")


def validate_llms_txt(llms_text: str, archive_dir: Path) -> None:
    if not llms_text.strip():
        fail("llms.txt is empty")
    if not llms_text.startswith("# GRCInsight\n"):
        fail("llms.txt must start with the # GRCInsight heading")
    if "\u2014" in llms_text:
        fail("llms.txt must not contain em-dash characters")
    if contains_virtual_event(llms_text):
        fail("llms.txt must not contain excluded virtual-event promotion markers")

    required_tokens = (
        PUBLIC_SITE_URL,
        f"{PUBLIC_SITE_URL}index.md",
        f"{PUBLIC_SITE_URL}current-findings.json",
        f"{PUBLIC_SITE_URL}control-trends.json",
        f"{PUBLIC_SITE_URL}evidence-manifest.json",
        f"{PUBLIC_SITE_URL}publication-history.json",
        f"{PUBLIC_SITE_URL}publication-state.json",
        "report_plan",
        "https://ricomanifesto.com/llms.txt",
        f"{emitted_origin('SentryDigest')}llms.txt",
        f"{emitted_origin('SentryInsight')}llms.txt",
        f"[Security & GRC Notes]({NEWSLETTER_URL})",
        f"[Security & GRC Notes LLM Context Index]({NEWSLETTER_URL}llms.txt)",
    )
    for token in required_tokens:
        if token not in llms_text:
            fail(f"llms.txt missing required reference: {token}")

    linked_slugs = re.findall(
        rf"{re.escape(PUBLIC_SITE_URL)}archive/(\d{{4}}-\d{{2}}-\d{{2}}T\d{{2}}-\d{{2}}-\d{{2}}Z)/report\.md",
        llms_text,
    )
    expected_slugs: list[str] = []
    if archive_dir.is_dir():
        for report_md in sorted(
            archive_dir.glob("????-??-??T??-??-??Z/report.md"), reverse=True
        ):
            if len(expected_slugs) >= LLMS_ARCHIVE_LIMIT:
                break
            first_line = (
                report_md.read_text(encoding="utf-8").splitlines()[0]
                if report_md.is_file()
                else ""
            )
            if contains_virtual_event(first_line):
                continue
            expected_slugs.append(report_md.parent.name)
    if linked_slugs != expected_slugs:
        fail("llms.txt recent archive links do not match the latest archive issues")


def _paeth_predictor(left: int, up: int, up_left: int) -> int:
    estimate = left + up - up_left
    dist_left = abs(estimate - left)
    dist_up = abs(estimate - up)
    dist_up_left = abs(estimate - up_left)
    if dist_left <= dist_up and dist_left <= dist_up_left:
        return left
    if dist_up <= dist_up_left:
        return up
    return up_left


def _decode_png_rgb_rows(
    data: bytes, *, max_row: int | None = None
) -> tuple[int, int, list[bytearray], int]:
    """Parse and validate a non-interlaced 8-bit RGB/RGBA PNG using stdlib only."""
    if len(data) < len(PNG_SIGNATURE) or data[:8] != PNG_SIGNATURE:
        fail("social-preview.png has an invalid PNG signature")

    offset = 8
    width = 0
    height = 0
    color_type = -1
    saw_ihdr = False
    saw_iend = False
    idat_parts: list[bytes] = []

    while offset < len(data):
        if offset + 12 > len(data):
            fail("social-preview.png contains a truncated PNG chunk")
        chunk_len, chunk_type = struct.unpack(">I4s", data[offset : offset + 8])
        data_start = offset + 8
        data_end = data_start + chunk_len
        crc_end = data_end + 4
        if crc_end > len(data):
            fail(f"social-preview.png chunk {chunk_type!r} exceeds file bounds")
        chunk_data = data[data_start:data_end]
        (expected_crc,) = struct.unpack(">I", data[data_end:crc_end])
        actual_crc = zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            fail(
                f"social-preview.png chunk {chunk_type.decode('ascii', 'replace')} has an invalid CRC"
            )

        if not saw_ihdr:
            if chunk_type != b"IHDR" or chunk_len != 13:
                fail("social-preview.png must begin with a valid 13-byte IHDR chunk")
            (
                width,
                height,
                bit_depth,
                color_type,
                compression,
                filter_method,
                interlace,
            ) = struct.unpack(">IIBBBBB", chunk_data)
            if bit_depth != 8:
                fail(f"social-preview.png must use 8-bit channels (got {bit_depth})")
            if color_type not in {2, 6}:
                fail(
                    f"social-preview.png must be 8-bit RGB or RGBA (got color type {color_type})"
                )
            if compression != 0 or filter_method != 0:
                fail(
                    "social-preview.png uses unsupported PNG compression or filter method"
                )
            if interlace != 0:
                fail("social-preview.png must be non-interlaced")
            saw_ihdr = True
        elif chunk_type == b"IHDR":
            fail("social-preview.png contains duplicate IHDR chunks")
        elif chunk_type == b"IDAT":
            idat_parts.append(chunk_data)
        elif chunk_type == b"IEND":
            if chunk_len != 0:
                fail("social-preview.png IEND chunk must be empty")
            saw_iend = True
            offset = crc_end
            break

        offset = crc_end

    if not saw_ihdr or not saw_iend:
        fail("social-preview.png is missing required IHDR or IEND chunks")
    if offset != len(data):
        fail("social-preview.png has trailing bytes after IEND")
    if not idat_parts:
        fail("social-preview.png has no IDAT image data")

    try:
        raw = zlib.decompress(b"".join(idat_parts))
    except zlib.error as error:
        fail(f"social-preview.png IDAT stream failed decompression: {error}")

    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    row_bytes = stride + 1
    expected_raw_len = height * row_bytes
    if len(raw) != expected_raw_len:
        fail(
            f"social-preview.png decoded payload size {len(raw)} does not match "
            f"expected {expected_raw_len}"
        )

    for row_index in range(height):
        filter_type = raw[row_index * row_bytes]
        if filter_type > 4:
            fail(
                f"social-preview.png row {row_index} uses invalid PNG filter {filter_type}"
            )

    decode_rows = height if max_row is None else min(height, max_row + 1)
    rows: list[bytearray] = []
    prev_row = bytearray(stride)
    paeth = _paeth_predictor

    for row_index in range(decode_rows):
        base = row_index * row_bytes
        filter_type = raw[base]
        src = raw[base + 1 : base + row_bytes]
        curr = bytearray(stride)
        if filter_type == 0:
            curr[:] = src
        elif filter_type == 1:
            for i in range(bpp):
                curr[i] = src[i]
            for i in range(bpp, stride):
                curr[i] = (src[i] + curr[i - bpp]) & 0xFF
        elif filter_type == 2:
            for i in range(stride):
                curr[i] = (src[i] + prev_row[i]) & 0xFF
        elif filter_type == 3:
            for i in range(bpp):
                curr[i] = (src[i] + (prev_row[i] >> 1)) & 0xFF
            for i in range(bpp, stride):
                curr[i] = (src[i] + ((curr[i - bpp] + prev_row[i]) >> 1)) & 0xFF
        else:
            for i in range(bpp):
                curr[i] = (src[i] + prev_row[i]) & 0xFF
            for i in range(bpp, stride):
                curr[i] = (
                    src[i] + paeth(curr[i - bpp], prev_row[i], prev_row[i - bpp])
                ) & 0xFF
        rows.append(curr)
        prev_row = curr

    return width, height, rows, bpp


def validate_social_preview(
    path: Path = SOCIAL_PREVIEW_PNG,
    *,
    min_bytes: int = SOCIAL_PREVIEW_MIN_BYTES,
    max_bytes: int = SOCIAL_PREVIEW_MAX_BYTES,
) -> None:
    if not path.is_file():
        fail(f"missing social preview image: {path.name}")
    data = path.read_bytes()
    byte_size = len(data)
    if byte_size < min_bytes or byte_size > max_bytes:
        fail(
            f"social-preview.png byte size {byte_size} is outside "
            f"allowed range {min_bytes}..{max_bytes}"
        )

    width, height, rows, bpp = _decode_png_rgb_rows(data, max_row=366)
    if (width, height) != (SOCIAL_PREVIEW_WIDTH, SOCIAL_PREVIEW_HEIGHT):
        fail(
            f"social-preview.png dimensions must be {SOCIAL_PREVIEW_WIDTH}x"
            f"{SOCIAL_PREVIEW_HEIGHT} (got {width}x{height})"
        )

    def rgb_at(x: int, y: int) -> tuple[int, int, int]:
        row = rows[y]
        idx = x * bpp
        return row[idx], row[idx + 1], row[idx + 2]

    bg_r, bg_g, bg_b = rgb_at(40, 40)
    if not (bg_r > 235 and bg_g > 230 and bg_b > 215 and bg_r > bg_b + 8):
        fail(
            "social-preview.png background at (40, 40) is not warm archival paper "
            f"(got RGB {(bg_r, bg_g, bg_b)})"
        )

    hdr_r, hdr_g, hdr_b = rgb_at(950, 150)
    if not (hdr_r > 105 and hdr_g < 50 and hdr_b < 55):
        fail(
            "social-preview.png report header block at (950, 150) is not deep burgundy "
            f"(got RGB {(hdr_r, hdr_g, hdr_b)})"
        )

    plate_r = 0
    plate_g = 0
    plate_b = 0
    green_pixels = 0
    luminances: list[float] = []
    for y in range(348, 366):
        row = rows[y]
        for x in range(910, 1071):
            idx = x * bpp
            r, g, b = row[idx], row[idx + 1], row[idx + 2]
            plate_r += r
            plate_g += g
            plate_b += b
            if g > r + 8 and g > b + 8:
                green_pixels += 1
            luminances.append(0.299 * r + 0.587 * g + 0.114 * b)

    sample_count = len(luminances)
    avg_r = plate_r / sample_count
    avg_g = plate_g / sample_count
    avg_b = plate_b / sample_count
    if not (avg_g > avg_r + 8 and avg_g > avg_b + 8) or green_pixels < int(
        sample_count * 0.85
    ):
        fail(
            "social-preview.png chart plate is not forest/moss green "
            f"(mean RGB {(round(avg_r, 1), round(avg_g, 1), round(avg_b, 1))})"
        )

    mean_luma = sum(luminances) / sample_count
    variance = sum((val - mean_luma) ** 2 for val in luminances) / sample_count
    if variance <= 4.0:
        fail(
            "social-preview.png chart plate lacks local engraving texture variance "
            f"(variance={variance:.2f})"
        )


def _read_png_ihdr(path: Path) -> tuple[int, int, int, int]:
    """Read (width, height, bit_depth, color_type) from a PNG IHDR chunk."""
    if not path.is_file():
        fail(f"missing PNG asset: {path.name}")
    data = path.read_bytes()
    if len(data) < 33 or data[:8] != PNG_SIGNATURE:
        fail(f"{path.name} has an invalid PNG signature")
    chunk_len, chunk_type = struct.unpack(">I4s", data[8:16])
    if chunk_type != b"IHDR" or chunk_len != 13:
        fail(f"{path.name} must begin with a valid 13-byte IHDR chunk")
    chunk_data = data[16:29]
    (expected_crc,) = struct.unpack(">I", data[29:33])
    actual_crc = zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF
    if actual_crc != expected_crc:
        fail(f"{path.name} IHDR chunk has an invalid CRC")
    width, height, bit_depth, color_type, _compression, _filter, _interlace = (
        struct.unpack(">IIBBBBB", chunk_data)
    )
    return width, height, bit_depth, color_type


def validate_brand_assets(
    *,
    site_icon_svg: Path | None = None,
    asset_icon_svg: Path | None = None,
    site_favicon_ico: Path | None = None,
    asset_favicon_ico: Path | None = None,
    site_apple_touch_icon: Path | None = None,
    asset_apple_touch_icon: Path | None = None,
    lockup_light: Path | None = None,
    lockup_dark: Path | None = None,
    site_social_preview: Path | None = None,
    asset_social_preview: Path | None = None,
    assets_images_dir: Path | None = None,
) -> None:
    resolved_site_icon_svg = (
        site_icon_svg if site_icon_svg is not None else SITE_ICON_SVG
    )
    resolved_site_favicon_ico = (
        site_favicon_ico if site_favicon_ico is not None else SITE_FAVICON_ICO
    )
    resolved_site_apple_touch_icon = (
        site_apple_touch_icon
        if site_apple_touch_icon is not None
        else SITE_APPLE_TOUCH_ICON_PNG
    )
    resolved_site_social_preview = (
        site_social_preview if site_social_preview is not None else SOCIAL_PREVIEW_PNG
    )

    for path in (
        resolved_site_icon_svg,
        resolved_site_favicon_ico,
        resolved_site_apple_touch_icon,
    ):
        if not path.is_file():
            fail(f"missing brand asset: {path.name}")

    site_svg_bytes = resolved_site_icon_svg.read_bytes()
    try:
        svg_text = site_svg_bytes.decode("utf-8")
    except UnicodeDecodeError:
        fail("icon.svg is not valid UTF-8")
    for required_token in (
        'data-mark="editorial-control-keystone"',
        "#11151b",
        "#f1eee7",
        "#e2b455",
    ):
        if required_token not in svg_text:
            fail(f"icon.svg is missing required brand mark token: {required_token}")
    for forbidden_token in (
        "#ef4444",
        "#991b1b",
        "<linearGradient",
        "<mask",
        "<text",
    ):
        if forbidden_token in svg_text:
            fail(f"icon.svg contains forbidden token: {forbidden_token}")

    site_ico_bytes = resolved_site_favicon_ico.read_bytes()
    if not site_ico_bytes.startswith(ICO_THREE_FRAME_HEADER):
        fail("favicon.ico must be a 3-image ICO header")

    site_apple_bytes = resolved_site_apple_touch_icon.read_bytes()
    apple_ihdr = _read_png_ihdr(resolved_site_apple_touch_icon)
    if apple_ihdr != (180, 180, 8, 2):
        fail(
            "apple-touch-icon.png must have 180x180 8-bit RGB IHDR "
            f"(got {apple_ihdr})"
        )

    explicit_asset_overrides = any(
        override is not None
        for override in (
            asset_icon_svg,
            asset_favicon_ico,
            asset_apple_touch_icon,
            lockup_light,
            lockup_dark,
            asset_social_preview,
        )
    )
    resolved_assets_dir = (
        assets_images_dir if assets_images_dir is not None else ASSETS_IMAGES_DIR
    )
    if not explicit_asset_overrides and not resolved_assets_dir.is_dir():
        return

    resolved_asset_icon_svg = (
        asset_icon_svg
        if asset_icon_svg is not None
        else resolved_assets_dir / "icon.svg"
    )
    resolved_asset_favicon_ico = (
        asset_favicon_ico
        if asset_favicon_ico is not None
        else resolved_assets_dir / "favicon.ico"
    )
    resolved_asset_apple_touch_icon = (
        asset_apple_touch_icon
        if asset_apple_touch_icon is not None
        else resolved_assets_dir / "apple-touch-icon.png"
    )
    resolved_lockup_light = (
        lockup_light
        if lockup_light is not None
        else resolved_assets_dir / "logo-lockup-light.png"
    )
    resolved_lockup_dark = (
        lockup_dark
        if lockup_dark is not None
        else resolved_assets_dir / "logo-lockup-dark.png"
    )
    resolved_asset_social_preview = (
        asset_social_preview
        if asset_social_preview is not None
        else resolved_assets_dir / "social-preview.png"
    )

    for path in (
        resolved_asset_icon_svg,
        resolved_asset_favicon_ico,
        resolved_asset_apple_touch_icon,
        resolved_lockup_light,
        resolved_lockup_dark,
        resolved_site_social_preview,
        resolved_asset_social_preview,
    ):
        if not path.is_file():
            fail(f"missing brand asset: {path.name}")

    if site_svg_bytes != resolved_asset_icon_svg.read_bytes():
        fail("site/static/icon.svg does not match assets/images/icon.svg")
    if site_ico_bytes != resolved_asset_favicon_ico.read_bytes():
        fail("site/static/favicon.ico does not match assets/images/favicon.ico")
    if site_apple_bytes != resolved_asset_apple_touch_icon.read_bytes():
        fail(
            "site/static/apple-touch-icon.png does not match "
            "assets/images/apple-touch-icon.png"
        )

    for label, lockup_path in (
        ("logo-lockup-light.png", resolved_lockup_light),
        ("logo-lockup-dark.png", resolved_lockup_dark),
    ):
        lockup_ihdr = _read_png_ihdr(lockup_path)
        if lockup_ihdr != (880, 176, 8, 6):
            fail(f"{label} must have 880x176 8-bit RGBA IHDR (got {lockup_ihdr})")

    if (
        resolved_site_social_preview.read_bytes()
        != resolved_asset_social_preview.read_bytes()
    ):
        fail(
            "assets/images/social-preview.png does not match "
            "site/static/social-preview.png"
        )


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Validate published report evidence")
    parser.add_argument(
        "--require-current-contract",
        action="store_true",
        help="Reject legacy contracts when publishing a new report",
    )
    args = parser.parse_args()
    html = read_text(INDEX_HTML)
    markdown = read_text(INDEX_MD)
    llms_txt_text = read_text(LLMS_TXT)
    if not ROBOTS_TXT.is_file():
        fail(f"missing {ROBOTS_TXT.relative_to(REPO_ROOT)}")
    robots_txt_bytes = ROBOTS_TXT.read_bytes()
    sitemap_xml = read_text(SITEMAP_XML)
    app_js = read_text(APP_JS)
    renderer_js = read_text(RENDERER_JS)
    style_css = read_text(STYLE_CSS)
    archive_html = read_text(ARCHIVE_INDEX)
    evidence_manifest_text = read_text(EVIDENCE_MANIFEST)
    current_findings_text = read_text(CURRENT_FINDINGS)
    control_trends_text = read_text(CONTROL_TRENDS)
    publication_state_text = read_text(PUBLICATION_STATE)
    publication_history_text = read_text(PUBLICATION_HISTORY)
    publication_history_html = read_text(PUBLICATION_HISTORY_INDEX)

    validate_site_identity(html, sitemap_xml, archive_dir=ARCHIVE_DIR)
    validate_robots_txt(robots_txt_bytes)
    validate_secondary_page_identity(archive_html, publication_history_html)
    validate_social_preview(SOCIAL_PREVIEW_PNG)
    validate_brand_assets()

    # The page loads the shared style and small controller; the canonical
    # renderer stays shipped as a static asset and is lazy-loaded only when
    # client-side Markdown recovery is needed.
    for asset in (
        "static/style.css",
        "static/app.js",
    ):
        if asset not in html:
            fail(f"index.html does not reference {asset}")
    if '<script src="static/renderer.js">' in html:
        fail("index.html should lazy-load static/renderer.js instead of a synchronous script tag")
    if "static/renderer.js" not in app_js:
        fail("app.js does not lazy-load static/renderer.js for fallback rendering")

    # The operator workspace modules were removed; keep them gone.
    for removed in ("static/metadata.js", "static/filters.js", "static/archive.js"):
        if removed in html:
            fail(f"index.html still references removed module {removed}")
    for removed_module in ("metadata.js", "filters.js", "archive.js", "tags.js"):
        if (SITE_DIR / "static" / removed_module).exists():
            fail(f"removed module still present: static/{removed_module}")

    # index.md must be a valid, public-safe report.
    lines = [line.strip() for line in markdown.splitlines() if line.strip()]
    if not lines:
        fail("index.md is empty")
    if not lines[0].startswith("# "):
        fail("index.md must start with a top-level report title")
    generated_lines = [line for line in lines[:5] if line.startswith("**Generated:**")]
    if len(generated_lines) != 1:
        fail("index.md must include exactly one Generated line near the top")
    h1_count = sum(
        1 for line in lines if line.startswith("# ") and not line.startswith("## ")
    )
    if h1_count != 1:
        fail("index.md must contain exactly one top-level report title")
    validate_required_report_sections(markdown, "index.md")
    forbidden_sections = {
        normalize_label_text(line)
        for line in lines
        if normalize_label_text(line) in FORBIDDEN_REPORT_SECTION_LABELS
    }
    if forbidden_sections:
        fail(
            "index.md contains unsupported report section: "
            + ", ".join(sorted(forbidden_sections))
        )
    if "Temporary placeholder" in markdown or "Temporary Outline" in markdown:
        fail("index.md still contains temporary placeholder content")
    metadata = report_metadata(markdown)
    missing_metadata = REQUIRED_PUBLIC_METADATA - metadata.keys()
    if missing_metadata:
        fail(
            "index.md missing public provenance metadata: "
            + ", ".join(sorted(missing_metadata))
        )
    if metadata["analysis mode"].lower() != "model-backed":
        fail("index.md analysis mode must be Model-backed")
    if not re.fullmatch(r"\d+", metadata["articles analyzed"]):
        fail("index.md Articles Analyzed must be an integer")
    if not any(
        has_http_scheme(destination)
        for _, _, _, destination in markdown_links(metadata["source"])
    ):
        fail("index.md Source metadata must be a linked feed")
    validated_manifest = validate_evidence_manifest(
        markdown,
        metadata,
        evidence_manifest_text,
        require_current_schema=True,
        require_current_contract=args.require_current_contract,
    )
    validate_current_findings(
        current_findings_text,
        markdown,
        metadata,
        validated_manifest,
    )
    validate_control_trends(
        control_trends_text,
        metadata,
        archive_html,
    )
    validate_publication_surface(
        html,
        EVIDENCE_MANIFEST.read_bytes(),
        publication_state_text,
        publication_history_text,
        publication_history_html,
    )
    forbidden_label = find_public_report_forbidden_label(markdown)
    if forbidden_label:
        fail(f"index.md contains public report forbidden label: {forbidden_label}")
    reader_defect = find_reader_surface_defect(markdown, manifest=validated_manifest)
    if reader_defect:
        fail(f"index.md contains reader-surface defect: {reader_defect}")
    integrity_failure = find_public_report_integrity_failure(markdown)
    if integrity_failure:
        fail(f"index.md contains report-integrity failure: {integrity_failure}")

    generated_at = metadata["generated"]
    try:
        generated = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
        if generated.tzinfo is None:
            generated = generated.replace(tzinfo=timezone.utc)
        generated = generated.astimezone(timezone.utc)
    except ValueError:
        fail("index.md Generated metadata must be an ISO timestamp")
    archive_key = generated.strftime("%Y-%m-%dT%H-%M-%SZ")
    archived_markdown = read_text(ARCHIVE_DIR / archive_key / "report.md")
    archived_manifest = read_text(ARCHIVE_DIR / archive_key / "evidence-manifest.json")
    if archived_markdown.rstrip() != markdown.rstrip():
        fail("current report does not match its timestamped archive snapshot")
    if archived_manifest != evidence_manifest_text:
        fail("current evidence manifest does not match its archived snapshot")
    validate_archive_history(ARCHIVE_DIR, archive_html)
    validate_archive_metadata_uniqueness(ARCHIVE_DIR)
    validate_llms_txt(llms_txt_text, ARCHIVE_DIR)
    if 'href="archive/"' not in html or 'href="index.md"' not in html:
        fail("index.html is missing report archive or Markdown navigation")
    if 'data-prerendered="true"' not in html:
        fail("index.html does not contain pre-rendered report content")
    if 'class="card report-provenance"' not in html:
        fail("index.html does not render the report provenance card")
    if 'href="evidence-manifest.json"' not in html:
        fail("index.html does not link the machine-readable evidence manifest")
    if 'class="provenance-explanation"' not in html:
        fail(
            "index.html does not explain requested-route and authoring-model provenance"
        )

    # The page controller routes rendering through the canonical renderer.
    if 'href="$2"' in app_js:
        fail("app.js renders Markdown links without URL sanitization")
    if "window.GRCInsightRenderer" not in app_js:
        fail("app.js does not use the canonical renderer")
    if "renderer.renderReportDocument" not in app_js:
        fail("app.js does not render through renderer.renderReportDocument")
    for inline_catalog in (
        "const frameworks =",
        "const regulations =",
        "const risks =",
    ):
        if inline_catalog in app_js:
            fail(f"app.js still defines an inline tag catalog: {inline_catalog}")
    for removed_global in (
        "GRCInsightMetadata",
        "GRCInsightFilters",
        "GRCInsightArchive",
    ):
        if removed_global in app_js:
            fail(f"app.js still references removed module global: {removed_global}")

    # The renderer owns Markdown rendering and URL sanitization.
    for export in (
        "window.GRCInsightRenderer",
        "function renderMarkdown",
        "function renderReportDocument",
        "function sanitizeMarkdownUrl",
        "function normalizeReportMarkdown",
    ):
        if export not in renderer_js:
            fail(f"renderer.js missing canonical export: {export}")
    if 'rel="noopener"' not in renderer_js:
        fail("renderer.js missing safe-link rel=noopener guard")
    for renderer_contract in (
        "renderEvidenceAffordances",
        "evidence-manifest.json",
        "View in SentryDigest",
        "Authoring model",
        "Requested route",
        "Source issue",
        "The requested route is the OpenRouter",
        "the authoring model is the upstream model attested",
    ):
        if renderer_contract not in renderer_js:
            fail(f"renderer.js missing provenance contract: {renderer_contract}")

    if "toLocaleDateString('en-US'" not in app_js or "timeZone: 'UTC'" not in app_js:
        fail("app.js does not format report dates in canonical English UTC")
    if 'class="brand-kicker">GRCInsight</span>' not in html:
        fail("index.html is missing the GRCInsight editorial masthead")
    if html.count('id="mobileToc"') != 1:
        fail("index.html must expose exactly one mobile section index")
    for retired_markup in (
        'id="progress"',
        'id="topbarLinks"',
        'class="reference-legend"',
        'class="shortcuts"',
        'id="copyStatus"',
        'id="backToTop"',
        "static/tags.js",
    ):
        if retired_markup in html:
            fail(f"index.html still exposes retired dashboard markup: {retired_markup}")
    for retired_behavior in (
        "window.GRCInsightTags",
        "highlightPills",
        "buildTopbar",
        "collapse-toggle",
        "copy-link",
        "cardCollapsed",
    ):
        if retired_behavior in app_js:
            fail(f"app.js still exposes retired dashboard behavior: {retired_behavior}")
    if "prefers-color-scheme: dark" not in app_js:
        fail("app.js must honor prefers-color-scheme: dark when no theme is saved")
    if 'meta[name="theme-color"]' not in app_js:
        fail("app.js must keep meta[name=theme-color] synchronized with the active theme")
    for generic_finish in (
        "linear-gradient(",
        "box-shadow:",
        "font-size: 11px",
        "font-size: 12px",
        ".card.collapsed",
        "body.light",
    ):
        if generic_finish in style_css:
            fail(
                f"style.css still contains retired dashboard styling: {generic_finish}"
            )
    if "--paper: #f7f3ea" not in style_css or "body.dark" not in style_css:
        fail("style.css does not provide a light editorial default with dark opt-in")
    if 'font-family: Georgia, "Times New Roman", serif' not in style_css:
        fail("style.css is missing the editorial heading type family")
    for style_contract in (
        ".evidence-note",
        ".evidence-inline",
        ".evidence-label",
        ".digest-handoff",
        ".manifest-link",
        ".provenance-explanation",
        ".publication-notice",
        ".publication-history-shell",
        ".publication-history-entry",
        ".archive-context",
    ):
        if style_contract not in style_css:
            fail(f"style.css is missing provenance style: {style_contract}")

    print("site report check passed")


if __name__ == "__main__":
    main()
