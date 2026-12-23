"""Bounded, zero-network prior-archive coverage lookup for editorial delta context."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
from typing import Any

from core.content_policy import contains_virtual_event
from core.report_plan import CONTROLS
from core.reporting_connections import (
    ALLOWED_BASES,
    BASIS_RANK,
    MAX_CONNECTIONS_PER_ITEM,
    WINDOW_DAYS,
    AnchorProfile,
    ConnectionItem,
    corpus_anchor_doc_counts,
    evaluate_connection,
    extract_profile,
    safe_canonical_url,
)
from core.reporting_identity import ReportingIdentityError, normalize_reporting_url

MAX_PRIOR_REPORTS = 30
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
ARCHIVE_ID_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z$")
CVE_PATTERN = re.compile(r"^CVE-\d{4}-\d{4,}$", re.IGNORECASE)
COMPATIBLE_SCHEMA_VERSIONS = frozenset({2, 3})
COMPATIBLE_CONTRACT_VERSIONS = frozenset({5, 6, 7})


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
    match_basis: str | None = None
    days_apart: int | None = None
    shared_terms: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "archive_id": self.archive_id,
            "published_at": self.published_at,
            "matched_source_ids": list(self.matched_source_ids),
            "matched_urls": list(self.matched_urls),
            "matched_cves": list(self.matched_cves),
            "control_ids": list(self.control_ids),
            "finding_count": self.finding_count,
        }
        if self.match_basis is not None:
            payload["match_basis"] = self.match_basis
            if self.days_apart is not None:
                payload["days_apart"] = self.days_apart
            payload["shared_terms"] = list(self.shared_terms)
        return payload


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


def _source_summary_text(item: Mapping[str, Any]) -> str:
    raw_evidence = item.get("article_evidence")
    if isinstance(raw_evidence, list):
        for entry in raw_evidence:
            if isinstance(entry, Mapping) and entry.get("origin") == "summary":
                text = entry.get("text")
                if isinstance(text, str) and text.strip():
                    return text.strip()
        for entry in raw_evidence:
            if isinstance(entry, Mapping):
                text = entry.get("text")
                if isinstance(text, str) and text.strip():
                    return text.strip()
    snippet = item.get("snippet")
    return snippet.strip() if isinstance(snippet, str) else ""


def _source_referenced_urls(item: Mapping[str, Any]) -> tuple[str, ...]:
    raw_refs = item.get("referenced_urls")
    if not isinstance(raw_refs, (list, tuple)):
        return ()
    return tuple(ref.strip() for ref in raw_refs if isinstance(ref, str) and ref.strip())


def _index_current_profiles(
    source_evidence: Sequence[Mapping[str, Any]],
    *,
    published_at: datetime | None,
) -> dict[int, tuple[ConnectionItem, AnchorProfile]]:
    """Build bounded ConnectionItem/AnchorProfile pairs for current-run evidence."""
    indexed: dict[int, tuple[ConnectionItem, AnchorProfile]] = {}
    for index, item in enumerate(source_evidence, start=1):
        if not isinstance(item, Mapping):
            continue
        if contains_virtual_event(
            {key: item.get(key) for key in ("title", "snippet", "article_evidence")}
        ):
            continue
        title = item.get("title")
        url = item.get("url")
        summary = _source_summary_text(item)
        cves = tuple(sorted(_normalized_cves(item.get("cves"))))
        referenced_urls = _source_referenced_urls(item)
        if not isinstance(title, str) or not title.strip():
            if not summary and not referenced_urls:
                continue
        conn_item = ConnectionItem(
            url=url if isinstance(url, str) else "",
            title=title.strip() if isinstance(title, str) else "",
            summary=summary,
            published_at=published_at,
            cves=cves,
            referenced_urls=referenced_urls,
        )
        indexed[index] = (conn_item, extract_profile(conn_item))
    return indexed


def _prior_cited_items(
    manifest: Mapping[str, Any],
    published_dt: datetime,
) -> list[tuple[str | None, ConnectionItem, AnchorProfile]]:
    """Extract cited finding items from one compatible prior manifest."""
    raw_sources = manifest.get("sources")
    report_plan = manifest.get("report_plan")
    if not isinstance(raw_sources, list) or not isinstance(report_plan, Mapping):
        return []

    valid_sources: dict[int, Mapping[Any, Any]] = {}
    for prior_index, src in enumerate(raw_sources, start=1):
        if not isinstance(src, Mapping):
            continue
        if contains_virtual_event(
            {key: src.get(key) for key in ("title", "snippet", "article_evidence")}
        ):
            continue
        valid_sources[prior_index] = src

    items: list[tuple[str | None, ConnectionItem, AnchorProfile]] = []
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
            row_sources = [
                valid_sources[sid]
                for sid in raw_source_ids
                if type(sid) is int and sid in valid_sources
            ]
            if not row_sources:
                continue
            label = str(row.get("headline") or row.get("focus") or "").strip()
            excerpt = str(row.get("evidence_excerpt") or "").strip()
            for src in row_sources:
                src_title = str(src.get("title") or "").strip()
                src_url = str(src.get("url") or "").strip()
                src_summary = _source_summary_text(src)
                summary_parts = [part for part in (excerpt, src_summary) if part]
                extra_titles = (src_title,) if src_title and src_title != label else ()
                conn_item = ConnectionItem(
                    url=src_url,
                    title=label or src_title,
                    summary=" ".join(dict.fromkeys(summary_parts)),
                    published_at=published_dt,
                    cves=tuple(sorted(_normalized_cves(src.get("cves")))),
                    referenced_urls=_source_referenced_urls(src),
                    extra_titles=extra_titles,
                )
                items.append((control_id, conn_item, extract_profile(conn_item)))
    return items


def _match_snapshot_related(
    archive_id: str,
    published_at: str,
    published_dt: datetime,
    prior_items: Sequence[tuple[str | None, ConnectionItem, AnchorProfile]],
    current_profiles: Mapping[int, tuple[ConnectionItem, AnchorProfile]],
    *,
    before_dt: datetime | None,
    corpus_size: int,
    anchor_doc_counts: Mapping[str, int],
) -> PriorCoverageEntry | None:
    """Match cited prior findings via bounded 30-day distinct-URL thread rules."""
    if not prior_items or not current_profiles:
        return None
    if before_dt is not None:
        delta = before_dt - published_dt
        if delta <= timedelta(0) or delta > timedelta(days=WINDOW_DAYS):
            return None

    matched_current_ids: set[int] = set()
    control_ids: set[str] = set()
    shared_terms_ordered: list[str] = []
    seen_terms: set[str] = set()
    best_basis: str | None = None
    days_apart: int | None = None
    matched_findings = 0

    for control_id, prior_item, prior_profile in prior_items:
        finding_matched = False
        for current_sid, (current_item, current_profile) in current_profiles.items():
            evaluation = evaluate_connection(
                current_item,
                prior_item,
                source_profile=current_profile,
                target_profile=prior_profile,
                corpus_size=corpus_size,
                anchor_doc_counts=anchor_doc_counts,
            )
            if not evaluation.connected or evaluation.basis is None:
                continue
            if evaluation.basis == "same_cve":
                # Exact CVE matches are handled by _match_snapshot.
                continue
            finding_matched = True
            matched_current_ids.add(current_sid)
            if best_basis is None or BASIS_RANK[evaluation.basis] < BASIS_RANK[best_basis]:
                best_basis = evaluation.basis
            if evaluation.days_apart is not None:
                days_apart = evaluation.days_apart
            if evaluation.basis == "inferred_30d_thread":
                for term in evaluation.shared_terms:
                    # Only surface anchor terms present in current-run evidence.
                    term_profile = extract_profile(ConnectionItem(url="", title=term))
                    if not (set(term_profile.all_anchors) & set(current_profile.all_anchors)):
                        continue
                    low = term.lower()
                    if low not in seen_terms:
                        seen_terms.add(low)
                        shared_terms_ordered.append(term)
        if finding_matched:
            if control_id is not None:
                control_ids.add(control_id)
            matched_findings += 1

    if matched_findings == 0 or best_basis is None or not matched_current_ids:
        return None
    if best_basis == "inferred_30d_thread" and not shared_terms_ordered:
        return None

    return PriorCoverageEntry(
        archive_id=archive_id,
        published_at=published_at,
        matched_source_ids=tuple(sorted(matched_current_ids)),
        matched_urls=(),
        matched_cves=(),
        control_ids=tuple(sorted(control_ids)),
        finding_count=matched_findings,
        match_basis=best_basis,
        days_apart=days_apart,
        shared_terms=tuple(shared_terms_ordered[:MAX_CONNECTIONS_PER_ITEM]),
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
    schemas, and virtual-event promotion markers. Preserves exact canonical URL and
    CVE matching, and adds bounded 30-day distinct-URL related-thread orientation
    without exposing prior prose, foreign URLs, or prior-only entities.
    """
    if archive_dir is None or max_reports <= 0 or not source_evidence:
        return []

    root = Path(archive_dir)
    if root.is_symlink() or not root.exists() or not root.is_dir():
        return []

    before_dt = _parse_utc_timestamp(before_timestamp)
    url_to_ids, cve_to_ids = _index_current_evidence(source_evidence)
    current_profiles = _index_current_profiles(source_evidence, published_at=before_dt)
    if not url_to_ids and not cve_to_ids and not current_profiles:
        return []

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

    inspected_snapshots: list[tuple[str, str, datetime, dict[str, Any]]] = []
    for _dir_ts, archive_id, snapshot_dir in candidates:
        if len(inspected_snapshots) >= bounded_limit:
            break
        loaded = _load_compatible_manifest(snapshot_dir, before_dt=before_dt)
        if loaded is None:
            continue
        manifest, published_at = loaded
        published_dt = _parse_utc_timestamp(published_at)
        if published_dt is None:
            continue
        inspected_snapshots.append((archive_id, published_at, published_dt, manifest))

    prior_items_by_archive: dict[str, list[tuple[str | None, ConnectionItem, AnchorProfile]]] = {}
    corpus_profiles_by_url: dict[str, AnchorProfile] = {}

    if current_profiles:
        for _sid, (conn_item, profile) in current_profiles.items():
            key = profile.canonical_url or conn_item.url or conn_item.title
            if key and key not in corpus_profiles_by_url:
                corpus_profiles_by_url[key] = profile

        for archive_id, _published_at, published_dt, manifest in inspected_snapshots:
            if before_dt is not None:
                delta = before_dt - published_dt
                if delta <= timedelta(0) or delta > timedelta(days=WINDOW_DAYS):
                    continue
            cited_items = _prior_cited_items(manifest, published_dt)
            if not cited_items:
                continue
            prior_items_by_archive[archive_id] = cited_items
            for _control_id, conn_item, profile in cited_items:
                key = profile.canonical_url or conn_item.url or conn_item.title
                if key and key not in corpus_profiles_by_url:
                    corpus_profiles_by_url[key] = profile

    corpus_size, anchor_counts = corpus_anchor_doc_counts(corpus_profiles_by_url.values())

    results: list[dict[str, Any]] = []
    for archive_id, published_at, published_dt, manifest in inspected_snapshots:
        matched = _match_snapshot(archive_id, published_at, manifest, url_to_ids, cve_to_ids)
        if matched is None and archive_id in prior_items_by_archive:
            matched = _match_snapshot_related(
                archive_id,
                published_at,
                published_dt,
                prior_items_by_archive[archive_id],
                current_profiles,
                before_dt=before_dt,
                corpus_size=corpus_size,
                anchor_doc_counts=anchor_counts,
            )
        if matched is not None:
            results.append(matched.as_dict())

    return results


def _sanitize_prior_coverage(
    prior_coverage: Sequence[Mapping[str, Any]] | None,
    source_evidence: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Re-enforce strict current-run URL/CVE/anchor/control bounds before prompt emission."""
    if not prior_coverage or not source_evidence:
        return []

    url_to_ids, cve_to_ids = _index_current_evidence(source_evidence)
    current_profiles = _index_current_profiles(source_evidence, published_at=None)
    if not url_to_ids and not cve_to_ids and not current_profiles:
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

        matched_ids: set[int] = set()
        raw_ids = entry.get("matched_source_ids")
        if isinstance(raw_ids, (list, tuple)):
            for sid in raw_ids:
                if type(sid) is int and sid in valid_source_ids:
                    matched_ids.add(sid)

        control_ids = sorted(
            {
                cid
                for cid in (entry.get("control_ids") or [])
                if isinstance(cid, str) and cid in CONTROLS
            }
        )

        if matched_urls or matched_cves:
            if not matched_ids:
                for url in matched_urls:
                    matched_ids.update(url_to_ids[url])
                for cve in matched_cves:
                    matched_ids.update(cve_to_ids[cve])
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
            continue

        raw_basis = entry.get("match_basis")
        if not isinstance(raw_basis, str) or raw_basis not in ALLOWED_BASES:
            continue
        if not matched_ids:
            continue

        allowed_anchor_keys: set[str] = set()
        for sid in matched_ids:
            pair = current_profiles.get(sid)
            if pair is not None:
                allowed_anchor_keys.update(pair[1].all_anchors.keys())

        sanitized_terms: list[str] = []
        seen_terms: set[str] = set()
        if raw_basis == "inferred_30d_thread":
            raw_terms = entry.get("shared_terms")
            if isinstance(raw_terms, (list, tuple)):
                for term in raw_terms:
                    if not isinstance(term, str) or not term.strip():
                        continue
                    cleaned = term.strip()
                    if safe_canonical_url(cleaned) is not None:
                        continue
                    term_profile = extract_profile(ConnectionItem(url="", title=cleaned))
                    if not (set(term_profile.all_anchors) & allowed_anchor_keys):
                        continue
                    low = cleaned.lower()
                    if low not in seen_terms:
                        seen_terms.add(low)
                        sanitized_terms.append(cleaned)
                        if len(sanitized_terms) >= MAX_CONNECTIONS_PER_ITEM:
                            break
            if not sanitized_terms:
                continue

        record: dict[str, Any] = {
            "archive_id": archive_id,
            "published_at": published_dt.isoformat().replace("+00:00", "Z"),
            "matched_source_ids": sorted(matched_ids),
            "matched_urls": [],
            "matched_cves": [],
            "control_ids": control_ids,
            "finding_count": finding_count,
            "match_basis": raw_basis,
            "shared_terms": sanitized_terms,
        }
        raw_days = entry.get("days_apart")
        if type(raw_days) is int and 1 <= raw_days <= WINDOW_DAYS:
            record["days_apart"] = raw_days
        sanitized.append(record)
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
    has_related_threads = any("match_basis" in entry for entry in sanitized)
    thread_rule = (
        "- Entries marked with match_basis=inferred_30d_thread indicate bounded 30-day "
        "entity continuity only; do not assert single-incident equivalence or cite prior "
        "coverage as factual evidence.\n"
        if has_related_threads
        else ""
    )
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
        f"{thread_rule}"
        "- Direct-quote grounding rules are unchanged: every evidence_excerpt, focus, figure, "
        "acronym, and name must come strictly from the current run's Source Evidence.\n"
        f"{payload}\n"
        "END PRIOR ARCHIVE CONTEXT"
    )
