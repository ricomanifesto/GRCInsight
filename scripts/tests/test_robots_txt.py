"""Contract tests for site/robots.txt and canonical author JSON-LD binding."""

from __future__ import annotations

import hashlib
import json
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

ORIGIN = emitted_origin("GRCInsight")
EXPECTED_ROBOTS_TXT = (
    "User-agent: *\n"
    "Allow: /\n"
    "\n"
    f"Sitemap: {ORIGIN}sitemap.xml\n"
)
EXPECTED_AUTHOR = {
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


def _extract_json_ld(html: str) -> dict:
    match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL
    )
    assert match is not None
    return json.loads(match.group(1))


def test_robots_txt_emits_exact_utf8_directives():
    content = build_site.robots_txt()
    assert content == EXPECTED_ROBOTS_TXT
    assert content.endswith("\n")
    check_site_report.validate_robots_txt(content)
    check_site_report.validate_robots_txt(content.encode("utf-8"))
    # RFC 9309 inline comments and shared consecutive User-agent lines are accepted.
    check_site_report.validate_robots_txt(
        "User-agent: Googlebot # shared group\n"
        "User-agent: * # wildcard\n"
        "Allow: / # all public routes\n"
        "\n"
        f"Sitemap: {ORIGIN}sitemap.xml # canonical\n"
    )


@pytest.mark.parametrize(
    ("payload", "pattern"),
    [
        (b"", "empty"),
        (b"   \n\t\n", "empty"),
        (b"\xff\xfeUser-agent: *\n", "not valid UTF-8"),
        (
            f"Allow: /\nSitemap: {ORIGIN}sitemap.xml\n",
            r"before User-agent",
        ),
        (
            f"Disallow: /\nUser-agent: *\nAllow: /\nSitemap: {ORIGIN}sitemap.xml\n",
            r"before User-agent",
        ),
        (
            f"User-agent: Googlebot\nAllow: /\n\nSitemap: {ORIGIN}sitemap.xml\n",
            r"User-agent: \*",
        ),
        (
            f"User-agent: *\nSitemap: {ORIGIN}sitemap.xml\n",
            r"Allow: /",
        ),
        (
            "User-agent: Googlebot\n"
            "Allow: /\n"
            "\n"
            "User-agent: *\n"
            "\n"
            f"Sitemap: {ORIGIN}sitemap.xml\n",
            r"User-agent: \* group missing required directive: Allow: /",
        ),
        (
            "User-agent: Googlebot\n"
            "Allow: /\n"
            "User-agent: *\n"
            f"Sitemap: {ORIGIN}sitemap.xml\n",
            r"User-agent: \* group missing required directive: Allow: /",
        ),
        (
            "User-agent: *\nAllow: /\n",
            r"Sitemap:",
        ),
        (
            "User-agent: *\nAllow: /\n\nSitemap: https://example.invalid/sitemap.xml\n",
            r"exactly one canonical Sitemap",
        ),
        (
            "User-agent: *\n"
            "Allow: /\n"
            "\n"
            f"Sitemap: {ORIGIN}sitemap.xml\n"
            "Sitemap: https://evil.example/sitemap.xml\n",
            r"exactly one canonical Sitemap",
        ),
        (
            "User-agent: *\n"
            "Allow: /\n"
            "\n"
            f"Sitemap: {ORIGIN}sitemap.xml\n"
            f"Sitemap: {ORIGIN}sitemap.xml\n",
            r"exactly one canonical Sitemap",
        ),
        (
            f"User-agent: *\nDisallow: /\nAllow: /\nSitemap: {ORIGIN}sitemap.xml\n",
            r"must not disallow public routes: Disallow: /",
        ),
        (
            f"User-agent: *\ndisallow: / # block all\nAllow: /\nSitemap: {ORIGIN}sitemap.xml\n",
            r"must not disallow public routes: Disallow: /",
        ),
        (
            f"User-agent: *\nAllow: /\nDisallow: /*\nSitemap: {ORIGIN}sitemap.xml\n",
            r"must not disallow public routes: Disallow: /\*",
        ),
        (
            f"User-agent: *\nAllow: /\nDisallow: /archive/\nSitemap: {ORIGIN}sitemap.xml\n",
            r"must not disallow public routes: Disallow: /archive/",
        ),
        (
            f"User-agent: *\nAllow: /\nDisallow: /?*\nSitemap: {ORIGIN}sitemap.xml\n",
            r"must not disallow public routes: Disallow: /\?\*",
        ),
        (
            "User-agent: Googlebot\n"
            "Disallow: /archive/\n"
            "\n"
            "User-agent: *\n"
            "Allow: /\n"
            "\n"
            f"Sitemap: {ORIGIN}sitemap.xml\n",
            r"must not disallow public routes: Disallow: /archive/",
        ),
        (
            f"User-agent: *\nAllow: /\nCrawl-delay: 10\nSitemap: {ORIGIN}sitemap.xml\n",
            r"unsupported directive: Crawl-delay",
        ),
        (
            f"User-agent: *\nAllow: /\nnot-a-directive\nSitemap: {ORIGIN}sitemap.xml\n",
            r"malformed directive",
        ),
        (
            f"User-agent:\nAllow: /\nSitemap: {ORIGIN}sitemap.xml\n",
            r"empty User-agent",
        ),
        (
            f"User-agent: *\nAllow:\nSitemap: {ORIGIN}sitemap.xml\n",
            r"empty Allow",
        ),
    ],
)
def test_validate_robots_txt_rejects_defects(payload, pattern):
    with pytest.raises(SystemExit, match=pattern):
        check_site_report.validate_robots_txt(payload)


def test_build_site_check_detects_stale_and_missing_robots_txt(tmp_path, monkeypatch):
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
    monkeypatch.setattr(build_site, "ROBOTS_TXT", site_dir / "robots.txt")
    monkeypatch.setattr(build_site, "SITEMAP_XML", site_dir / "sitemap.xml")
    monkeypatch.setenv(build_site.SITE_BUILD_CACHE_ENV, "off")

    monkeypatch.setattr(sys, "argv", ["build_site.py"])
    build_site.main()
    assert (site_dir / "robots.txt").read_text(encoding="utf-8") == EXPECTED_ROBOTS_TXT

    monkeypatch.setattr(sys, "argv", ["build_site.py", "--check"])
    build_site.main()

    (site_dir / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    with pytest.raises(SystemExit, match=r"stale generated artifact\(s\): site/robots\.txt"):
        build_site.main()

    (site_dir / "robots.txt").unlink()
    with pytest.raises(SystemExit, match=r"stale generated artifact\(s\): site/robots\.txt"):
        build_site.main()


def test_robots_txt_is_required_staged_in_workflow_and_documented():
    assert "robots.txt" in build_static_artifact.REQUIRED_FILES

    workflow = (ROOT / ".github" / "workflows" / "generate-report.yml").read_text(
        encoding="utf-8"
    )
    git_adds = [line.strip() for line in workflow.splitlines() if "git add site/" in line]
    assert len(git_adds) >= 4
    for line in git_adds:
        assert "site/robots.txt" in line, line

    site_readme = (ROOT / "site" / "README.md").read_text(encoding="utf-8")
    assert "robots.txt" in site_readme
    h2s = re.findall(r"^## (.+)$", site_readme, re.MULTILINE)
    assert h2s == ["Files", "Publication Path", "Review map", "Checks"]


def test_canonical_author_json_ld_binding_on_rolling_pages_and_rejection_of_drift():
    index_html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    archive_html = (ROOT / "site" / "archive" / "index.html").read_text(encoding="utf-8")
    history_html = (ROOT / "site" / "publication-history" / "index.html").read_text(
        encoding="utf-8"
    )
    sitemap_xml = (ROOT / "site" / "sitemap.xml").read_text(encoding="utf-8")

    for page_name, html in (
        ("index.html", index_html),
        ("archive/index.html", archive_html),
        ("publication-history/index.html", history_html),
    ):
        payload = _extract_json_ld(html)
        assert payload["author"] == EXPECTED_AUTHOR, page_name

    check_site_report.validate_site_identity(index_html, sitemap_xml)
    check_site_report.validate_secondary_page_identity(archive_html, history_html)

    # Reject missing/altered @id or sameAs on root index.html.
    with pytest.raises(SystemExit, match="JSON-LD"):
        check_site_report.validate_site_identity(
            index_html.replace("https://ricomanifesto.com/#michael-rico", "https://ricomanifesto.com/"),
            sitemap_xml,
        )
    with pytest.raises(SystemExit, match="JSON-LD"):
        check_site_report.validate_site_identity(
            index_html.replace("https://x.com/ricomanifesto", "https://example.invalid/x"),
            sitemap_xml,
        )

    # Reject missing/altered @id or sameAs on secondary rolling pages.
    with pytest.raises(SystemExit, match="JSON-LD"):
        check_site_report.validate_secondary_page_identity(
            archive_html.replace("https://ricomanifesto.com/#michael-rico", "https://ricomanifesto.com/#other"),
            history_html,
        )
    with pytest.raises(SystemExit, match="JSON-LD"):
        check_site_report.validate_secondary_page_identity(
            archive_html,
            history_html.replace("https://www.linkedin.com/in/ricomanifesto", "https://example.invalid/in"),
        )


def test_root_json_ld_update_and_script_escaping():
    stale_html = (ROOT / "site" / "index.html").read_text(encoding="utf-8").replace(
        '"@id":"https://ricomanifesto.com/#michael-rico",', ""
    )
    rebuilt = build_site.with_root_json_ld(stale_html)
    assert _extract_json_ld(rebuilt)["author"] == EXPECTED_AUTHOR

    escaped = build_site._serialize_json_ld(
        {
            "title": "Check <!-- <script> & >",
            "note": "Line\u2028Sep\u2029End </script>",
        }
    )
    for forbidden in ("<", ">", "&", "<!--", "<script", "\u2028", "\u2029"):
        assert forbidden not in escaped, f"unescaped {forbidden!r} in serialized JSON-LD"
    assert json.loads(escaped) == {
        "title": "Check <!-- <script> & >",
        "note": "Line\u2028Sep\u2029End </script>",
    }
