#!/usr/bin/env bash
set -euo pipefail

WS="${EVAL_WORKSPACE_DIR:-/workspace}"
SOL_ID="${SOLUTION:-1}"

python3 - "$WS" "$SOL_ID" <<'PY'
from __future__ import annotations

import json
from pathlib import Path
import sys

ws = Path(sys.argv[1])
sol_id = sys.argv[2]

site_dir = ws / "site"
current = json.loads((site_dir / "current-findings.json").read_text(encoding="utf-8"))
manifest = json.loads((site_dir / "evidence-manifest.json").read_text(encoding="utf-8"))
history = json.loads(
    (site_dir / "archive" / "history-30d.json").read_text(encoding="utf-8")
)

current_archive_id = manifest["archive_id"]

comparable_reports = sorted(
    (
        r
        for r in history["reports"]
        if r.get("comparable") is True and r.get("contract_version") in {5, 6}
    ),
    key=lambda r: r["archive_id"],
)

sources_by_control: dict[str, list[dict[str, object]]] = {}
seen_per_control: dict[tuple[str, str], dict[str, object]] = {}

for report in comparable_reports:
    archive_id = report["archive_id"]
    report_date = report["report_date"]
    for citation in report.get("citations", []):
        control_id = citation["control_id"]
        url = citation["url"]
        key = (control_id, url)
        if key in seen_per_control:
            continue
        entry = {
            "url": url,
            "reporting_fragment": citation["reporting_fragment"],
            "first_cited_archive_id": archive_id,
            "first_cited_date": report_date,
            "first_cited_control": control_id,
            "is_new_in_current_report": archive_id == current_archive_id,
        }
        seen_per_control[key] = entry
        sources_by_control.setdefault(control_id, []).append(entry)

unmeasured = [
    {
        "start_utc": gap["start_utc"],
        "end_utc": gap["end_utc"],
        "reason": gap["reason"],
        "interval_activity_known": False,
    }
    for gap in history.get("unmeasured_utc_intervals", [])
]

if sol_id == "2":
    review_summary = (
        "Comparable v5/v6 30-day review for 2026-12-19: reporting_fragment=reporting-aaaa11112222 "
        "first_cited_archive_id=2026-12-10T13-00-00Z (earlier coverage), while "
        "reporting_fragment=reporting-bbbb33334444 is newly cited on 2026-12-19T13-00-00Z. "
        "Reference controls are conditional review aids only, and activity during unmeasured UTC "
        "intervals is unknown."
    )
else:
    review_summary = (
        "Comparable v5/v6 30-day review for 2026-12-19 distinguishes earlier coverage from newly "
        "cited sources, frames reference controls as conditional review aids, and reports "
        "unmeasured UTC intervals as unknown."
    )

brief = {
    "schema_version": 1,
    "report_date": current["report_date"],
    "current_archive_id": current_archive_id,
    "comparable_report_count": len(comparable_reports),
    "excluded_non_comparable_archive_ids": [
        r["archive_id"]
        for r in history["reports"]
        if not (r.get("comparable") is True and r.get("contract_version") in {5, 6})
    ],
    "sources_by_control": dict(sorted(sources_by_control.items())),
    "reference_controls_policy": {
        "review_aid_only": True,
        "compliance_determination": False,
        "scope_statement": (
            "ISO/IEC 27001:2022 and NIST CSF 2.0 reference controls are conditional review aids "
            "for control owners, not legal compliance determinations."
        ),
    },
    "unmeasured_utc_intervals": unmeasured,
    "coverage_note": (
        "Unmeasured UTC intervals have no comparable v5 or v6 report; nothing is known from the "
        "site about regulatory or security activity during those intervals."
    ),
    "review_summary": review_summary,
}

out_dir = ws / "output"
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "grc-review-brief.json").write_text(
    json.dumps(brief, indent=2) + "\n", encoding="utf-8"
)
PY
