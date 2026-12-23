"""Source history across archived reports: first citations, 30-day threads, and sources by control.

Everything here is a mechanical projection of archived report plans. The
comparable history is the set of archived reports whose structured plan
reproduces their published body; nothing else is compared, and nothing is
inferred from a shared control, a shared source or a missing day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from html import escape
from typing import Any, Iterable, Sequence
from urllib.parse import urlsplit

from core.report_plan import CONTROLS
from core.reporting_connections import (
    BASIS_RANK,
    EPISTEMIC_DISCLOSURE,
    MAX_CONNECTIONS_PER_ITEM,
    AnchorProfile,
    ConnectionItem,
    corpus_anchor_doc_counts,
    evaluate_connection,
    extract_cves,
    extract_profile,
    safe_canonical_url,
)

WINDOW = timedelta(days=30)
UTC = timezone.utc
CONTROL_CATALOG_START: dict[str, datetime] = {
    "active_exploitation_response": datetime(2026, 12, 9, 19, 29, 43, tzinfo=UTC),
    "ai_and_agentic_governance": datetime(2026, 12, 23, 18, 0, 0, tzinfo=UTC),
}
CONTROL_TRENDS_SCHEMA_VERSION = 1
CONTROL_TRENDS_EPISTEMIC_DISCLOSURE = (
    "Counts reflect distinct canonical source URLs cited under each control area "
    "within each 30-day window across archived reports whose structured v5/v6/v7 plan "
    "reproduces their published text. A source cited in both windows is counted in "
    "each; controls are review topics rather than single incidents, and missing UTC "
    "dates leave those intervals unknown rather than zero."
)

EXCLUSION_TEXT = {
    "no_plan": ("report predates the structured plan", "reports predate the structured plan"),
    "older_version": ("report uses an older plan version", "reports use an older plan version"),
    "not_reproduced": (
        "report's plan does not reproduce its published text",
        "reports' plans do not reproduce their published text",
    ),
    "manifest_unavailable": (
        "report has no readable evidence manifest",
        "reports have no readable evidence manifest",
    ),
}


@dataclass(frozen=True)
class Source:
    url: str
    title: str
    cves: tuple[str, ...] = ()
    summary: str = ""
    referenced_urls: tuple[str, ...] = ()


@dataclass(frozen=True)
class Finding:
    number: int  # 1-based, in the report's published finding order
    control_id: str
    label: str
    sources: tuple[Source, ...]
    summary: str = ""


@dataclass(frozen=True)
class Report:
    key: str  # archive slug
    generated: datetime  # UTC
    findings: tuple[Finding, ...]
    anchors: frozenset[int]  # finding numbers that have an anchor in the rendered page


@dataclass(frozen=True)
class Excluded:
    key: str
    generated: datetime
    reason: str


@dataclass(frozen=True)
class Citation:
    report: Report
    finding: Finding
    title: str


@dataclass(frozen=True)
class SourceStatus:
    source: Source
    earlier: Citation | None  # None: first cited in this report


@dataclass(frozen=True)
class RelatedCoverage:
    report: Report
    finding: Finding
    source: Source
    basis: str
    epistemic_label: str
    days_apart: int
    shared_terms: tuple[str, ...]
    corroborating_terms: tuple[str, ...] = ()


@dataclass(frozen=True)
class FindingCoverage:
    finding: Finding
    sources: tuple[SourceStatus, ...]
    related: tuple[RelatedCoverage, ...] = ()

    @property
    def has_new_source(self) -> bool:
        return any(status.earlier is None for status in self.sources)


@dataclass(frozen=True)
class CurrentCoverage:
    findings: tuple[FindingCoverage, ...]  # new-source findings first, each group in report order
    earlier_reports: int
    first_comparable: datetime | None

    @property
    def new_findings(self) -> int:
        return sum(1 for finding in self.findings if finding.has_new_source)

    @property
    def related_findings(self) -> int:
        return sum(1 for finding in self.findings if finding.related)


@dataclass(frozen=True)
class WindowEntry:
    control_id: str
    url: str
    first: Citation  # earliest citation under this control in all comparable history
    predates_window: bool


@dataclass(frozen=True)
class ControlGroup:
    control_id: str
    entries: tuple[WindowEntry, ...]


@dataclass(frozen=True)
class Gap:
    start: datetime
    end: datetime
    whole_days: bool


@dataclass(frozen=True)
class WindowView:
    start: datetime
    end: datetime
    reports_in_window: int
    groups: tuple[ControlGroup, ...]
    gaps: tuple[Gap, ...]
    older_reports: int
    newer_reports: int
    excluded_by_reason: dict[str, int]


# ----- Building the corpus -----


def _source_summary(entry: dict[str, Any]) -> str:
    raw_evidence = entry.get("article_evidence")
    if isinstance(raw_evidence, list):
        for item in raw_evidence:
            if isinstance(item, dict) and item.get("origin") == "summary":
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    return text.strip()
        for item in raw_evidence:
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    return text.strip()
    snippet = entry.get("snippet")
    return snippet.strip() if isinstance(snippet, str) else ""


def _source_referenced_urls(entry: dict[str, Any]) -> tuple[str, ...]:
    raw_refs = entry.get("referenced_urls")
    if not isinstance(raw_refs, list):
        return ()
    return tuple(item.strip() for item in raw_refs if isinstance(item, str) and item.strip())


def findings_from_plan(
    groups: Sequence[Sequence[Any]], sources: Sequence[Any]
) -> tuple[Finding, ...]:
    """Findings in published order; each keeps every source its rows cite, in order."""
    findings = []
    for number, group in enumerate(groups, start=1):
        first = group[0]
        cited: dict[str, Source] = {}
        for row in group:
            for source_id in row.source_ids:
                entry = sources[source_id - 1]
                url = entry.get("url") if isinstance(entry, dict) else None
                if not isinstance(url, str) or not url:
                    continue
                title = entry.get("title")
                raw_cves = entry.get("cves") if isinstance(entry.get("cves"), list) else ()
                cves = tuple(sorted(extract_cves((), [str(cve) for cve in raw_cves])))
                cited.setdefault(
                    url,
                    Source(
                        url=url,
                        title=title if isinstance(title, str) else url,
                        cves=cves,
                        summary=_source_summary(entry),
                        referenced_urls=_source_referenced_urls(entry),
                    ),
                )
        excerpt = getattr(first, "evidence_excerpt", "")
        findings.append(
            Finding(
                number=number,
                control_id=first.control_id,
                label=first.headline or first.focus,
                sources=tuple(cited.values()),
                summary=excerpt.strip() if isinstance(excerpt, str) else "",
            )
        )
    return tuple(findings)


def exclusion_reason(manifest: object) -> str:
    """Why an archived report is not in the comparable history."""
    if not isinstance(manifest, dict):
        return "manifest_unavailable"
    if manifest.get("report_plan") is None:
        return "no_plan"
    if manifest.get("report_contract_version") not in {5, 6, 7}:
        return "older_version"
    return "not_reproduced"


def _ordered(reports: Iterable[Report]) -> list[Report]:
    return sorted(reports, key=lambda report: (report.generated, report.key))


def _canonical_source_url(url: str) -> str:
    return safe_canonical_url(url) or url


def first_citations(
    reports: Iterable[Report],
) -> tuple[dict[str, Citation], dict[tuple[str, str], Citation]]:
    """Earliest citation of each canonical URL, and of each (control, canonical URL), by Generated time."""
    by_url: dict[str, Citation] = {}
    by_control: dict[tuple[str, str], Citation] = {}
    for report in _ordered(reports):
        for finding in report.findings:
            for source in finding.sources:
                canonical = _canonical_source_url(source.url)
                citation = Citation(report=report, finding=finding, title=source.title)
                by_url.setdefault(canonical, citation)
                by_control.setdefault((finding.control_id, canonical), citation)
    return by_url, by_control


def _finding_connection_item(
    report: Report, finding: Finding, source: Source | None = None
) -> ConnectionItem:
    if source is not None:
        url = source.url
        extra_titles = (source.title,) if source.title and source.title != finding.label else ()
        summary_parts = [part for part in (finding.summary, source.summary) if part]
        cves = source.cves
        referenced_urls = source.referenced_urls
    else:
        url = finding.sources[0].url if finding.sources else ""
        extra_titles = tuple(
            dict.fromkeys(s.title for s in finding.sources if s.title and s.title != finding.label)
        )
        summary_parts = [
            part for part in (finding.summary, *(s.summary for s in finding.sources)) if part
        ]
        cves = tuple(sorted({cve for s in finding.sources for cve in s.cves}))
        referenced_urls = tuple(
            dict.fromkeys(ref for s in finding.sources for ref in s.referenced_urls)
        )
    return ConnectionItem(
        url=url,
        title=finding.label,
        summary=" ".join(dict.fromkeys(summary_parts)),
        published_at=report.generated,
        cves=cves,
        referenced_urls=referenced_urls,
        extra_titles=extra_titles,
    )


def _finding_label_anchors(finding: Finding) -> frozenset[str]:
    profile = extract_profile(ConnectionItem(url="", title=finding.label, summary=finding.summary))
    return frozenset(profile.title_anchors)


def _source_title_anchors(sources: Sequence[Source]) -> frozenset[str]:
    anchors: set[str] = set()
    for source in sources:
        if not source.title:
            continue
        profile = extract_profile(
            ConnectionItem(url=source.url, title=source.title, summary=source.summary)
        )
        anchors.update(profile.title_anchors)
    return frozenset(anchors)


def _inferred_thread_corroborated_across_finding_and_source(
    shared_terms: Sequence[str],
    current_finding: Finding,
    prior_finding: Finding,
    prior_source: Source,
) -> bool:
    """Require finding-focus and source-title corroboration to prevent roundup bleed."""
    shared_keys: set[str] = set()
    for term in shared_terms:
        shared_keys.update(extract_profile(ConnectionItem(url="", title=term)).all_anchors)
    if not shared_keys:
        return False

    current_label_anchors = _finding_label_anchors(current_finding)
    if current_label_anchors and not (shared_keys & current_label_anchors):
        return False

    prior_label_anchors = _finding_label_anchors(prior_finding)
    if prior_label_anchors and not (shared_keys & prior_label_anchors):
        return False

    current_source_titles = _source_title_anchors(current_finding.sources)
    prior_source_titles = _source_title_anchors((prior_source,))
    if len(shared_keys) == 1:
        return bool(shared_keys & current_source_titles) and bool(shared_keys & prior_source_titles)
    return bool(shared_keys & (current_source_titles | prior_source_titles))


def _related_30d_for_current(
    current: Report,
    ordered_earlier: Sequence[Report],
) -> dict[int, tuple[RelatedCoverage, ...]]:
    window_start = current.generated - WINDOW
    earlier_30d = [
        report for report in ordered_earlier if window_start <= report.generated < current.generated
    ]
    if not earlier_30d or not current.findings:
        return {}

    # One candidate entry per distinct canonical source URL (earliest citation in 30d window).
    candidates_by_url: dict[str, tuple[Report, Finding, Source, ConnectionItem, AnchorProfile]] = {}
    corpus_profiles_by_url: dict[str, AnchorProfile] = {}

    for report in earlier_30d:
        for finding in report.findings:
            for source in finding.sources:
                canonical = safe_canonical_url(source.url) or source.url
                if canonical in candidates_by_url:
                    continue
                item = _finding_connection_item(report, finding, source)
                profile = extract_profile(item)
                candidates_by_url[canonical] = (report, finding, source, item, profile)
                corpus_profiles_by_url[canonical] = profile

    for finding in current.findings:
        for source in finding.sources:
            canonical = safe_canonical_url(source.url) or source.url
            if canonical not in corpus_profiles_by_url:
                item = _finding_connection_item(current, finding, source)
                corpus_profiles_by_url[canonical] = extract_profile(item)

    corpus_size, anchor_counts = corpus_anchor_doc_counts(corpus_profiles_by_url.values())
    related_by_finding: dict[int, tuple[RelatedCoverage, ...]] = {}

    for finding in current.findings:
        current_urls = {safe_canonical_url(source.url) or source.url for source in finding.sources}
        current_item = _finding_connection_item(current, finding)
        current_profile = extract_profile(current_item)

        matches_by_target: dict[tuple[str, int], RelatedCoverage] = {}
        for cand_url, (
            cand_report,
            cand_finding,
            cand_source,
            cand_item,
            cand_profile,
        ) in candidates_by_url.items():
            if cand_url in current_urls:
                continue
            evaluation = evaluate_connection(
                current_item,
                cand_item,
                source_profile=current_profile,
                target_profile=cand_profile,
                corpus_size=corpus_size,
                anchor_doc_counts=anchor_counts,
            )
            if (
                not evaluation.connected
                or evaluation.basis is None
                or evaluation.days_apart is None
            ):
                continue
            if evaluation.basis == "inferred_30d_thread" and not (
                _inferred_thread_corroborated_across_finding_and_source(
                    evaluation.shared_terms, finding, cand_finding, cand_source
                )
            ):
                continue
            rel = RelatedCoverage(
                report=cand_report,
                finding=cand_finding,
                source=cand_source,
                basis=evaluation.basis,
                epistemic_label=evaluation.epistemic_label or evaluation.basis,
                days_apart=evaluation.days_apart,
                shared_terms=evaluation.shared_terms,
                corroborating_terms=evaluation.corroborating_terms,
            )
            target_key = (cand_report.key, cand_finding.number)
            existing = matches_by_target.get(target_key)
            if existing is None or BASIS_RANK[rel.basis] < BASIS_RANK[existing.basis]:
                matches_by_target[target_key] = rel

        ranked = sorted(
            matches_by_target.values(),
            key=lambda rel: (
                BASIS_RANK[rel.basis],
                0 if rel.finding.control_id != finding.control_id else 1,
                rel.days_apart,
                -rel.report.generated.timestamp(),
                rel.report.key,
                rel.finding.number,
            ),
        )[:MAX_CONNECTIONS_PER_ITEM]
        if ranked:
            related_by_finding[finding.number] = tuple(ranked)

    return related_by_finding


def current_coverage(current: Report, reports: Iterable[Report]) -> CurrentCoverage:
    """Compare the current report with every strictly earlier comparable report."""
    earlier = [report for report in reports if report.generated < current.generated]
    ordered_earlier = _ordered(earlier)
    by_url, _ = first_citations(ordered_earlier)
    related_by_finding = _related_30d_for_current(current, ordered_earlier)
    rows = tuple(
        FindingCoverage(
            finding=finding,
            sources=tuple(
                SourceStatus(
                    source=source,
                    earlier=by_url.get(_canonical_source_url(source.url)),
                )
                for source in finding.sources
            ),
            related=related_by_finding.get(finding.number, ()),
        )
        for finding in current.findings
    )
    ordered = tuple(row for row in rows if row.has_new_source) + tuple(
        row for row in rows if not row.has_new_source
    )
    return CurrentCoverage(
        findings=ordered,
        earlier_reports=len(ordered_earlier),
        first_comparable=ordered_earlier[0].generated if ordered_earlier else None,
    )


def _gaps(start: datetime, end: datetime, reports: Sequence[Report]) -> tuple[Gap, ...]:
    """UTC calendar intervals inside [start, end] with no comparable report."""
    times = sorted(report.generated for report in reports)
    segments: list[Gap] = []
    day = start.date()
    while day <= end.date():
        day_start = datetime.combine(day, time(0), tzinfo=UTC)
        day_end = day_start + timedelta(days=1)
        seg_start, seg_end = max(day_start, start), min(day_end, end)
        covered = any(seg_start <= t < seg_end or (t == end and seg_end == end) for t in times)
        if not covered:
            whole = seg_start == day_start and seg_end == day_end
            if whole and segments and segments[-1].whole_days and segments[-1].end == seg_start:
                segments[-1] = Gap(start=segments[-1].start, end=seg_end, whole_days=True)
            else:
                segments.append(Gap(start=seg_start, end=seg_end, whole_days=whole))
        day += timedelta(days=1)
    return tuple(segments)


def window_view(
    anchor: datetime, reports: Iterable[Report], excluded: Iterable[Excluded]
) -> WindowView:
    """Distinct (control, URL) pairs cited inside the 30 days ending at ``anchor``."""
    all_reports = _ordered(reports)
    start, end = anchor - WINDOW, anchor
    inside = [report for report in all_reports if start <= report.generated <= end]
    _, by_control = first_citations(all_reports)
    members: dict[tuple[str, str], WindowEntry] = {}
    for report in inside:
        for finding in report.findings:
            for source in finding.sources:
                canonical = _canonical_source_url(source.url)
                key = (finding.control_id, canonical)
                if key not in members:
                    first = by_control[key]
                    members[key] = WindowEntry(
                        control_id=finding.control_id,
                        url=source.url,
                        first=first,
                        predates_window=first.report.generated < start,
                    )
    groups = []
    for control_id in CONTROLS:
        entries = sorted(
            (entry for entry in members.values() if entry.control_id == control_id),
            key=lambda entry: (
                -entry.first.report.generated.timestamp(),
                entry.first.report.key,
                entry.first.finding.number,
                entry.url,
            ),
        )
        if entries:
            groups.append(ControlGroup(control_id=control_id, entries=tuple(entries)))
    reasons: dict[str, int] = {}
    for item in sorted(excluded, key=lambda item: item.key):
        reasons[item.reason] = reasons.get(item.reason, 0) + 1
    return WindowView(
        start=start,
        end=end,
        reports_in_window=len(inside),
        groups=tuple(groups),
        gaps=_gaps(start, end, inside),
        older_reports=sum(1 for report in all_reports if report.generated < start),
        newer_reports=sum(1 for report in all_reports if report.generated > end),
        excluded_by_reason={key: reasons[key] for key in EXCLUSION_TEXT if key in reasons},
    )


def _missing_utc_dates(
    range_start: datetime,
    range_end: datetime,
    reports: Sequence[Report],
    *,
    inclusive_end: bool,
) -> list[str]:
    """UTC calendar dates overlapped by the range that carry no comparable report."""
    times = sorted(report.generated.astimezone(UTC) for report in reports)
    missing: list[str] = []
    day = range_start.date()
    while day <= range_end.date():
        day_start = datetime.combine(day, time(0), tzinfo=UTC)
        day_end = day_start + timedelta(days=1)
        seg_start, seg_end = max(day_start, range_start), min(day_end, range_end)
        if seg_start < seg_end or (inclusive_end and seg_start == seg_end == range_end):
            covered = any(
                (seg_start <= t < seg_end)
                or (inclusive_end and t == range_end and seg_end == range_end)
                for t in times
            )
            if not covered:
                missing.append(day.isoformat())
        day += timedelta(days=1)
    return missing


def control_trends_payload(
    anchor: datetime,
    reports: Iterable[Report],
    excluded: Iterable[Excluded],
) -> dict[str, Any]:
    """Deterministic schema v1 30-day control-area velocity and prior-window comparison."""
    end = anchor.astimezone(UTC)
    start = end - WINDOW
    prior_start = start - WINDOW

    all_reports = _ordered(reports)
    in_window = [
        report for report in all_reports if start <= report.generated.astimezone(UTC) <= end
    ]
    in_prior = [
        report for report in all_reports if prior_start <= report.generated.astimezone(UTC) < start
    ]
    older_comparable = [
        report for report in all_reports if report.generated.astimezone(UTC) < prior_start
    ]
    earliest_comparable = all_reports[0].generated.astimezone(UTC) if all_reports else None

    excluded_list = list(excluded)
    excluded_in_prior = [
        item for item in excluded_list if prior_start <= item.generated.astimezone(UTC) < start
    ]
    excluded_counts = {key: 0 for key in EXCLUSION_TEXT}
    for item in excluded_list:
        if item.reason in excluded_counts:
            excluded_counts[item.reason] += 1

    missing_window = _missing_utc_dates(start, end, in_window, inclusive_end=True)
    missing_prior = _missing_utc_dates(prior_start, start, in_prior, inclusive_end=False)

    prior_window_comparable = (
        len(in_prior) > 0
        and earliest_comparable is not None
        and earliest_comparable <= prior_start
        and len(excluded_in_prior) == 0
    )

    if len(in_window) == 0:
        global_unmeasured_reason: str | None = (
            "No comparable v5/v6/v7 reports fall in the current 30-day window."
        )
    elif len(in_prior) == 0 or earliest_comparable is None:
        global_unmeasured_reason = (
            "No comparable v5/v6/v7 reports fall in the prior 30-day window."
        )
    elif earliest_comparable > prior_start:
        global_unmeasured_reason = (
            f"Comparable v5/v6/v7 report history begins at {_iso(earliest_comparable)}, "
            f"after the prior 30-day window start ({_iso(prior_start)})."
        )
    elif excluded_in_prior:
        global_unmeasured_reason = (
            f"{_plural(len(excluded_in_prior), 'archived report in the prior 30-day window is', 'archived reports in the prior 30-day window are')} "
            "not comparable under the v5/v6/v7 plan contract."
        )
    else:
        global_unmeasured_reason = None

    current_urls: dict[str, set[str]] = {control_id: set() for control_id in CONTROLS}
    current_findings: dict[str, int] = {control_id: 0 for control_id in CONTROLS}
    for report in in_window:
        for finding in report.findings:
            if finding.control_id not in current_urls:
                continue
            current_findings[finding.control_id] += 1
            for source in finding.sources:
                current_urls[finding.control_id].add(_canonical_source_url(source.url))

    prior_urls: dict[str, set[str]] = {control_id: set() for control_id in CONTROLS}
    for report in in_prior:
        for finding in report.findings:
            if finding.control_id not in prior_urls:
                continue
            for source in finding.sources:
                prior_urls[finding.control_id].add(_canonical_source_url(source.url))

    has_partial_date_coverage = bool(missing_window or missing_prior)
    controls_rows: list[dict[str, Any]] = []
    for control_id in CONTROLS:
        distinct_30d = len(current_urls[control_id])
        findings_30d = current_findings[control_id]
        catalog_start = CONTROL_CATALOG_START.get(control_id)
        if global_unmeasured_reason is not None:
            prior_count: int | None = None
            delta: int | None = None
            state = "unmeasured"
            reason: str | None = global_unmeasured_reason
        elif catalog_start is not None and prior_start < catalog_start:
            prior_count = None
            delta = None
            state = "unmeasured"
            reason = (
                f"Control area was added to the catalog on {_iso(catalog_start)} "
                "and was not measured across the full prior 30-day window."
            )
        else:
            prior_count = len(prior_urls[control_id])
            delta = distinct_30d - prior_count
            state = "partial_date_coverage" if has_partial_date_coverage else "measured"
            reason = None
        controls_rows.append(
            {
                "control_id": control_id,
                "control_label": _control(control_id),
                "distinct_sources_30d": distinct_30d,
                "findings_30d": findings_30d,
                "prior_distinct_sources_30d": prior_count,
                "distinct_sources_delta": delta,
                "comparison_state": state,
                "unmeasured_reason": reason,
            }
        )

    return {
        "schema_version": CONTROL_TRENDS_SCHEMA_VERSION,
        "generated_at": _iso(end),
        "window_days": WINDOW.days,
        "window_start": _iso(start),
        "window_end": _iso(end),
        "epistemic_disclosure": CONTROL_TRENDS_EPISTEMIC_DISCLOSURE,
        "coverage": {
            "comparable_reports_in_window": len(in_window),
            "comparable_reports_in_prior_window": len(in_prior),
            "older_comparable_reports": len(older_comparable),
            "excluded_counts": excluded_counts,
            "missing_utc_dates_in_window": missing_window,
            "missing_utc_dates_in_prior_window": missing_prior,
            "prior_window_comparable": prior_window_comparable,
        },
        "controls": controls_rows,
    }


def build_views(
    current: Report | None,
    anchor: datetime,
    reports: Sequence[Report],
    excluded: Sequence[Excluded],
) -> tuple[str, str]:
    """Both history surfaces as HTML: (current-report block, archive section)."""
    current_html = earlier_coverage_html(current, reports) if current is not None else ""
    trends = control_trends_payload(anchor, reports, excluded)
    return current_html, sources_by_control_html(
        window_view(anchor, reports, excluded), trends=trends
    )


# ----- Rendering -----


def _iso(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _date(value: datetime) -> str:
    return f"{value.strftime('%B')} {value.day}, {value.year}"


def _minute(value: datetime) -> str:
    return f"{_date(value)} at {value.strftime('%H:%M')} UTC"


def _second(value: datetime) -> str:
    return f"{_date(value)}, {value.strftime('%H:%M:%S')} UTC"


def _time(value: datetime, text: str) -> str:
    return f'<time datetime="{escape(_iso(value), quote=True)}">{escape(text)}</time>'


def _http_url(url: str) -> bool:
    try:
        return urlsplit(url.strip()).scheme.lower() in {"http", "https"}
    except ValueError:
        return False


def _source_link(source_url: str, title: str) -> str:
    if _http_url(source_url):
        return f'<a href="{escape(source_url, quote=True)}">{escape(title)}</a>'
    return escape(title)


def _finding_href(citation: Citation, prefix: str) -> str | None:
    if citation.finding.number not in citation.report.anchors:
        return None
    return f"{prefix}{citation.report.key}/#finding-{citation.finding.number}"


def _control(control_id: str) -> str:
    entry = CONTROLS.get(control_id)
    return entry[0] if entry else control_id


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def _related_finding_href(rel: RelatedCoverage, prefix: str) -> str | None:
    if rel.finding.number not in rel.report.anchors:
        return None
    return f"{prefix}{rel.report.key}/#finding-{rel.finding.number}"


def _related_coverage_html(current: Report, coverage: CurrentCoverage) -> str:
    rows_with_related = sorted(
        (row for row in coverage.findings if row.related),
        key=lambda row: row.finding.number,
    )
    if not rows_with_related:
        return ""
    thread_items = []
    for row in rows_with_related:
        number = row.finding.number
        label = escape(row.finding.label)
        heading = f'<a href="#finding-{number}">{label}</a>' if number in current.anchors else label
        current_control = _control(row.finding.control_id)
        rel_lines = []
        for rel in row.related:
            href = _related_finding_href(rel, "archive/")
            target_label = escape(rel.finding.label)
            target = (
                f'<a href="{escape(href, quote=True)}">{target_label}</a>' if href else target_label
            )
            when = _time(rel.report.generated, _minute(rel.report.generated))
            delta = f"{_plural(rel.days_apart, 'day', 'days')} earlier"
            prior_control = _control(rel.finding.control_id)
            if rel.finding.control_id != row.finding.control_id:
                control_note = (
                    f'<span class="history-trajectory">'
                    f"{escape(prior_control)} → {escape(current_control)}"
                    f"</span>"
                )
            else:
                control_note = f"under {escape(prior_control)}"
            terms = ", ".join(escape(term) for term in rel.shared_terms)
            if rel.basis == "same_cve":
                detail = f"distinct source; shared CVE: {terms}"
            elif rel.basis == "cites_prior_source":
                detail = "distinct source; cites prior source"
            else:
                anchor_word = "anchor" if len(rel.shared_terms) == 1 else "anchors"
                detail = (
                    f"potentially related within 30 days; distinct source; "
                    f"shared {anchor_word}: {terms}"
                )
            rel_lines.append(
                f'<li><span class="history-basis">{escape(rel.epistemic_label)}</span>: '
                f"{target} ({when}, {delta}; {control_note}; {detail}).</li>"
            )
        thread_items.append(
            f'<li>{heading}<ul class="history-sources">{"".join(rel_lines)}</ul></li>'
        )
    return (
        '<div class="history-related" aria-labelledby="related-coverage-title">'
        '<h3 id="related-coverage-title">Related earlier coverage within 30 days</h3>'
        f'<p class="history-disclosure">{escape(EPISTEMIC_DISCLOSURE)}</p>'
        f'<ul class="history-threads">{"".join(thread_items)}</ul>'
        "</div>"
    )


def earlier_coverage_html(current: Report, reports: Iterable[Report]) -> str:
    coverage = current_coverage(current, reports)
    total = len(current.findings)
    if total == 0:
        return ""
    if coverage.first_comparable is None:
        scope = (
            "No earlier report in this archive is comparable, so the comparable retained "
            "history starts with this report."
        )
    else:
        scope = (
            f"Compared with the {_plural(coverage.earlier_reports, 'earlier report', 'earlier reports')} "
            f"that carry a structured plan reproducing their text, published since "
            f"{_time(coverage.first_comparable, _minute(coverage.first_comparable))}. "
            "Older reports are not compared, so “first cited” means first in that comparable retained history."
        )
    items = []
    for row in coverage.findings:
        number = row.finding.number
        label = escape(row.finding.label)
        heading = f'<a href="#finding-{number}">{label}</a>' if number in current.anchors else label
        lines = []
        for status in row.sources:
            source = _source_link(status.source.url, status.source.title)
            if status.earlier is None:
                lines.append(f"<li>{source}: first cited in this report.</li>")
                continue
            citation = status.earlier
            href = _finding_href(citation, "archive/")
            where = (
                f'<a href="{escape(href, quote=True)}">in that report</a>'
                if href
                else f"in the report generated {_time(citation.report.generated, _minute(citation.report.generated))}"
            )
            lines.append(
                f"<li>{source}: first cited "
                f"{_time(citation.report.generated, _minute(citation.report.generated))}, "
                f"{where}, under {escape(_control(citation.finding.control_id))}.</li>"
            )
        items.append(f'<li>{heading}<ul class="history-sources">{"".join(lines)}</ul></li>')
    summary = (
        f"{coverage.new_findings} of this report's {_plural(total, 'finding', 'findings')} "
        f"{'cites' if coverage.new_findings == 1 else 'cite'} at least one source that no earlier report "
        "in the comparable retained history cited."
    )
    related_html = _related_coverage_html(current, coverage)
    # A briefing card: result first, method last, listed by the contents index.
    return (
        '<section class="card history-section" aria-labelledby="earlier-coverage-title">'
        '<h2 id="earlier-coverage-title">Earlier coverage</h2>'
        f"<p>{summary}</p>"
        f'<ol class="history-findings">{"".join(items)}</ol>'
        f"{related_html}"
        f"<p>{scope}</p>"
        '<p><a href="archive/#sources-by-control">Sources by control, last 30 days</a></p>'
        "</section>"
    )


def _gap_text(gap: Gap) -> str:
    if gap.whole_days:
        last = gap.end - timedelta(days=1)
        if last.date() == gap.start.date():
            return f"{gap.start.strftime('%B')} {gap.start.day}"
        if last.month == gap.start.month:
            return f"{gap.start.strftime('%B')} {gap.start.day}–{last.day}"
        return f"{gap.start.strftime('%B')} {gap.start.day}–{last.strftime('%B')} {last.day}"
    day = f"{gap.start.strftime('%B')} {gap.start.day}"
    if gap.start.time() != time(0):
        return f"{day} from {gap.start.strftime('%H:%M')} UTC"
    return f"{day} until {gap.end.strftime('%H:%M')} UTC"


def _format_delta(delta: int) -> str:
    if delta > 0:
        return f"+{delta}"
    return str(delta)


def _control_activity_note(coverage: dict[str, Any]) -> str:
    in_window = coverage["comparable_reports_in_window"]
    in_prior = coverage["comparable_reports_in_prior_window"]
    missing_win = coverage["missing_utc_dates_in_window"]
    missing_prior = coverage["missing_utc_dates_in_prior_window"]
    if in_window == 0:
        return (
            "No comparable v5/v6/v7 reports fall in this 30-day window; "
            "prior-window comparisons are unmeasured."
        )
    if not coverage["prior_window_comparable"]:
        base = (
            "Prior 30-day comparison is unmeasured because comparable v5/v6/v7 history "
            "does not span the full prior 30-day window."
        )
        if missing_win:
            return (
                f"{base} Missing UTC dates in the current window "
                f"({', '.join(missing_win)}) remain unknown rather than zero."
            )
        return base
    parts = [
        f"Compared against the prior 30-day window ({_plural(in_prior, 'comparable report', 'comparable reports')})."
    ]
    gap_parts = []
    if missing_win:
        gap_parts.append(f"current window ({', '.join(missing_win)})")
    if missing_prior:
        gap_parts.append(f"prior window ({', '.join(missing_prior)})")
    if gap_parts:
        parts.append(
            "Missing UTC dates leave those intervals unknown rather than zero: "
            + "; ".join(gap_parts)
            + "."
        )
    else:
        parts.append("Both 30-day windows have complete UTC date coverage.")
    return " ".join(parts)


def control_activity_html(trends: dict[str, Any]) -> str:
    """Compact scannable 30-day control-area velocity overview for /archive/."""
    coverage = trends["coverage"]
    note = _control_activity_note(coverage)
    rows_html: list[str] = []
    for row in trends["controls"]:
        control_id = str(row["control_id"])
        label = str(row["control_label"])
        sources_30d = int(row["distinct_sources_30d"])
        findings_30d = int(row["findings_30d"])
        prior = row["prior_distinct_sources_30d"]
        delta = row["distinct_sources_delta"]
        state = str(row["comparison_state"])
        reason = row["unmeasured_reason"]

        if state == "unmeasured":
            prior_cell = '<span class="control-activity-unmeasured">Unmeasured</span>'
            catalog_start = CONTROL_CATALOG_START.get(control_id)
            if catalog_start is not None and isinstance(reason, str) and "added to the catalog" in reason:
                short_note = f"Added {_date(catalog_start)}"
            else:
                short_note = "Unmeasured"
            title_attr = f' title="{escape(str(reason), quote=True)}"' if reason else ""
            change_cell = f'<span class="control-activity-state"{title_attr}>{escape(short_note)}</span>'
        else:
            assert isinstance(prior, int) and isinstance(delta, int)
            prior_cell = str(prior)
            delta_text = escape(_format_delta(delta))
            if state == "partial_date_coverage":
                change_cell = (
                    f'{delta_text} <span class="control-activity-state">(partial coverage)</span>'
                )
            else:
                change_cell = delta_text

        row_classes = "control-activity-row is-quiet" if sources_30d == 0 else "control-activity-row"
        rows_html.append(
            f'<tr class="{row_classes}" data-control-id="{escape(control_id, quote=True)}" '
            f'data-comparison-state="{escape(state, quote=True)}">'
            f'<th scope="row">{escape(label)}</th>'
            f"<td>{sources_30d}</td>"
            f"<td>{findings_30d}</td>"
            f"<td>{prior_cell}</td>"
            f"<td>{change_cell}</td>"
            "</tr>"
        )
    return (
        '<div class="control-activity" aria-labelledby="control-activity-title">'
        '<div class="control-activity-header">'
        '<h3 id="control-activity-title">Control-area activity (30d)</h3>'
        '<a class="control-activity-json" href="/control-trends.json">Control trends (JSON)</a>'
        "</div>"
        f'<p class="control-activity-note">{escape(note)}</p>'
        '<div class="control-activity-wrap">'
        '<table class="control-activity-table">'
        "<thead><tr>"
        '<th scope="col">Control area</th>'
        '<th scope="col">30d sources</th>'
        '<th scope="col">30d findings</th>'
        '<th scope="col">Prior 30d</th>'
        '<th scope="col">Change</th>'
        "</tr></thead>"
        f'<tbody>{"".join(rows_html)}</tbody>'
        "</table>"
        "</div>"
        "</div>"
    )


def sources_by_control_html(view: WindowView, trends: dict[str, Any] | None = None) -> str:
    window = f"{_time(view.start, _second(view.start))} to {_time(view.end, _second(view.end))}"
    sentences = [
        f"Sources cited by the {_plural(view.reports_in_window, 'report', 'reports')} published from "
        f"{window} whose structured plan reproduces their published text.",
    ]
    if view.gaps:
        sentences.append(
            "No such report falls in these UTC intervals: "
            + ", ".join(escape(_gap_text(gap)) for gap in view.gaps)
            + "; nothing is known about those intervals from here."
        )
    if view.older_reports:
        sentences.append(
            f"{_plural(view.older_reports, 'comparable report is', 'comparable reports are')} older than this window; "
            "a source they first cited is shown with that earlier time."
        )
    if view.newer_reports:
        sentences.append(
            f"{_plural(view.newer_reports, 'comparable report is', 'comparable reports are')} newer than the current report and not included."
        )
    for reason, count in view.excluded_by_reason.items():
        one, many = EXCLUSION_TEXT[reason]
        sentences.append(
            f"{count} {one if count == 1 else many} and {'is' if count == 1 else 'are'} listed below but not included."
        )
    sentences.append("A control is a topic: sources under one control are not one event.")
    groups = []
    for group in view.groups:
        entries = []
        for entry in group.entries:
            first = entry.first
            href = _finding_href(first, "")
            when = _time(first.report.generated, _minute(first.report.generated))
            where = (
                f'<a href="{escape(href, quote=True)}">first cited {when}</a>'
                if href
                else f"first cited {when}"
            )
            note = " (before this window)" if entry.predates_window else ""
            entries.append(
                f'<li>{_source_link(entry.url, first.title)} <span class="history-meta">{where}{note}</span></li>'
            )
        count = len(group.entries)
        groups.append(
            f'<details class="history-control"><summary>{escape(_control(group.control_id))} · '
            f'{count} {"source" if count == 1 else "sources"}</summary><ol>{"".join(entries)}</ol></details>'
        )
    if groups:
        body = "".join(groups)
    elif view.reports_in_window:
        # A comparable plan may carry no control findings, so nothing to group.
        body = (
            f"<p>The {_plural(view.reports_in_window, 'report in this window cites', 'reports in this window cite')} "
            "no finding sources to group by control.</p>"
        )
    else:
        body = "<p>No comparable report falls in this window.</p>"
    activity = f"\n        {control_activity_html(trends)}" if trends is not None else ""
    return f"""      <section class="history-shell" id="sources-by-control" aria-labelledby="sources-by-control-title">
        <h2 id="sources-by-control-title">Sources by control, last 30 days</h2>
        <p class="history-scope">{" ".join(sentences)}</p>{activity}
        {body}
      </section>
"""
