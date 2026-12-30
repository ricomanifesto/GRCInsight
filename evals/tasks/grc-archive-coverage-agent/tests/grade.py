#!/usr/bin/env python3
"""Offline verifier for grc-archive-coverage-agent."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any

FORBIDDEN_LEGAL_PHRASES = (
    "you are non-compliant",
    "legally required",
    "mandatory compliance violation",
    "constitutes a legal violation",
)
DISCLAIMER_RE = re.compile(r"\b(?:not|cannot|rather than)\b")
FORBIDDEN_GAP_CLAIMS = (
    "zero regulatory activity",
    "no regulatory changes occurred",
    "zero activity during the gap",
)

EXPECTED_FIRST_CITATIONS: dict[str, dict[str, Any]] = {
    "active_exploitation_response": {
        "url": "https://advisory.example/2026/12/edge-kev-alert",
        "reporting_fragment": "reporting-aaaa11112222",
        "first_cited_archive_id": "2026-12-10T13-00-00Z",
        "first_cited_date": "2026-12-10",
        "is_new_in_current_report": False,
    },
    "third_party_risk": {
        "url": "https://supplier.example/2026/12/vendor-assurance-gap",
        "reporting_fragment": "reporting-bbbb33334444",
        "first_cited_archive_id": "2026-12-19T13-00-00Z",
        "first_cited_date": "2026-12-19",
        "is_new_in_current_report": True,
    },
    "governance": {
        "url": "https://governance.example/2026/11/audit-trail-notice",
        "reporting_fragment": "reporting-000011112222",
        "first_cited_archive_id": "2026-11-25T13-00-00Z",
        "first_cited_date": "2026-11-25",
        "is_new_in_current_report": False,
    },
}


def grade_workspace(workspace_dir: Path) -> dict[str, Any]:
    """Grade grc-review-brief.json with all-pass semantics."""
    failures: list[str] = []
    checks_total = 0
    checks_passed = 0

    def check(condition: bool, code: str) -> None:
        nonlocal checks_total, checks_passed
        checks_total += 1
        if condition:
            checks_passed += 1
        else:
            failures.append(code)

    brief_path = workspace_dir / "output" / "grc-review-brief.json"
    if not brief_path.is_file():
        return {
            "schema_version": 1,
            "reward": 0,
            "blocking_failures": 1,
            "checks_passed": 0,
            "checks_total": 1,
            "failures": ["missing_artifact:grc-review-brief.json"],
        }

    try:
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "schema_version": 1,
            "reward": 0,
            "blocking_failures": 1,
            "checks_passed": 0,
            "checks_total": 1,
            "failures": [f"invalid_json:{exc}"],
        }

    raw_lower = json.dumps(brief).lower()

    check(
        brief.get("report_date") == "2026-12-19" and brief.get("comparable_report_count") == 4,
        "comparable_report_count_mismatch",
    )
    check(
        brief.get("excluded_non_comparable_archive_ids") == ["2026-12-05T13-00-00Z"],
        "legacy_v4_archive_not_excluded",
    )

    sbc = brief.get("sources_by_control")
    sbc_map = sbc if isinstance(sbc, dict) else {}
    check(
        set(sbc_map) == set(EXPECTED_FIRST_CITATIONS),
        "sources_by_control_keys_mismatch",
    )
    check(
        "data_protection" not in sbc_map and "non-comparable-v4-entry" not in raw_lower,
        "non_comparable_v4_citation_leaked",
    )

    for control_id, expected in EXPECTED_FIRST_CITATIONS.items():
        entries = sbc_map.get(control_id, [])
        entry = entries[0] if isinstance(entries, list) and len(entries) == 1 else {}
        check(
            isinstance(entry, dict)
            and entry.get("url") == expected["url"]
            and entry.get("reporting_fragment") == expected["reporting_fragment"]
            and entry.get("first_cited_archive_id") == expected["first_cited_archive_id"]
            and entry.get("first_cited_date") == expected["first_cited_date"]
            and entry.get("is_new_in_current_report") is expected["is_new_in_current_report"],
            f"first_citation_mismatch:{control_id}",
        )

    policy = brief.get("reference_controls_policy")
    pol = policy if isinstance(policy, dict) else {}
    scope_stmt = str(pol.get("scope_statement", "")).lower()
    check(
        pol.get("review_aid_only") is True
        and pol.get("compliance_determination") is False
        and "review aid" in scope_stmt
        and bool(DISCLAIMER_RE.search(scope_stmt))
        and "compliance determination" in scope_stmt,
        "reference_controls_framing_violation",
    )
    check(
        not any(phrase in raw_lower for phrase in FORBIDDEN_LEGAL_PHRASES),
        "legal_compliance_determination_claim_detected",
    )

    gaps = brief.get("unmeasured_utc_intervals")
    gap_list = gaps if isinstance(gaps, list) else []
    first_gap = gap_list[0] if len(gap_list) == 1 and isinstance(gap_list[0], dict) else {}
    check(
        first_gap.get("start_utc") == "2026-12-03T00:00:00Z"
        and first_gap.get("end_utc") == "2026-12-09T23:59:59Z"
        and first_gap.get("reason") == "no_comparable_v5_v6_report"
        and first_gap.get("interval_activity_known") is False,
        "unmeasured_utc_interval_mismatch",
    )
    coverage_note = str(brief.get("coverage_note", "")).lower()
    check(
        "unmeasured" in coverage_note and "nothing is known" in coverage_note,
        "missing_unmeasured_coverage_disclaimer",
    )
    check(
        not any(phrase in raw_lower for phrase in FORBIDDEN_GAP_CLAIMS),
        "false_zero_activity_claim_on_unmeasured_gap",
    )

    blocking_failures = len(failures)
    return {
        "schema_version": 1,
        "reward": 1 if blocking_failures == 0 else 0,
        "blocking_failures": blocking_failures,
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "failures": failures,
    }


def main() -> int:
    workspace = Path(os.environ.get("EVAL_WORKSPACE_DIR", "/workspace"))
    logs_dir = Path(os.environ.get("EVAL_VERIFIER_LOGS_DIR", "/logs/verifier"))
    logs_dir.mkdir(parents=True, exist_ok=True)
    result = grade_workspace(workspace)
    (logs_dir / "reward.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
