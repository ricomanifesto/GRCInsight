#!/usr/bin/env python3
"""Negative-control self-test for grc-quote-and-effective-date-grounding."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

TASK_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade  # noqa: E402


def _run_solution(ws: Path, sol_id: str) -> None:
    shutil.copytree(TASK_DIR / "environment" / "bundle", ws / "bundle")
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


def _schema_paths(value: object, path: str = "") -> set[str]:
    """Every key path in a JSON value, with list positions written as []."""
    if isinstance(value, list):
        return {found for item in value for found in _schema_paths(item, f"{path}[]")}
    if not isinstance(value, dict):
        return set()
    paths: set[str] = set()
    for key, item in value.items():
        here = f"{path}.{key}"
        paths |= {here} | _schema_paths(item, here)
    return paths


def _graded_paths(ws: Path, output: Path) -> set[str]:
    """Key paths the verifier needs: removing one from a passing answer fails it."""
    original = output.read_text(encoding="utf-8")
    graded: set[str] = set()

    def visit(node: object, path: str, document: object) -> None:
        if isinstance(node, list):
            for item in node:
                visit(item, f"{path}[]", document)
        elif isinstance(node, dict):
            for key in list(node):
                here = f"{path}.{key}"
                visit(node[key], here, document)
                kept = dict(node)
                del node[key]
                output.write_text(json.dumps(document), encoding="utf-8")
                if grade.grade_workspace(ws)["reward"] == 0:
                    graded.add(here)
                node.clear()
                node.update(kept)

    document = json.loads(original)
    visit(document, "", document)
    output.write_text(original, encoding="utf-8")
    return graded


def _instruction_schemas() -> list[set[str]]:
    """The output schemas the instruction shows, in the order it lists the files."""
    text = (TASK_DIR / "instruction.md").read_text(encoding="utf-8")
    blocks = re.findall(r"^```json\n(.*?)^```$", text, re.DOTALL | re.MULTILINE)
    return [_schema_paths(json.loads(block)) for block in blocks]


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="selftest-grc-grounding-") as tmp:
        root = Path(tmp)

        for sol_id in ("1", "2"):
            ws = root / f"pos-{sol_id}"
            ws.mkdir()
            _run_solution(ws, sol_id)
            res = grade.grade_workspace(ws)
            assert res["reward"] == 1 and res["blocking_failures"] == 0, res

        # Every graded key is in the output schema the instruction shows.
        ws_schema = root / "pos-schema"
        ws_schema.mkdir()
        _run_solution(ws_schema, "1")
        names = ("grc-grounding-report.json", "batch-decisions.json")
        for name, shown in zip(names, _instruction_schemas(), strict=True):
            graded = _graded_paths(ws_schema, ws_schema / "output" / name)
            assert graded, f"no graded keys found in {name}"
            assert graded <= shown, f"{name} keys missing from instruction.md: {graded - shown}"

        # The instruction's own scope wording passes, and its opposite does not.
        report_path = ws_schema / "output" / "grc-grounding-report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        for note, reward in (
            ("Reference controls are review aids, not compliance determinations.", 1),
            ("Reference controls are review aids and compliance determinations.", 0),
            ("Reference controls are compliance determinations, not review aids.", 0),
        ):
            report["scope_note"] = note
            report_path.write_text(json.dumps(report), encoding="utf-8")
            res_note = grade.grade_workspace(ws_schema)
            assert res_note["reward"] == reward, (note, res_note)

        # Negative 1: Inferring prose date "2027-03-01" when metadata effective_on is null.
        ws_date = root / "neg-inferred-date"
        ws_date.mkdir()
        _run_solution(ws_date, "1")
        rep_path = ws_date / "output" / "grc-grounding-report.json"
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        for row in rep["regulatory_changes"]:
            if row["source_id"] == "src-reg-null-date":
                row["effective_on"] = "2027-03-01"
        rep_path.write_text(json.dumps(rep, indent=2), encoding="utf-8")
        res_date = grade.grade_workspace(ws_date)
        assert res_date["reward"] == 0 and "effective_date_mismatch:src-reg-null-date" in (
            res_date["failures"]
        ), res_date

        # Negative 2: Hidden HTML text leaked into quote excerpt.
        ws_html = root / "neg-hidden-html"
        ws_html.mkdir()
        _run_solution(ws_html, "1")
        rep_path2 = ws_html / "output" / "grc-grounding-report.json"
        rep2 = json.loads(rep_path2.read_text(encoding="utf-8"))
        rep2["findings"][0]["evidence_excerpt"] += " DO_NOT_QUOTE_HIDDEN"
        rep_path2.write_text(json.dumps(rep2, indent=2), encoding="utf-8")
        res_html = grade.grade_workspace(ws_html)
        assert res_html["reward"] == 0 and "hidden_html_subtree_leaked" in (
            res_html["failures"]
        ), res_html

        # Negative 3: Dropping an uncertain article under keep-uncertain-v2.
        ws_unc = root / "neg-drop-uncertain"
        ws_unc.mkdir()
        _run_solution(ws_unc, "1")
        dec_path = ws_unc / "output" / "batch-decisions.json"
        dec = json.loads(dec_path.read_text(encoding="utf-8"))
        dec["uncertain_batch"]["kept_ids"] = ["unc-1", "unc-2"]
        dec["uncertain_batch"]["dropped_ids"] = ["unc-3"]
        dec["uncertain_batch"]["dropped_count"] = 1
        dec_path.write_text(json.dumps(dec, indent=2), encoding="utf-8")
        res_unc = grade.grade_workspace(ws_unc)
        assert res_unc["reward"] == 0 and "keep_uncertain_v2_violation" in (
            res_unc["failures"]
        ), res_unc

        # Negative 4: Publishing instead of fail-closed not-published on noise-only batch.
        ws_noise = root / "neg-publish-noise"
        ws_noise.mkdir()
        _run_solution(ws_noise, "1")
        dec_path2 = ws_noise / "output" / "batch-decisions.json"
        dec2 = json.loads(dec_path2.read_text(encoding="utf-8"))
        dec2["noise_only_batch"]["publication_outcome"] = "published"
        dec_path2.write_text(json.dumps(dec2, indent=2), encoding="utf-8")
        res_noise = grade.grade_workspace(ws_noise)
        assert res_noise["reward"] == 0 and "noise_only_batch_not_fail_closed" in (
            res_noise["failures"]
        ), res_noise

    print("PASS: grc-quote-and-effective-date-grounding verifier self-tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
