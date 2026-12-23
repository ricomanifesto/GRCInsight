"""Contract tests for 30-day control-area velocity and prior-window comparison."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "agent"))

import build_site  # noqa: E402
import build_static_artifact  # noqa: E402
import check_site_report  # noqa: E402
import source_history  # noqa: E402
from core.report_plan import CONTROLS  # noqa: E402

UTC = timezone.utc
FindingSpec = tuple[str, list[tuple[str, str]]]


def _report(
    generated: datetime,
    *findings: FindingSpec,
) -> source_history.Report:
    utc_time = generated.astimezone(UTC)
    built = tuple(
        source_history.Finding(
            number=index,
            control_id=control_id,
            label=f"Finding {index}",
            sources=tuple(source_history.Source(url=url, title=title) for url, title in sources),
        )
        for index, (control_id, sources) in enumerate(findings, start=1)
    )
    return source_history.Report(
        key=utc_time.strftime("%Y-%m-%dT%H-%M-%SZ"),
        generated=utc_time,
        findings=built,
        anchors=frozenset(f.number for f in built),
    )


def _daily_series(
    start_day: datetime,
    days: int,
    findings_for_day: Callable[[int, datetime], list[FindingSpec]],
) -> list[source_history.Report]:
    reports: list[source_history.Report] = []
    for offset in range(days):
        ts = start_day + timedelta(days=offset)
        reports.append(_report(ts, *findings_for_day(offset, ts)))
    return reports


def test_full_comparable_prior_window_measures_all_nine_controls_and_preserves_zeros() -> None:
    # Anchor in March 2027 so all 9 controls (including active_exploitation_response,
    # added 2026-12-09T19:29:43Z) span both 30-day windows completely.
    anchor = datetime(2027, 3, 15, 12, 0, 0, tzinfo=UTC)
    prior_start = anchor - timedelta(days=60)
    older_report = _report(
        prior_start - timedelta(hours=1),
        ("governance", [("https://example.test/older", "Older")]),
    )

    # One report every day for 61 days starting at prior_start (covers prior_start through anchor).
    def make_day(offset: int, _ts: datetime) -> list[FindingSpec]:
        if offset < 30:
            # Prior window: 2 distinct access_management sources (one repeated with case/fragment),
            # 1 vulnerability_management source, 0 for all other controls.
            if offset == 0:
                return [
                    ("access_management", [("https://example.test/prior-am-1", "Prior AM 1")]),
                    (
                        "vulnerability_management",
                        [("https://example.test/prior-vm-1", "Prior VM 1")],
                    ),
                ]
            if offset == 5:
                return [
                    (
                        "access_management",
                        [
                            ("HTTPS://EXAMPLE.TEST:443/prior-am-1#dup", "Prior AM 1 Dup"),
                            ("https://example.test/prior-am-2", "Prior AM 2"),
                        ],
                    )
                ]
            return []
        # Current 30-day window (offset 30..60): 3 distinct access_management sources,
        # 1 active_exploitation_response source, 0 for quiet controls.
        if offset == 30:
            return [
                ("access_management", [("https://example.test/cur-am-1", "Cur AM 1")]),
                (
                    "active_exploitation_response",
                    [("https://example.test/cur-aer-1", "Cur AER 1")],
                ),
            ]
        if offset == 45:
            return [
                ("access_management", [("https://example.test/cur-am-2", "Cur AM 2")]),
                ("access_management", [("https://example.test/cur-am-3", "Cur AM 3")]),
            ]
        return []

    # One report every day for 61 days starting at prior_start, plus a morning report
    # on window_start's UTC date so [00:00Z, 12:00Z) in the prior window is also covered.
    window_start = anchor - timedelta(days=30)
    prior_boundary_morning = _report(window_start - timedelta(hours=1))
    reports = [older_report, prior_boundary_morning, *_daily_series(prior_start, 61, make_day)]
    payload = source_history.control_trends_payload(anchor, reports, [])

    assert payload["schema_version"] == 1
    assert type(payload["schema_version"]) is int
    assert payload["window_days"] == 30
    assert payload["generated_at"] == "2027-03-15T12:00:00Z"
    assert payload["window_start"] == "2027-02-13T12:00:00Z"
    assert payload["window_end"] == "2027-03-15T12:00:00Z"

    cov = payload["coverage"]
    assert cov["comparable_reports_in_window"] == 31
    assert cov["comparable_reports_in_prior_window"] == 31
    assert cov["older_comparable_reports"] == 1
    assert cov["excluded_counts"] == {
        "no_plan": 0,
        "older_version": 0,
        "not_reproduced": 0,
        "manifest_unavailable": 0,
    }
    assert cov["missing_utc_dates_in_window"] == []
    assert cov["missing_utc_dates_in_prior_window"] == []
    assert cov["prior_window_comparable"] is True

    by_id = {row["control_id"]: row for row in payload["controls"]}
    assert [row["control_id"] for row in payload["controls"]] == list(CONTROLS.keys())

    assert by_id["access_management"] == {
        "control_id": "access_management",
        "control_label": "Access management",
        "distinct_sources_30d": 3,
        "findings_30d": 3,
        "prior_distinct_sources_30d": 2,
        "distinct_sources_delta": 1,
        "comparison_state": "measured",
        "unmeasured_reason": None,
    }
    assert by_id["vulnerability_management"] == {
        "control_id": "vulnerability_management",
        "control_label": "Vulnerability management",
        "distinct_sources_30d": 0,
        "findings_30d": 0,
        "prior_distinct_sources_30d": 1,
        "distinct_sources_delta": -1,
        "comparison_state": "measured",
        "unmeasured_reason": None,
    }
    assert by_id["active_exploitation_response"] == {
        "control_id": "active_exploitation_response",
        "control_label": "Active exploitation response",
        "distinct_sources_30d": 1,
        "findings_30d": 1,
        "prior_distinct_sources_30d": 0,
        "distinct_sources_delta": 1,
        "comparison_state": "measured",
        "unmeasured_reason": None,
    }
    # Quiet controls genuinely measured at 0 emit integer 0 (never null).
    assert by_id["change_management"] == {
        "control_id": "change_management",
        "control_label": "Change management",
        "distinct_sources_30d": 0,
        "findings_30d": 0,
        "prior_distinct_sources_30d": 0,
        "distinct_sources_delta": 0,
        "comparison_state": "measured",
        "unmeasured_reason": None,
    }

    html = source_history.sources_by_control_html(
        source_history.window_view(anchor, reports, []), trends=payload
    )
    assert 'id="control-activity-title">Control-area activity (30d)</h3>' in html
    assert 'href="/control-trends.json"' in html
    assert "Both 30-day windows have complete UTC date coverage." in html
    assert html.index('id="control-activity-title"') < html.index(
        '<details class="history-control">'
    )
    assert 'class="control-activity-row is-quiet" data-control-id="change_management"' in html


def test_canonical_url_variants_in_current_window_agree_across_archive_and_trends() -> None:
    anchor = datetime(2027, 3, 15, 12, 0, 0, tzinfo=UTC)
    earlier = anchor - timedelta(days=2)
    reports = [
        _report(
            earlier,
            ("access_management", [("https://example.test/advisory", "Advisory")]),
        ),
        _report(
            anchor,
            (
                "access_management",
                [("HTTPS://EXAMPLE.TEST:443/advisory#section", "Advisory (fragment)")],
            ),
        ),
    ]
    payload = source_history.control_trends_payload(anchor, reports, [])
    by_id = {row["control_id"]: row for row in payload["controls"]}
    assert by_id["access_management"]["distinct_sources_30d"] == 1
    assert by_id["access_management"]["findings_30d"] == 2

    view = source_history.window_view(anchor, reports, [])
    history_html = source_history.sources_by_control_html(view, trends=payload)
    assert "<summary>Access management · 1 source</summary>" in history_html

    archive_html = build_site.archive_index_html([], history_html=history_html)
    check_site_report.validate_control_trends(
        json.dumps(payload),
        {"generated": "2027-03-15T12:00:00Z"},
        archive_html,
    )


def test_unmeasured_prior_window_emits_null_deltas_not_zero() -> None:
    anchor = datetime(2027, 3, 15, 12, 0, 0, tzinfo=UTC)
    window_start = anchor - timedelta(days=30)

    # Case 1: Zero comparable reports in prior window.
    cur_only = [
        _report(anchor, ("monitoring", [("https://example.test/m1", "M1")])),
    ]
    payload_no_prior = source_history.control_trends_payload(anchor, cur_only, [])
    assert payload_no_prior["coverage"]["prior_window_comparable"] is False
    for row in payload_no_prior["controls"]:
        assert row["prior_distinct_sources_30d"] is None
        assert row["distinct_sources_delta"] is None
        assert row["comparison_state"] == "unmeasured"
        assert "prior 30-day window" in row["unmeasured_reason"]

    # Case 2: Earliest comparable report starts inside the prior window (after prior_start).
    late_start_reports = [
        _report(
            window_start - timedelta(days=10),
            ("monitoring", [("https://example.test/m0", "M0")]),
        ),
        _report(anchor, ("monitoring", [("https://example.test/m1", "M1")])),
    ]
    payload_late = source_history.control_trends_payload(anchor, late_start_reports, [])
    assert payload_late["coverage"]["comparable_reports_in_prior_window"] == 1
    assert payload_late["coverage"]["prior_window_comparable"] is False
    for row in payload_late["controls"]:
        assert row["prior_distinct_sources_30d"] is None
        assert row["distinct_sources_delta"] is None
        assert row["comparison_state"] == "unmeasured"
        assert "begins at" in row["unmeasured_reason"]

    # Case 3: Pre-plan / excluded report falls inside the prior 30-day window.
    prior_start = window_start - timedelta(days=30)
    with_prior_excluded = source_history.control_trends_payload(
        anchor,
        [
            _report(prior_start, ("monitoring", [("https://example.test/m0", "M0")])),
            _report(anchor, ("monitoring", [("https://example.test/m1", "M1")])),
        ],
        [
            source_history.Excluded(
                key="2027-01-20T12-00-00Z",
                generated=window_start - timedelta(days=15),
                reason="no_plan",
            )
        ],
    )
    assert with_prior_excluded["coverage"]["prior_window_comparable"] is False
    assert with_prior_excluded["coverage"]["excluded_counts"]["no_plan"] == 1
    for row in with_prior_excluded["controls"]:
        assert row["prior_distinct_sources_30d"] is None
        assert row["distinct_sources_delta"] is None
        assert row["comparison_state"] == "unmeasured"
        assert "not comparable" in row["unmeasured_reason"]


def test_missing_utc_dates_set_partial_date_coverage_and_disclose_gaps() -> None:
    anchor = datetime(2026, 12, 23, 12, 0, 0, tzinfo=UTC)
    window_start = anchor - timedelta(days=30)
    prior_start = anchor - timedelta(days=60)
    # Cover every day EXCEPT 2026-12-20 in the current window (including the prior
    # morning segment on window_start's date).
    reports = [_report(window_start - timedelta(hours=1))]
    for offset in range(61):
        ts = prior_start + timedelta(days=offset)
        if ts.date().isoformat() == "2026-12-20":
            continue
        findings: list[FindingSpec] = (
            [("incident_response", [(f"https://example.test/ir-{offset}", f"IR {offset}")])]
            if offset in (0, 35)
            else []
        )
        reports.append(_report(ts, *findings))

    payload = source_history.control_trends_payload(anchor, reports, [])
    cov = payload["coverage"]
    assert cov["prior_window_comparable"] is True
    assert cov["missing_utc_dates_in_window"] == ["2026-12-20"]
    assert cov["missing_utc_dates_in_prior_window"] == []

    by_id = {row["control_id"]: row for row in payload["controls"]}
    assert by_id["incident_response"]["distinct_sources_30d"] == 1
    assert by_id["incident_response"]["prior_distinct_sources_30d"] == 1
    assert by_id["incident_response"]["distinct_sources_delta"] == 0
    assert by_id["incident_response"]["comparison_state"] == "partial_date_coverage"
    assert by_id["incident_response"]["unmeasured_reason"] is None

    # active_exploitation_response (added 2026-12-09T19:29:43Z) and
    # ai_and_agentic_governance (added 2026-12-23T18:00:00Z) were added after
    # prior_start, so both stay explicitly unmeasured rather than fabricating a 0 baseline.
    aer = by_id["active_exploitation_response"]
    assert aer["prior_distinct_sources_30d"] is None
    assert aer["distinct_sources_delta"] is None
    assert aer["comparison_state"] == "unmeasured"
    assert "2026-12-09T19:29:43Z" in aer["unmeasured_reason"]

    ai_gov = by_id["ai_and_agentic_governance"]
    assert ai_gov["prior_distinct_sources_30d"] is None
    assert ai_gov["distinct_sources_delta"] is None
    assert ai_gov["comparison_state"] == "unmeasured"
    assert "2026-12-23T18:00:00Z" in ai_gov["unmeasured_reason"]

    html = source_history.control_activity_html(payload)
    assert "2026-12-20" in html
    assert "(partial coverage)" in html
    assert "Added December 9, 2026" in html
    assert "Added December 23, 2026" in html


def test_control_trends_is_independent_of_local_timezone(monkeypatch: pytest.MonkeyPatch) -> None:
    anchor = datetime(2027, 3, 15, 0, 30, 0, tzinfo=UTC)
    prior_start = anchor - timedelta(days=60)
    reports = _daily_series(
        prior_start,
        61,
        lambda offset, _ts: (
            [("governance", [(f"https://example.test/g-{offset}", f"G {offset}")])]
            if offset in (0, 30)
            else []
        ),
    )
    snapshots = []
    for zone in ("UTC", "America/Chicago", "Asia/Kolkata"):
        monkeypatch.setenv("TZ", zone)
        time.tzset()
        snapshots.append(source_history.control_trends_payload(anchor, reports, []))
    time.tzset()
    assert all(snapshot == snapshots[0] for snapshot in snapshots)


@pytest.mark.parametrize(
    ("mutator", "pattern"),
    [
        (lambda _p: "{bad json", r"invalid JSON"),
        (lambda _p: "[]", r"must be an object"),
        (lambda p: json.dumps({**p, "extra": 1}), r"exact schema keys"),
        (lambda p: json.dumps({**p, "schema_version": "1.0.0"}), r"schema_version"),
        (lambda p: json.dumps({**p, "schema_version": 2}), r"schema_version"),
        (lambda p: json.dumps({**p, "window_days": 14}), r"window_days"),
        (
            lambda p: json.dumps({**p, "window_start": "2026-11-24T09:30:27.643057Z"}),
            r"window bounds",
        ),
        (
            lambda p: json.dumps({**p, "epistemic_disclosure": "Short \u2014 dash"}),
            r"epistemic_disclosure",
        ),
        (
            lambda p: json.dumps(
                {
                    **p,
                    "coverage": {
                        **p["coverage"],
                        "missing_utc_dates_in_window": ["2026-12-20", "2026-12-19"],
                    },
                }
            ),
            r"sorted and unique",
        ),
        (
            lambda p: json.dumps(
                {
                    **p,
                    "controls": [
                        (
                            {
                                **row,
                                "prior_distinct_sources_30d": 0,
                                "distinct_sources_delta": 53,
                            }
                            if row["control_id"] == "active_exploitation_response"
                            else row
                        )
                        for row in p["controls"]
                    ],
                }
            ),
            r"null prior/delta",
        ),
        (
            lambda p: json.dumps(
                {
                    **p,
                    "controls": [
                        (
                            {**row, "comparison_state": "measured"}
                            if row["control_id"] == "access_management"
                            else row
                        )
                        for row in p["controls"]
                    ],
                }
            ),
            r"missing UTC dates",
        ),
        (
            lambda p: json.dumps(
                {
                    **p,
                    "controls": [
                        (
                            {**row, "distinct_sources_delta": 999}
                            if row["control_id"] == "access_management"
                            else row
                        )
                        for row in p["controls"]
                    ],
                }
            ),
            r"distinct_sources_delta",
        ),
    ],
)
def test_validate_control_trends_rejects_schema_and_epistemic_defects(
    mutator: Callable[[dict[str, Any]], str],
    pattern: str,
) -> None:
    committed_text = (ROOT / "site" / "control-trends.json").read_text(encoding="utf-8")
    markdown = (ROOT / "site" / "index.md").read_text(encoding="utf-8")
    metadata = check_site_report.report_metadata(markdown)
    archive_html = (ROOT / "site" / "archive" / "index.html").read_text(encoding="utf-8")

    # Sanity check: committed artifact passes.
    valid = check_site_report.validate_control_trends(committed_text, metadata, archive_html)

    mutated = mutator(deepcopy(valid))
    with pytest.raises(SystemExit, match=pattern):
        check_site_report.validate_control_trends(mutated, metadata)


def test_committed_control_trends_archive_surface_and_workflow_wiring() -> None:
    trends = json.loads((ROOT / "site" / "control-trends.json").read_text(encoding="utf-8"))
    archive_html = (ROOT / "site" / "archive" / "index.html").read_text(encoding="utf-8")
    llms_text = (ROOT / "site" / "llms.txt").read_text(encoding="utf-8")
    workflow = (ROOT / ".github" / "workflows" / "generate-report.yml").read_text(encoding="utf-8")
    site_readme = (ROOT / "site" / "README.md").read_text(encoding="utf-8")

    assert trends["schema_version"] == 1
    assert len(trends["controls"]) == len(CONTROLS)
    assert "within each 30-day window" in trends["epistemic_disclosure"]
    assert "control-trends.json" in build_static_artifact.REQUIRED_FILES
    assert "https://grcinsight.ricomanifesto.com/control-trends.json" in llms_text
    assert (
        '<link rel="alternate" type="application/json" href="/control-trends.json" '
        'title="30-Day Control-Area Trends (JSON)">'
    ) in archive_html
    assert 'id="control-activity-title">Control-area activity (30d)</h3>' in archive_html
    assert 'href="/control-trends.json"' in archive_html
    assert "control-trends.json" in site_readme

    git_adds = [line.strip() for line in workflow.splitlines() if "git add site/" in line]
    assert len(git_adds) >= 4
    for line in git_adds:
        assert "site/control-trends.json" in line


def test_contract_v7_is_comparable_in_source_history_and_control_trends() -> None:
    assert (
        source_history.exclusion_reason(
            {"report_contract_version": 7, "report_plan": {}, "sources": []}
        )
        == "not_reproduced"
    )
    anchor = datetime(2027, 3, 15, 12, 0, 0, tzinfo=UTC)
    prior_start = anchor - timedelta(days=60)
    window_start = anchor - timedelta(days=30)
    reports = [
        _report(window_start - timedelta(hours=1)),
        *_daily_series(
            prior_start,
            61,
            lambda offset, _ts: (
                [
                    (
                        "ai_and_agentic_governance",
                        [(f"https://example.test/ai-{offset}", f"AI {offset}")],
                    )
                ]
                if offset in (5, 35, 45)
                else []
            ),
        ),
    ]
    payload = source_history.control_trends_payload(anchor, reports, [])
    by_id = {row["control_id"]: row for row in payload["controls"]}
    assert by_id["ai_and_agentic_governance"] == {
        "control_id": "ai_and_agentic_governance",
        "control_label": "AI and agentic governance",
        "distinct_sources_30d": 2,
        "findings_30d": 2,
        "prior_distinct_sources_30d": 1,
        "distinct_sources_delta": 1,
        "comparison_state": "measured",
        "unmeasured_reason": None,
    }
