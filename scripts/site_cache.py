"""Persist rendered report entries and recover usable entries from partial caches."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
from typing import NamedTuple

import source_history

SITE_BUILD_CACHE_VERSION = "site-build-cache/v4"


class CachedReport(NamedTuple):
    report_html: str
    comparable: bool
    findings: tuple[source_history.Finding, ...]
    anchors: frozenset[int]
    exclusion_reason: str | None
    regulatory_rows: int
    archive_controls: tuple[str, ...] = ()
    archive_search_text: str = ""
    archive_finding_count: int = 0
    archive_high_priority_count: int = 0
    archive_lead_headline: str = ""


def _serialize_cache_entry(entry: CachedReport) -> dict[str, object]:
    common: dict[str, object] = {
        "report_html": entry.report_html,
        "comparable": entry.comparable,
        "archive_controls": list(entry.archive_controls),
        "archive_search_text": entry.archive_search_text,
        "archive_finding_count": entry.archive_finding_count,
        "archive_high_priority_count": entry.archive_high_priority_count,
        "archive_lead_headline": entry.archive_lead_headline,
    }
    if entry.comparable:
        return {
            **common,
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
        **common,
        "exclusion_reason": entry.exclusion_reason,
    }


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _deserialize_cache_entry(raw: object) -> CachedReport | None:
    if not isinstance(raw, dict):
        return None
    report_html = raw.get("report_html")
    comparable = raw.get("comparable")
    raw_archive_controls = raw.get("archive_controls")
    archive_search_text = raw.get("archive_search_text")
    archive_finding_count = raw.get("archive_finding_count", 0)
    archive_high_priority_count = raw.get("archive_high_priority_count", 0)
    archive_lead_headline = raw.get("archive_lead_headline", "")
    if (
        not isinstance(report_html, str)
        or not isinstance(comparable, bool)
        or not isinstance(raw_archive_controls, list)
        or not all(isinstance(cid, str) for cid in raw_archive_controls)
        or not isinstance(archive_search_text, str)
        or not _is_strict_int(archive_finding_count)
        or archive_finding_count < 0
        or not _is_strict_int(archive_high_priority_count)
        or archive_high_priority_count < 0
        or not isinstance(archive_lead_headline, str)
    ):
        return None
    archive_controls = tuple(raw_archive_controls)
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
        return CachedReport(
            report_html=report_html,
            comparable=True,
            findings=tuple(findings),
            anchors=frozenset(raw_anchors),
            exclusion_reason=None,
            regulatory_rows=regulatory_rows,
            archive_controls=archive_controls,
            archive_search_text=archive_search_text,
            archive_finding_count=archive_finding_count,
            archive_high_priority_count=archive_high_priority_count,
            archive_lead_headline=archive_lead_headline,
        )
    reason = raw.get("exclusion_reason")
    if not isinstance(reason, str) or not reason:
        return None
    return CachedReport(
        report_html=report_html,
        comparable=False,
        findings=(),
        anchors=frozenset(),
        exclusion_reason=reason,
        regulatory_rows=0,
        archive_controls=archive_controls,
        archive_search_text=archive_search_text,
        archive_finding_count=archive_finding_count,
        archive_high_priority_count=archive_high_priority_count,
        archive_lead_headline=archive_lead_headline,
    )


def load_build_cache(cache_path: Path) -> tuple[dict[str, CachedReport], bool]:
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
    entries: dict[str, CachedReport] = {}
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


def save_build_cache(cache_path: Path, entries: dict[str, CachedReport]) -> None:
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
