"""New reports pass the full site check, with the archive read once per check."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


PLAIN = "python3 scripts/check_site_report.py"
STRICT = f"{PLAIN} --require-current-contract"
CHECK = f'make check-site SITE_REPORT_CHECK="{STRICT}"'


def planned_commands(line: str) -> list[str]:
    """The commands make would run for this line, without running them."""
    env = {k: v for k, v in os.environ.items() if k not in {"MAKEFLAGS", "MFLAGS", "PYTHON"}}
    result = subprocess.run(
        ["bash", "-c", line.replace("make ", "make --no-print-directory -n ", 1)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=True, timeout=30,
    )
    return result.stdout.splitlines()


def test_new_reports_are_checked_once_against_the_current_contract():
    workflow = (ROOT / ".github/workflows/generate-report.yml").read_text(encoding="utf-8")
    # The exact line also rules out anything that would let a failed check pass.
    for start, end in (
        ("- name: Validate generated site report", "- name: Commit and push report"),
        ("build_site.py --archive-current", "git add "),
    ):
        step = workflow[workflow.rindex(start) :]
        step = step[: step.index(end)]
        assert re.findall(r"^ +(.*check.site.*)$", step, re.MULTILINE) == [CHECK]
    assert "MAKEFLAGS" not in workflow

    # Same checks in the same order; only the report check is the strict one.
    default = planned_commands("make check-site")
    assert default.count(PLAIN) == 1
    assert planned_commands(CHECK) == [STRICT if c == PLAIN else c for c in default]
