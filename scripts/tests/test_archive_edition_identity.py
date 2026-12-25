"""Tests for archive edition UTC title/description uniqueness and secondary-page identity."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "agent"))

import build_site  # noqa: E402
import check_site_report  # noqa: E402
from public_site import emitted_origin  # noqa: E402


def _extract_title(html: str) -> str:
    match = re.search(r"<title>(.*?)</title>", html, re.DOTALL)
    assert match is not None
    return match.group(1)


def _extract_description(html: str) -> str:
    match = re.search(r'<meta name="description" content="([^"]*)">', html)
    assert match is not None
    return match.group(1)


def _extract_json_ld(html: str) -> dict:
    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL)
    assert match is not None
    return json.loads(match.group(1))


def _archive_markdown(generated: str, title: str = "GRC Intelligence Report - 2026-12-23") -> str:
    return (
        f"# {title}\n"
        f"**Generated:** {generated}\n\n"
        "## Executive Summary\n"
        "Concise briefing text.\n"
    )


def test_same_day_editions_differing_by_minutes_or_seconds_have_unique_metadata():
    body = '<section class="card"><h3 id="finding-1">Finding</h3></section>'
    editions = [
        "2026-12-23T17:09:42Z",
        "2026-12-23T17:10:42Z",
        "2026-12-23T17:10:43Z",
    ]
    pages = [
        build_site.archive_detail_html(_archive_markdown(ts), report_html=body) for ts in editions
    ]
    titles = [_extract_title(page) for page in pages]
    descriptions = [_extract_description(page) for page in pages]

    assert titles == [
        "GRC Intelligence Report - 2026-12-23 17:09:42 UTC | GRCInsight Archive",
        "GRC Intelligence Report - 2026-12-23 17:10:42 UTC | GRCInsight Archive",
        "GRC Intelligence Report - 2026-12-23 17:10:43 UTC | GRCInsight Archive",
    ]
    assert descriptions == [
        "Archived GRCInsight intelligence report generated December 23, 2026 at 17:09:42 UTC.",
        "Archived GRCInsight intelligence report generated December 23, 2026 at 17:10:42 UTC.",
        "Archived GRCInsight intelligence report generated December 23, 2026 at 17:10:43 UTC.",
    ]
    assert len(set(titles)) == len(editions)
    assert len(set(descriptions)) == len(editions)
    for page, ts in zip(pages, editions):
        assert '<h1 class="title">GRC Intelligence Report - 2026-12-23</h1>' in page
        assert f'<time class="subtitle" datetime="{ts}">Generated December 23, 2026</time>' in page
        assert f'<main class="container archive-report">{body}</main>' in page


def test_archive_edition_normalizes_non_utc_offsets_to_utc():
    body = '<section class="card"><p>Body.</p></section>'

    same_utc_day = build_site.archive_detail_html(
        _archive_markdown("2026-12-23T14:33:40-05:00"),
        report_html=body,
    )
    assert _extract_title(same_utc_day) == (
        "GRC Intelligence Report - 2026-12-23 19:33:40 UTC | GRCInsight Archive"
    )
    assert _extract_description(same_utc_day) == (
        "Archived GRCInsight intelligence report generated December 23, 2026 at 19:33:40 UTC."
    )

    next_utc_day = build_site.archive_detail_html(
        _archive_markdown("2026-12-23T23:33:40-05:00"),
        report_html=body,
    )
    assert _extract_title(next_utc_day) == (
        "GRC Intelligence Report - 2026-12-23 - 2026-12-24 04:33:40 UTC | GRCInsight Archive"
    )
    assert _extract_description(next_utc_day) == (
        "Archived GRCInsight intelligence report generated December 24, 2026 at 04:33:40 UTC."
    )

    positive_offset = build_site.archive_detail_html(
        _archive_markdown(
            "2026-12-24T01:05:09+05:30",
            title="GRC Intelligence Report",
        ),
        report_html=body,
    )
    assert _extract_title(positive_offset) == (
        "GRC Intelligence Report - 2026-12-23 19:35:09 UTC | GRCInsight Archive"
    )
    assert _extract_description(positive_offset) == (
        "Archived GRCInsight intelligence report generated December 23, 2026 at 19:35:09 UTC."
    )


def test_archive_edition_truncates_fractional_seconds_to_whole_utc_seconds():
    body = '<section class="card"><p>Body.</p></section>'
    page = build_site.archive_detail_html(
        _archive_markdown("2026-12-23T19:33:40.999999Z"),
        report_html=body,
    )
    assert _extract_title(page) == (
        "GRC Intelligence Report - 2026-12-23 19:33:40 UTC | GRCInsight Archive"
    )
    assert _extract_description(page) == (
        "Archived GRCInsight intelligence report generated December 23, 2026 at 19:33:40 UTC."
    )
    assert "999999" not in _extract_title(page)
    assert "999999" not in _extract_description(page)


def test_secondary_pages_emit_footer_authorship_and_deterministic_json_ld():
    origin = emitted_origin("GRCInsight")
    generated = datetime(2026, 12, 23, 19, 33, 40, tzinfo=timezone.utc)
    archive_html = build_site.archive_index_html(
        [
            (
                build_site.archive_slug(generated),
                "GRC Intelligence Report - 2026-12-23",
                "2026-12-23T19:33:40Z",
                build_site.display_timestamp(generated),
            )
        ]
    )
    history_html = build_site.publication_history_html(
        {
            "schema_version": 1,
            "max_entries": 30,
            "history_started_at": "2026-08-14T19:25:23Z",
            "schedule": {"cadence": "daily", "time_utc": "13:00"},
            "events": [],
        }
    )

    assert (
        "<span>GRCInsight report archive · A Rico Manifesto project by "
        '<a href="https://ricomanifesto.com/">Michael Rico</a>.</span>' in archive_html
    )
    assert (
        "<span>GRCInsight publication history · A Rico Manifesto project by "
        '<a href="https://ricomanifesto.com/">Michael Rico</a>.</span>' in history_html
    )

    archive_ld = _extract_json_ld(archive_html)
    assert archive_ld == {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Report Archive | GRCInsight",
        "description": "Dated, model-backed GRCInsight intelligence reports.",
        "url": f"{origin}archive/",
        "isPartOf": {
            "@type": "WebSite",
            "name": "GRCInsight",
            "url": origin,
        },
        "author": {
            "@type": "Person",
            "@id": "https://ricomanifesto.com/#michael-rico",
            "name": "Michael Rico",
            "url": "https://ricomanifesto.com/",
            "sameAs": [
                "https://github.com/ricomanifesto",
                "https://www.linkedin.com/in/ricomanifesto",
                "https://x.com/ricomanifesto",
            ],
        },
        "publisher": {
            "@type": "Organization",
            "name": "Rico Manifesto",
            "url": "https://ricomanifesto.com/",
        },
        "sameAs": ["https://github.com/ricomanifesto/GRCInsight"],
    }

    history_ld = _extract_json_ld(history_html)
    assert history_ld == {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "Publication History | GRCInsight",
        "description": "Recent GRCInsight report publication and retention outcomes.",
        "url": f"{origin}publication-history/",
        "isPartOf": {
            "@type": "WebSite",
            "name": "GRCInsight",
            "url": origin,
        },
        "author": {
            "@type": "Person",
            "@id": "https://ricomanifesto.com/#michael-rico",
            "name": "Michael Rico",
            "url": "https://ricomanifesto.com/",
            "sameAs": [
                "https://github.com/ricomanifesto",
                "https://www.linkedin.com/in/ricomanifesto",
                "https://x.com/ricomanifesto",
            ],
        },
        "publisher": {
            "@type": "Organization",
            "name": "Rico Manifesto",
            "url": "https://ricomanifesto.com/",
        },
        "sameAs": ["https://github.com/ricomanifesto/GRCInsight"],
    }

    check_site_report.validate_secondary_page_identity(archive_html, history_html)

    with pytest.raises(SystemExit, match="Michael Rico"):
        check_site_report.validate_secondary_page_identity(
            archive_html.replace("Michael Rico", "Anonymous"),
            history_html,
        )
    with pytest.raises(SystemExit, match="JSON-LD"):
        check_site_report.validate_secondary_page_identity(
            archive_html,
            history_html.replace('"WebPage"', '"Thing"'),
        )


def test_secondary_page_json_ld_escapes_html_script_data_and_line_separators():
    raw_name = "Test <!-- <script> & >"
    raw_description = "Line\u2028Sep\u2029End </script>"
    serialized = build_site._secondary_page_json_ld(
        schema_type="WebPage",
        name=raw_name,
        description=raw_description,
        canonical_url="https://grcinsight.ricomanifesto.com/archive/",
    )

    for forbidden in ("<", ">", "&", "<!--", "<script", "\u2028", "\u2029"):
        assert forbidden not in serialized, f"unescaped {forbidden!r} in JSON-LD"

    decoded = json.loads(serialized)
    assert decoded["name"] == raw_name
    assert decoded["description"] == raw_description


def test_validate_archive_metadata_uniqueness_rejects_missing_time_and_duplicates(
    tmp_path: Path,
):
    archive_dir = tmp_path / "archive"
    body = '<section class="card"><p>Preserved.</p></section>'
    for slug, ts in (
        ("2026-12-23T17-09-42Z", "2026-12-23T17:09:42.123456Z"),
        ("2026-12-23T19-33-40Z", "2026-12-23T19:33:40.654321Z"),
    ):
        snap = archive_dir / slug
        snap.mkdir(parents=True)
        md = _archive_markdown(ts)
        (snap / "report.md").write_text(md, encoding="utf-8")
        (snap / "index.html").write_text(
            build_site.archive_detail_html(md, report_html=body),
            encoding="utf-8",
        )

    check_site_report.validate_archive_metadata_uniqueness(archive_dir)

    second_page = archive_dir / "2026-12-23T19-33-40Z" / "index.html"
    original = second_page.read_text(encoding="utf-8")
    second_page.write_text(
        original.replace("19:33:40 UTC", "17:09:42 UTC", 1),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="page title"):
        check_site_report.validate_archive_metadata_uniqueness(archive_dir)
    second_page.write_text(original, encoding="utf-8")


def test_committed_archive_editions_have_unique_titles_and_descriptions():
    archive_dir = ROOT / "site" / "archive"
    snapshots = sorted(path for path in archive_dir.iterdir() if path.is_dir())
    assert len(snapshots) >= 583
    titles = [
        _extract_title((snap / "index.html").read_text(encoding="utf-8")) for snap in snapshots
    ]
    descriptions = [
        _extract_description((snap / "index.html").read_text(encoding="utf-8"))
        for snap in snapshots
    ]
    assert len(set(titles)) == len(snapshots)
    assert len(set(descriptions)) == len(snapshots)
