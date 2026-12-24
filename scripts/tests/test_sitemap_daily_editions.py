"""Contract tests for rolling 30-day daily-representative site/sitemap.xml."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "agent"))

import build_site  # noqa: E402
import build_static_artifact  # noqa: E402
import check_site_report  # noqa: E402
from public_site import emitted_origin  # noqa: E402

NS = {"s": build_site.SITEMAP_NAMESPACE}
ORIGIN = emitted_origin("GRCInsight")
ROOT_URLS = [
    ORIGIN,
    f"{ORIGIN}archive/",
    f"{ORIGIN}publication-history/",
]


def _parse_url_entries(xml_text: str) -> list[tuple[str, str | None, str | None]]:
    root = ET.fromstring(xml_text)
    rows: list[tuple[str, str | None, str | None]] = []
    for url_el in root.findall("s:url", NS):
        loc = url_el.findtext("s:loc", default="", namespaces=NS)
        lastmod = url_el.findtext("s:lastmod", default=None, namespaces=NS)
        changefreq = url_el.findtext("s:changefreq", default=None, namespaces=NS)
        rows.append((loc, lastmod, changefreq))
    return rows


def _write_archive_edition(archive_dir: Path, ts: datetime) -> str:
    slug = build_site.archive_slug(ts.astimezone(timezone.utc))
    edition_dir = archive_dir / slug
    edition_dir.mkdir(parents=True, exist_ok=True)
    (edition_dir / "index.html").write_text("<html><body>archived</body></html>\n", encoding="utf-8")
    return slug


def _build_sitemap_from_entries(
    entries: list[tuple[str, str | None, str | None]],
) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<urlset xmlns="{build_site.SITEMAP_NAMESPACE}">',
    ]
    for loc, lastmod, changefreq in entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{loc}</loc>")
        if lastmod is not None:
            lines.append(f"    <lastmod>{lastmod}</lastmod>")
        if changefreq is not None:
            lines.append(f"    <changefreq>{changefreq}</changefreq>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def test_select_daily_editions_picks_latest_utc_timestamp_per_day():
    day2_early = datetime(2026, 12, 23, 3, 29, 15, tzinfo=timezone.utc)
    day2_mid = datetime(2026, 12, 23, 9, 30, 27, tzinfo=timezone.utc)
    day2_late = datetime(2026, 12, 23, 19, 33, 40, tzinfo=timezone.utc)
    day1_early = datetime(2026, 12, 22, 1, 10, 0, tzinfo=timezone.utc)
    day1_late = datetime(2026, 12, 22, 21, 5, 55, tzinfo=timezone.utc)

    editions = [
        (build_site.archive_slug(day2_early), day2_early),
        (build_site.archive_slug(day1_late), day1_late),
        (build_site.archive_slug(day2_late), day2_late),
        (build_site.archive_slug(day1_early), day1_early),
        (build_site.archive_slug(day2_mid), day2_mid),
    ]
    selected = build_site.select_daily_sitemap_editions(editions)
    assert selected == [
        ("2026-12-23T19-33-40Z", "2026-12-23"),
        ("2026-12-22T21-05-55Z", "2026-12-22"),
    ]

    # Equal-timestamp tie-breaking selects slug descending deterministically.
    tie_ts = datetime(2026, 12, 23, 12, 0, 0, tzinfo=timezone.utc)
    tied = build_site.select_daily_sitemap_editions(
        [
            ("2026-12-23T12-00-00Z-a", tie_ts),
            ("2026-12-23T12-00-00Z-b", tie_ts),
        ]
    )
    assert tied == [("2026-12-23T12-00-00Z-b", "2026-12-23")]

    # Rendered XML drops earlier same-day siblings and sets root <lastmod> to max_utc_date.
    xml_text = build_site.sitemap_xml(editions)
    parsed = _parse_url_entries(xml_text)
    assert parsed == [
        (ROOT_URLS[0], "2026-12-23", "daily"),
        (ROOT_URLS[1], "2026-12-23", "daily"),
        (ROOT_URLS[2], "2026-12-23", "daily"),
        (f"{ORIGIN}archive/2026-12-23T19-33-40Z/", "2026-12-23", None),
        (f"{ORIGIN}archive/2026-12-22T21-05-55Z/", "2026-12-22", None),
    ]


def test_sitemap_rolling_30_day_inclusive_utc_window_boundary():
    anchor = datetime(2026, 12, 23, 18, 0, 0, tzinfo=timezone.utc)
    # 35 consecutive UTC days: days 0..29 (30 inclusive) included, days 30..34 excluded.
    editions = []
    for day_offset in range(35):
        ts = anchor - timedelta(days=day_offset)
        editions.append((build_site.archive_slug(ts), ts))

    xml_text = build_site.sitemap_xml(editions)
    parsed = _parse_url_entries(xml_text)

    assert len(parsed) == 33
    assert [loc for loc, _, _ in parsed[:3]] == ROOT_URLS
    assert all(lastmod == "2026-12-23" and freq == "daily" for _, lastmod, freq in parsed[:3])

    archive_locs = [loc for loc, _, _ in parsed[3:]]
    archive_dates = [lastmod for _, lastmod, _ in parsed[3:]]
    assert len(archive_locs) == 30
    assert archive_dates[0] == "2026-12-23"
    assert archive_dates[-1] == "2026-11-24"  # max_utc_date - 29 days included
    assert all("2026-11-23" not in loc for loc in archive_locs)  # max_utc_date - 30 days excluded
    assert archive_dates == sorted(archive_dates, reverse=True)


def test_sitemap_empty_archive_fallback(tmp_path):
    xml_text = build_site.sitemap_xml([])
    parsed = _parse_url_entries(xml_text)
    assert parsed == [
        (ROOT_URLS[0], None, "daily"),
        (ROOT_URLS[1], None, "daily"),
        (ROOT_URLS[2], None, "daily"),
    ]

    empty_archive = tmp_path / "archive"
    empty_archive.mkdir()
    check_site_report.validate_sitemap_xml(xml_text, archive_dir=empty_archive)

    with_bad_lastmod = _build_sitemap_from_entries(
        [(url, "2026-12-23", "daily") for url in ROOT_URLS]
    )
    with pytest.raises(SystemExit, match="must omit <lastmod>"):
        check_site_report.validate_sitemap_xml(with_bad_lastmod, archive_dir=empty_archive)


def test_build_site_check_detects_stale_sitemap_xml(tmp_path, monkeypatch):
    site_dir = tmp_path / "site"
    archive_dir = site_dir / "archive"
    archive_dir.mkdir(parents=True)

    markdown = (
        "# GRC Intelligence Report - 2026-12-23\n"
        "**Generated:** 2026-12-23T19:33:40Z\n\n"
        "## Executive Summary\nSummary text.\n\n"
        "## Source Highlights\n- [Item](https://example.test/item)\n"
    )
    manifest_payload = {
        "schema_version": 3,
        "generated_at": "2026-12-23T19:33:40Z",
        "sources": [{"title": "Item", "url": "https://example.test/item"}],
    }
    manifest_bytes = (json.dumps(manifest_payload, indent=2) + "\n").encode("utf-8")
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()

    (site_dir / "index.md").write_text(markdown, encoding="utf-8")
    (site_dir / "index.html").write_text(
        (ROOT / "site" / "index.html").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (site_dir / "evidence-manifest.json").write_bytes(manifest_bytes)
    (site_dir / "publication-state.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "outcome": "published",
                "report_generated_at": "2026-12-23T19:33:40Z",
                "evidence_manifest_sha256": manifest_sha,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (site_dir / "publication-history.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "max_entries": 30,
                "history_started_at": "2026-08-14T14:07:22Z",
                "schedule": {"cadence": "daily", "time_utc": "13:00"},
                "events": [
                    {
                        "outcome": "published",
                        "event_at": "2026-12-23T19:34:00Z",
                        "report_generated_at": "2026-12-23T19:33:40Z",
                        "evidence_manifest_sha256": manifest_sha,
                    }
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    snap_dir = archive_dir / "2026-12-23T19-33-40Z"
    snap_dir.mkdir(parents=True)
    (snap_dir / "report.md").write_text(markdown, encoding="utf-8")
    (snap_dir / "evidence-manifest.json").write_bytes(manifest_bytes)

    monkeypatch.setattr(build_site, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(build_site, "SITE_DIR", site_dir)
    monkeypatch.setattr(build_site, "INDEX_MD", site_dir / "index.md")
    monkeypatch.setattr(build_site, "INDEX_HTML", site_dir / "index.html")
    monkeypatch.setattr(build_site, "EVIDENCE_MANIFEST", site_dir / "evidence-manifest.json")
    monkeypatch.setattr(build_site, "CURRENT_FINDINGS", site_dir / "current-findings.json")
    monkeypatch.setattr(build_site, "PUBLICATION_STATE", site_dir / "publication-state.json")
    monkeypatch.setattr(build_site, "PUBLICATION_HISTORY", site_dir / "publication-history.json")
    monkeypatch.setattr(
        build_site, "PUBLICATION_HISTORY_INDEX", site_dir / "publication-history" / "index.html"
    )
    monkeypatch.setattr(build_site, "ARCHIVE_DIR", archive_dir)
    monkeypatch.setattr(build_site, "LLMS_TXT", site_dir / "llms.txt")
    monkeypatch.setattr(build_site, "CONTROL_TRENDS", site_dir / "control-trends.json")
    monkeypatch.setattr(build_site, "SITEMAP_XML", site_dir / "sitemap.xml")
    monkeypatch.setenv(build_site.SITE_BUILD_CACHE_ENV, "off")

    monkeypatch.setattr(sys, "argv", ["build_site.py"])
    build_site.main()
    assert (site_dir / "sitemap.xml").is_file()
    assert "2026-12-23T19-33-40Z" in (site_dir / "sitemap.xml").read_text(encoding="utf-8")

    monkeypatch.setattr(sys, "argv", ["build_site.py", "--check"])
    build_site.main()

    # Make site/sitemap.xml stale and ensure --check fails specifically on it.
    (site_dir / "sitemap.xml").write_text(build_site.sitemap_xml([]), encoding="utf-8")
    with pytest.raises(SystemExit, match=r"stale generated artifact\(s\): site/sitemap\.xml"):
        build_site.main()


def test_check_site_report_rejects_sitemap_defects(tmp_path):
    archive_dir = tmp_path / "archive"
    day2_early = datetime(2026, 12, 23, 9, 0, 0, tzinfo=timezone.utc)
    day2_late = datetime(2026, 12, 23, 19, 30, 0, tzinfo=timezone.utc)
    day1 = datetime(2026, 12, 22, 15, 0, 0, tzinfo=timezone.utc)
    out_of_window = datetime(2026, 11, 23, 12, 0, 0, tzinfo=timezone.utc)

    slug_day2_early = _write_archive_edition(archive_dir, day2_early)
    slug_day2_late = _write_archive_edition(archive_dir, day2_late)
    slug_day1 = _write_archive_edition(archive_dir, day1)
    slug_old = _write_archive_edition(archive_dir, out_of_window)

    valid_xml = build_site.sitemap_xml(build_site.discover_archive_editions(archive_dir))
    check_site_report.validate_sitemap_xml(valid_xml, archive_dir=archive_dir)

    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    check_site_report.validate_site_identity(html, valid_xml, archive_dir=archive_dir)

    root_entries = [(url, "2026-12-23", "daily") for url in ROOT_URLS]

    # Duplicate UTC calendar dates (two intra-day editions from 2026-12-23).
    dup_date_xml = _build_sitemap_from_entries(
        root_entries
        + [
            (f"{ORIGIN}archive/{slug_day2_late}/", "2026-12-23", None),
            (f"{ORIGIN}archive/{slug_day2_early}/", "2026-12-23", None),
            (f"{ORIGIN}archive/{slug_day1}/", "2026-12-22", None),
        ]
    )
    with pytest.raises(SystemExit, match="multiple archive editions for UTC date"):
        check_site_report.validate_sitemap_xml(dup_date_xml, archive_dir=archive_dir)

    # Out-of-window edition (max_utc_date - 30 days).
    out_of_window_xml = _build_sitemap_from_entries(
        root_entries
        + [
            (f"{ORIGIN}archive/{slug_day2_late}/", "2026-12-23", None),
            (f"{ORIGIN}archive/{slug_day1}/", "2026-12-22", None),
            (f"{ORIGIN}archive/{slug_old}/", "2026-11-23", None),
        ]
    )
    with pytest.raises(SystemExit, match="outside the rolling 30-day UTC window"):
        check_site_report.validate_sitemap_xml(out_of_window_xml, archive_dir=archive_dir)

    # Wrong intra-day pick (earlier sibling chosen instead of latest UTC timestamp).
    wrong_intraday_xml = _build_sitemap_from_entries(
        root_entries
        + [
            (f"{ORIGIN}archive/{slug_day2_early}/", "2026-12-23", None),
            (f"{ORIGIN}archive/{slug_day1}/", "2026-12-22", None),
        ]
    )
    with pytest.raises(SystemExit, match="daily representatives"):
        check_site_report.validate_sitemap_xml(wrong_intraday_xml, archive_dir=archive_dir)

    # Unsorted dates (older date listed before newer date).
    unsorted_xml = _build_sitemap_from_entries(
        root_entries
        + [
            (f"{ORIGIN}archive/{slug_day1}/", "2026-12-22", None),
            (f"{ORIGIN}archive/{slug_day2_late}/", "2026-12-23", None),
        ]
    )
    with pytest.raises(SystemExit, match="sorted newest UTC date first"):
        check_site_report.validate_sitemap_xml(unsorted_xml, archive_dir=archive_dir)

    # Missing archive directory on disk.
    missing_slug = "2026-12-21T12-00-00Z"
    missing_dir_xml = _build_sitemap_from_entries(
        root_entries
        + [
            (f"{ORIGIN}archive/{slug_day2_late}/", "2026-12-23", None),
            (f"{ORIGIN}archive/{slug_day1}/", "2026-12-22", None),
            (f"{ORIGIN}archive/{missing_slug}/", "2026-12-21", None),
        ]
    )
    with pytest.raises(SystemExit, match="missing archive edition"):
        check_site_report.validate_sitemap_xml(missing_dir_xml, archive_dir=archive_dir)


def test_workflow_stages_sitemap_xml_in_every_site_git_add():
    assert "sitemap.xml" in build_static_artifact.REQUIRED_FILES

    workflow = (ROOT / ".github" / "workflows" / "generate-report.yml").read_text(encoding="utf-8")
    git_adds = [line.strip() for line in workflow.splitlines() if "git add site/" in line]
    assert len(git_adds) >= 4
    for line in git_adds:
        assert "site/sitemap.xml" in line, line

    site_readme = (ROOT / "site" / "README.md").read_text(encoding="utf-8")
    assert "sitemap.xml" in site_readme
    h2s = re.findall(r"^## (.+)$", site_readme, re.MULTILINE)
    assert h2s == ["Files", "Publication Path", "Review map", "Checks"]
