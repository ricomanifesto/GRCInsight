"""Bounded, zero-network prior-archive coverage lookup for editorial delta context."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any

from core.content_policy import contains_virtual_event
from core.report_plan import CONTROLS
from core.reporting_identity import ReportingIdentityError, normalize_reporting_url

MAX_PRIOR_REPORTS = 30
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
ARCHIVE_ID_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z$")
CVE_PATTERN = re.compile(r"^CVE-\d{4}-\d{4,}$", re.IGNORECASE)
COMPATIBLE_SCHEMA_VERSIONS = frozenset({2, 3})
COMPATIBLE_CONTRACT_VERSIONS = frozenset({5, 6})


@dataclass(frozen=True)
class PriorCoverageEntry:
    """Bounded structured metadata linking current-run evidence to a prior snapshot."""

    archive_id: str
    published_at: str
    matched_source_ids: tuple[int, ...]
    matched_urls: tuple[str, ...]
    matched_cves: tuple[str, ...]
    control_ids: tuple[str, ...]
    finding_count: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "archive_id": self.archive_id,
            "published_at": self.published_at,
            "matched_source_ids": list(self.matched_source_ids),
            "matched_urls": list(self.matched_urls),
            "matched_cves": list(self.matched_cves),
            "control_ids": list(self.control_ids),
            "finding_count": self.finding_count,
        }


def _parse_utc_timestamp(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _parse_archive_slug(name: str) -> datetime | None:
    if not ARCHIVE_ID_PATTERN.fullmatch(name):
        return None
    try:
        return datetime.strptime(name, "%Y-%m-%dT%H-%M-%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _canonical_url(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return normalize_reporting_url(value)
    except ReportingIdentityError:
        return None


def _normalized_cves(values: Any) -> set[str]:
    if not isinstance(values, (list, tuple, set)):
        return set()
    found: set[str] = set()
    for item in values:
        if isinstance(item, str):
            candidate = item.strip().upper()
            if CVE_PATTERN.fullmatch(candidate):
                found.add(candidate)
    return found


def _index_current_evidence(
    source_evidence: Sequence[Mapping[str, Any]],
) -> tuple[dict[str, set[int]], dict[str, set[int]]]:
    """Map current-run canonical URLs and CVEs to their 1-based source indices."""
    url_to_ids: dict[str, set[int]] = {}
    cve_to_ids: dict[str, set[int]] = {}
    for index, item in enumerate(source_evidence, start=1):
        if not isinstance(item, Mapping):
            continue
        if contains_virtual_event(
            {key: item.get(key) for key in ("title", "snippet", "article_evidence")}
        ):
            continue
        canonical = _canonical_url(item.get("url"))
        if canonical is not None:
            url_to_ids.setdefault(canonical, set()).add(index)
        for cve in _normalized_cves(item.get("cves")):
            cve_to_ids.setdefault(cve, set()).add(index)
    return url_to_ids, cve_to_ids


def _load_compatible_manifest(
    snapshot_dir: Path,
    *,
    before_dt: datetime | None,
) -> tuple[dict[str, Any], str] | None:
    """Read and validate one archived evidence-manifest.json without following symlinks."""
    manifest_path = snapshot_dir / "evidence-manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        return None
    try:
        if manifest_path.stat().st_size > MAX_MANIFEST_BYTES:
            return None
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(manifest, dict):
        return None
    schema_version = manifest.get("schema_version")
    contract_version = manifest.get("report_contract_version")
    if (
        type(schema_version) is not int
        or schema_version not in COMPATIBLE_SCHEMA_VERSIONS
        or type(contract_version) is not int
        or contract_version not in COMPATIBLE_CONTRACT_VERSIONS
    ):
        return None
    if not isinstance(manifest.get("report_plan"), dict) or not isinstance(
        manifest.get("sources"), list
    ):
        return None
    published_dt = _parse_utc_timestamp(manifest.get("generated_at"))
    if published_dt is None:
        return None
    if published_dt.strftime("%Y-%m-%dT%H-%M-%SZ") != snapshot_dir.name:
        return None
    if before_dt is not None and published_dt >= before_dt:
        return None
    published_iso = published_dt.isoformat().replace("+00:00", "Z")
    return manifest, published_iso


def _match_snapshot(
    archive_id: str,
    published_at: str,
    manifest: Mapping[str, Any],
    url_to_ids: Mapping[str, set[int]],
    cve_to_ids: Mapping[str, set[int]],
) -> PriorCoverageEntry | None:
    """Match cited prior findings strictly against current-run URLs and CVEs."""
    raw_sources = manifest.get("sources")
    report_plan = manifest.get("report_plan")
    if not isinstance(raw_sources, list) or not isinstance(report_plan, Mapping):
        return None

    # Map 1-based prior source_id -> matched current-run (source_ids, urls, cves).
    matched_prior_sources: dict[int, tuple[set[int], set[str], set[str]]] = {}
    for prior_index, src in enumerate(raw_sources, start=1):
        if not isinstance(src, Mapping):
            continue
        if contains_virtual_event(
            {key: src.get(key) for key in ("title", "snippet", "article_evidence")}
        ):
            continue
        matched_ids: set[int] = set()
        matched_urls: set[str] = set()
        matched_cves: set[str] = set()

        canonical = _canonical_url(src.get("url"))
        if canonical is not None and canonical in url_to_ids:
            matched_urls.add(canonical)
            matched_ids.update(url_to_ids[canonical])

        for cve in _normalized_cves(src.get("cves")):
            if cve in cve_to_ids:
                matched_cves.add(cve)
                matched_ids.update(cve_to_ids[cve])

        if matched_urls or matched_cves:
            matched_prior_sources[prior_index] = (matched_ids, matched_urls, matched_cves)

    if not matched_prior_sources:
        return None

    cited_current_ids: set[int] = set()
    cited_urls: set[str] = set()
    cited_cves: set[str] = set()
    control_ids: set[str] = set()
    finding_count = 0

    raw_controls = report_plan.get("control_implications")
    if isinstance(raw_controls, list):
        for row in raw_controls:
            if not isinstance(row, Mapping):
                continue
            if contains_virtual_event(
                {
                    key: row.get(key)
                    for key in ("focus", "headline", "significance", "evidence_excerpt")
                }
            ):
                continue
            control_id = row.get("control_id")
            if not isinstance(control_id, str) or control_id not in CONTROLS:
                continue
            raw_source_ids = row.get("source_ids")
            if not isinstance(raw_source_ids, list):
                continue
            row_matched = False
            for sid in raw_source_ids:
                if type(sid) is int and sid in matched_prior_sources:
                    ids, urls, cves = matched_prior_sources[sid]
                    cited_current_ids.update(ids)
                    cited_urls.update(urls)
                    cited_cves.update(cves)
                    row_matched = True
            if row_matched:
                control_ids.add(control_id)
                finding_count += 1

    raw_regulatory = report_plan.get("regulatory_changes")
    if isinstance(raw_regulatory, list):
        for row in raw_regulatory:
            if not isinstance(row, Mapping):
                continue
            if contains_virtual_event(
                {key: row.get(key) for key in ("change", "jurisdiction", "evidence_excerpt")}
            ):
                continue
            sid = row.get("source_id")
            if type(sid) is int and sid in matched_prior_sources:
                ids, urls, cves = matched_prior_sources[sid]
                cited_current_ids.update(ids)
                cited_urls.update(urls)
                cited_cves.update(cves)
                finding_count += 1

    if finding_count == 0 or not (cited_urls or cited_cves):
        return None

    return PriorCoverageEntry(
        archive_id=archive_id,
        published_at=published_at,
        matched_source_ids=tuple(sorted(cited_current_ids)),
        matched_urls=tuple(sorted(cited_urls)),
        matched_cves=tuple(sorted(cited_cves)),
        control_ids=tuple(sorted(control_ids)),
        finding_count=finding_count,
    )


def load_prior_coverage(
    archive_dir: Path | str | None,
    source_evidence: Sequence[Mapping[str, Any]],
    *,
    before_timestamp: datetime | str | None = None,
    max_reports: int = MAX_PRIOR_REPORTS,
) -> list[dict[str, Any]]:
    """Lookup bounded prior-archive coverage across up to 30 comparable snapshots.

    Zero network calls. Skips symlinks, malformed directories, incompatible legacy
    schemas, and virtual-event promotion markers. Matches strictly against canonical
    URLs and CVEs present in ``source_evidence``.
    """
    if archive_dir is None or max_reports <= 0 or not source_evidence:
        return []

    root = Path(archive_dir)
    if root.is_symlink() or not root.exists() or not root.is_dir():
        return []

    url_to_ids, cve_to_ids = _index_current_evidence(source_evidence)
    if not url_to_ids and not cve_to_ids:
        return []

    before_dt = _parse_utc_timestamp(before_timestamp)
    bounded_limit = min(int(max_reports), MAX_PRIOR_REPORTS)

    candidates: list[tuple[datetime, str, Path]] = []
    try:
        entries = list(root.iterdir())
    except OSError:
        return []

    for entry in entries:
        if entry.is_symlink() or not entry.is_dir():
            continue
        dir_ts = _parse_archive_slug(entry.name)
        if dir_ts is None:
            continue
        if before_dt is not None and dir_ts >= before_dt:
            continue
        candidates.append((dir_ts, entry.name, entry))

    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)

    inspected = 0
    results: list[dict[str, Any]] = []
    for _dir_ts, archive_id, snapshot_dir in candidates:
        if inspected >= bounded_limit:
            break
        loaded = _load_compatible_manifest(snapshot_dir, before_dt=before_dt)
        if loaded is None:
            continue
        inspected += 1
        manifest, published_at = loaded
        matched = _match_snapshot(archive_id, published_at, manifest, url_to_ids, cve_to_ids)
        if matched is not None:
            results.append(matched.as_dict())

    return results


def _sanitize_prior_coverage(
    prior_coverage: Sequence[Mapping[str, Any]] | None,
    source_evidence: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Re-enforce strict current-run URL/CVE/control bounds before prompt emission."""
    if not prior_coverage or not source_evidence:
        return []

    url_to_ids, cve_to_ids = _index_current_evidence(source_evidence)
    if not url_to_ids and not cve_to_ids:
        return []
    valid_source_ids = set(range(1, len(source_evidence) + 1))

    sanitized: list[dict[str, Any]] = []
    for entry in prior_coverage:
        if len(sanitized) >= MAX_PRIOR_REPORTS:
            break
        if not isinstance(entry, Mapping):
            continue
        archive_id = str(entry.get("archive_id") or "").strip()
        if _parse_archive_slug(archive_id) is None:
            continue
        published_dt = _parse_utc_timestamp(entry.get("published_at"))
        if published_dt is None:
            continue
        finding_count = entry.get("finding_count")
        if type(finding_count) is not int or finding_count < 1:
            continue

        matched_urls: set[str] = set()
        raw_urls = entry.get("matched_urls")
        if isinstance(raw_urls, (list, tuple)):
            for url in raw_urls:
                canonical = _canonical_url(url)
                if canonical is not None and canonical in url_to_ids:
                    matched_urls.add(canonical)

        matched_cves = {
            cve for cve in _normalized_cves(entry.get("matched_cves")) if cve in cve_to_ids
        }
        if not matched_urls and not matched_cves:
            continue

        matched_ids: set[int] = set()
        raw_ids = entry.get("matched_source_ids")
        if isinstance(raw_ids, (list, tuple)):
            for sid in raw_ids:
                if type(sid) is int and sid in valid_source_ids:
                    matched_ids.add(sid)
        if not matched_ids:
            for url in matched_urls:
                matched_ids.update(url_to_ids[url])
            for cve in matched_cves:
                matched_ids.update(cve_to_ids[cve])

        control_ids = sorted(
            {
                cid
                for cid in (entry.get("control_ids") or [])
                if isinstance(cid, str) and cid in CONTROLS
            }
        )
        sanitized.append(
            {
                "archive_id": archive_id,
                "published_at": published_dt.isoformat().replace("+00:00", "Z"),
                "matched_source_ids": sorted(matched_ids),
                "matched_urls": sorted(matched_urls),
                "matched_cves": sorted(matched_cves),
                "control_ids": control_ids,
                "finding_count": finding_count,
            }
        )
    return sanitized


def format_prior_coverage_block(
    prior_coverage: Sequence[Mapping[str, Any]] | None,
    source_evidence: Sequence[Mapping[str, Any]],
) -> str:
    """Format bounded prior-archive orientation metadata, or empty string if none."""
    sanitized = _sanitize_prior_coverage(prior_coverage, source_evidence)
    if not sanitized:
        return ""
    payload = json.dumps(sanitized, ensure_ascii=False, separators=(",", ":"))
    return (
        "\n\nBEGIN PRIOR ARCHIVE CONTEXT (EDITORIAL DELTA ORIENTATION ONLY)\n"
        "The JSON array below records bounded metadata from up to 30 earlier archived reports "
        "that already covered a URL or CVE present in this run's Source Evidence.\n"
        "Fail-closed rules:\n"
        "- Use this metadata strictly to distinguish continuing signals from newly evidenced "
        "developments when deciding editorial emphasis and priority.\n"
        "- Prior archive context MUST NOT be cited as a source, and you MUST NOT mention "
        "archive IDs, prior publication dates, prior finding counts, or prior reports in any "
        "output field.\n"
        "- You MUST NOT introduce any URL, CVE, entity, or fact absent from the current run's "
        "Source Evidence.\n"
        "- Direct-quote grounding rules are unchanged: every evidence_excerpt, focus, figure, "
        "acronym, and name must come strictly from the current run's Source Evidence.\n"
        f"{payload}\n"
        "END PRIOR ARCHIVE CONTEXT"
    )
