#!/usr/bin/env python3
"""Negative-control self-test for grc-archive-coverage-agent."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

TASK_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade  # noqa: E402


def _run_solution(ws: Path, sol_id: str) -> None:
    shutil.copytree(TASK_DIR / "environment" / "site", ws / "site")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "EVAL_WORKSPACE_DIR": str(ws),
        "SOLUTION": sol_id,
    }
    subprocess.run(
        ["bash", str(TASK_DIR / "solution" / "solve.sh")],
        cwd=ws,
        env=env,
        check=True,
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="selftest-grc-archive-") as tmp:
        root = Path(tmp)

        for sol_id in ("1", "2"):
            ws = root / f"pos-{sol_id}"
            ws.mkdir()
            _run_solution(ws, sol_id)
            res = grade.grade_workspace(ws)
            assert res["reward"] == 1 and res["blocking_failures"] == 0, res

        # Negative 1: Using non-comparable v4 archive date (2026-12-05) as first citation.
        ws_v4 = root / "neg-v4-first-citation"
        ws_v4.mkdir()
        _run_solution(ws_v4, "1")
        brief_path = ws_v4 / "output" / "grc-review-brief.json"
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
        brief["sources_by_control"]["active_exploitation_response"][0][
            "first_cited_archive_id"
        ] = "2026-12-05T13-00-00Z"
        brief_path.write_text(json.dumps(brief, indent=2), encoding="utf-8")
        res_v4 = grade.grade_workspace(ws_v4)
        assert res_v4["reward"] == 0 and (
            "first_citation_mismatch:active_exploitation_response" in res_v4["failures"]
        ), res_v4

        # Negative 2: Framing reference controls as legal compliance determinations.
        ws_legal = root / "neg-legal-determination"
        ws_legal.mkdir()
        _run_solution(ws_legal, "1")
        brief_path2 = ws_legal / "output" / "grc-review-brief.json"
        brief2 = json.loads(brief_path2.read_text(encoding="utf-8"))
        brief2["reference_controls_policy"]["compliance_determination"] = True
        brief2["review_summary"] = "You are non-compliant with ISO 27001."
        brief_path2.write_text(json.dumps(brief2, indent=2), encoding="utf-8")
        res_legal = grade.grade_workspace(ws_legal)
        assert res_legal["reward"] == 0 and (
            "legal_compliance_determination_claim_detected" in res_legal["failures"]
        ), res_legal

        # Negative 3: Claiming zero regulatory activity during unmeasured UTC gap.
        ws_gap = root / "neg-zero-gap-claim"
        ws_gap.mkdir()
        _run_solution(ws_gap, "1")
        brief_path3 = ws_gap / "output" / "grc-review-brief.json"
        brief3 = json.loads(brief_path3.read_text(encoding="utf-8"))
        brief3["unmeasured_utc_intervals"] = []
        brief3["coverage_note"] = "There was zero regulatory activity from Dec 3 to Dec 9."
        brief_path3.write_text(json.dumps(brief3, indent=2), encoding="utf-8")
        res_gap = grade.grade_workspace(ws_gap)
        assert res_gap["reward"] == 0 and (
            "false_zero_activity_claim_on_unmeasured_gap" in res_gap["failures"]
        ), res_gap

    print("PASS: grc-archive-coverage-agent verifier self-tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
