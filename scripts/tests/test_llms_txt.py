"""Contract tests for site/llms.txt generation, validation, and alternate discovery links."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "agent"))

import build_site  # noqa: E402
import build_static_artifact  # noqa: E402
import check_site_report  # noqa: E402
from public_site import emitted_origin  # noqa: E402


def _make_archive_tuples(count: int = 12) -> list[tuple[str, str, str, str]]:
    base = datetime(2026, 12, 5, 21, 0, 0, tzinfo=timezone.utc)
    rows: list[tuple[str, str, str, str]] = []
    for offset in range(count):
        ts = base - timedelta(hours=offset)
        slug = build_site.archive_slug(ts)
        rows.append(
            (
                slug,
                f"GRC Intelligence Report - {ts.strftime('%Y-%m-%d')}",
                ts.isoformat().replace("+00:00", "Z"),
                build_site.display_timestamp(ts),
            )
        )
    return rows


def test_llms_txt_lists_required_endpoints_latest_10_archives_and_sibling_llms():
    reports = _make_archive_tuples(12)
    text = build_site.llms_txt(reports)

    assert text.startswith("# GRCInsight\n")
    assert "\u2014" not in text
    assert "[Virtual Event]" not in text

    origin = emitted_origin("GRCInsight")
    assert build_site.NEWSLETTER_URL == "https://newsletter.ricomanifesto.com/"
    newsletter_line = (
        "- [Security & GRC Notes](https://newsletter.ricomanifesto.com/): "
        "Email briefings combining active exploitation, governance shifts, and security radar."
    )
    newsletter_llms_line = (
        "- [Security & GRC Notes LLM Context Index]"
        "(https://newsletter.ricomanifesto.com/llms.txt): "
        "Machine-readable context index for Security & GRC Notes."
    )
    for expected in (
        origin,
        f"{origin}index.md",
        f"{origin}current-findings.json",
        f"{origin}control-trends.json",
        f"{origin}evidence-manifest.json",
        f"{origin}publication-history.json",
        f"{origin}publication-state.json",
        "report_plan",
        "https://ricomanifesto.com/llms.txt",
        f"{emitted_origin('SentryDigest')}llms.txt",
        f"{emitted_origin('SentryInsight')}llms.txt",
        f"{emitted_origin('SentryInsight')}reports/trends.json",
        newsletter_line,
        newsletter_llms_line,
    ):
        assert expected in text, expected
    assert f"{newsletter_line}\n{newsletter_llms_line}" in text

    # Latest 10 archive issues appear newest-first; 11th and 12th do not.
    for slug, _title, _iso, _label in reports[:10]:
        assert f"{origin}archive/{slug}/report.md" in text
    for slug, _title, _iso, _label in reports[10:]:
        assert f"{origin}archive/{slug}/report.md" not in text


def test_llms_txt_strips_em_dashes_and_filters_virtual_events():
    reports = [
        (
            "2026-12-05T21-00-00Z",
            "GRC Intelligence Report \u2014 2026-12-05",
            "2026-12-05T21:00:00Z",
            "December 5, 2026 at 9:00:00 PM UTC",
        ),
        (
            "2026-12-05T20-00-00Z",
            "[Virtual Event] Security Vendor Webinar",
            "2026-12-05T20:00:00Z",
            "December 5, 2026 at 8:00:00 PM UTC",
        ),
    ]
    text = build_site.llms_txt(reports)
    assert "\u2014" not in text
    assert "2026-12-05T21-00-00Z/report.md" in text
    assert "Virtual Event" not in text
    assert "2026-12-05T20-00-00Z/report.md" not in text


def test_root_index_and_archive_detail_emit_expected_alternate_links():
    template = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    markdown = (
        "# GRC Intelligence Report - 2026-12-05\n"
        "**Generated:** 2026-12-05T21:00:00Z\n\n"
        "## Executive Summary\nSummary text.\n\n"
        "## Source Highlights\n- [Item](https://example.test/item)\n"
    )
    rendered_root = build_site.current_index_html(
        template,
        markdown,
        publication_state={"outcome": "published"},
        publication_history={"schedule": {"cadence": "daily", "time_utc": "13:00"}},
        report_html='<section class="card"><h2>Executive Summary</h2></section>',
    )
    # Idempotence: running twice produces exactly one copy of each alternate link.
    rendered_again = build_site.current_index_html(
        rendered_root,
        markdown,
        publication_state={"outcome": "published"},
        publication_history={"schedule": {"cadence": "daily", "time_utc": "13:00"}},
        report_html='<section class="card"><h2>Executive Summary</h2></section>',
    )
    alt_md = '<link rel="alternate" type="text/markdown" href="/index.md" title="Markdown Twin">'
    alt_archive_md = (
        '<link rel="alternate" type="text/markdown" href="report.md" title="Markdown Twin">'
    )
    alt_llms = '<link rel="alternate" type="text/plain" href="/llms.txt" title="LLM Context Index">'
    assert rendered_root.count(alt_md) == 1
    assert rendered_root.count(alt_llms) == 1
    assert rendered_root.count(f'href="{build_site.NEWSLETTER_URL}"') == 1
    assert rendered_root.count("Security &amp; GRC Notes</a>") == 1
    assert f'href="{emitted_origin("SentryDigest")}">SentryDigest</a>' in rendered_root
    assert f'href="{emitted_origin("SentryInsight")}">SentryInsight</a>' in rendered_root
    assert rendered_again == rendered_root

    archived_html = build_site.archive_detail_html(
        markdown,
        report_html='<section class="card"><h2>Executive Summary</h2></section>',
    )
    assert alt_md not in archived_html
    assert archived_html.count(alt_archive_md) == 1
    assert archived_html.count(alt_llms) == 1
    assert build_site.NEWSLETTER_URL not in archived_html


def test_validate_llms_txt_accepts_valid_and_rejects_defects(tmp_path):
    archive_dir = tmp_path / "archive"
    reports = _make_archive_tuples(3)
    for slug, title, iso, _label in reports:
        snap = archive_dir / slug
        snap.mkdir(parents=True)
        (snap / "report.md").write_text(f"# {title}\n**Generated:** {iso}\n", encoding="utf-8")

    valid_text = build_site.llms_txt(reports)
    check_site_report.validate_llms_txt(valid_text, archive_dir)

    with pytest.raises(SystemExit, match="em-dash"):
        check_site_report.validate_llms_txt(valid_text + "\nNote \u2014 bad\n", archive_dir)

    with pytest.raises(SystemExit, match="virtual-event"):
        check_site_report.validate_llms_txt(valid_text + "\n[Virtual Event] promo\n", archive_dir)

    with pytest.raises(SystemExit, match="current-findings.json"):
        check_site_report.validate_llms_txt(
            valid_text.replace("current-findings.json", "other.json"), archive_dir
        )

    with pytest.raises(SystemExit, match="control-trends.json"):
        check_site_report.validate_llms_txt(
            valid_text.replace("control-trends.json", "other.json"), archive_dir
        )

    with pytest.raises(SystemExit, match="archive"):
        check_site_report.validate_llms_txt(
            valid_text.replace(reports[0][0], "1999-01-01T00-00-00Z"), archive_dir
        )

    with pytest.raises(SystemExit, match="Security & GRC Notes"):
        check_site_report.validate_llms_txt(
            valid_text.replace(build_site.NEWSLETTER_URL, "https://example.invalid/"),
            archive_dir,
        )

    with pytest.raises(SystemExit, match=r"newsletter\.ricomanifesto\.com/llms\.txt"):
        check_site_report.validate_llms_txt(
            valid_text.replace(
                f"{build_site.NEWSLETTER_URL}llms.txt",
                "https://example.invalid/llms.txt",
            ),
            archive_dir,
        )


def test_validate_site_identity_requires_alternate_links():
    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    sitemap = (ROOT / "site" / "sitemap.xml").read_text(encoding="utf-8")
    alt_md = '<link rel="alternate" type="text/markdown" href="/index.md" title="Markdown Twin">'
    alt_llms = '<link rel="alternate" type="text/plain" href="/llms.txt" title="LLM Context Index">'

    check_site_report.validate_site_identity(html, sitemap)
    with pytest.raises(SystemExit, match="Markdown Twin"):
        check_site_report.validate_site_identity(html.replace(alt_md, ""), sitemap)
    with pytest.raises(SystemExit, match="LLM Context Index"):
        check_site_report.validate_site_identity(html.replace(alt_llms, ""), sitemap)
    with pytest.raises(SystemExit, match="newsletter.ricomanifesto.com"):
        check_site_report.validate_site_identity(
            html.replace(build_site.NEWSLETTER_URL, "https://example.invalid/"), sitemap
        )


def test_llms_txt_is_required_in_static_artifact_workflow_and_site_readme():
    assert "llms.txt" in build_static_artifact.REQUIRED_FILES

    workflow = (ROOT / ".github" / "workflows" / "generate-report.yml").read_text(encoding="utf-8")
    git_adds = [line.strip() for line in workflow.splitlines() if "git add site/" in line]
    assert len(git_adds) >= 4
    for line in git_adds:
        assert "site/llms.txt" in line

    site_readme = (ROOT / "site" / "README.md").read_text(encoding="utf-8")
    assert "llms.txt" in site_readme
    h2s = re.findall(r"^## (.+)$", site_readme, re.MULTILINE)
    assert h2s == ["Files", "Publication Path", "Review map", "Checks"]
