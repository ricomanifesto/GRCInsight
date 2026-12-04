"""Execute the real workflow evaluation shell against offline boundary fakes."""

import json
import os
from pathlib import Path
import subprocess
import textwrap

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/generate-report.yml"


def step(name):
    block = (
        WORKFLOW.read_text()
        .split(f"    - name: {name}\n", 1)[1]
        .split("\n    - name:", 1)[0]
    )
    return block, textwrap.dedent(block.split("      run: |\n", 1)[1])


@pytest.mark.parametrize(
    "status,mode,identity,present,terminal",
    [
        ("completed", "model", "report-100-1", True, True),
        ("failed", "model", "report-100-1", True, True),
        ("completed", "unknown", "report-100-1", True, True),
        ("processing", "model", "report-100-1", True, False),
        ("completed", "model", "other-report", True, False),
        ("completed", "model", None, True, False),
        ("malformed", "model", "report-100-1", True, False),
        ("completed", "model", "report-100-1", False, False),
    ],
)
def test_terminal_observation_survives_composition_failure(
    tmp_path, status, mode, identity, present, terminal
):
    _, shell = step("Evaluate generated report")
    if present:
        if status == "malformed":
            (tmp_path / "report-data.json").write_text("{invalid")
        else:
            data = {
                "id": identity,
                "status": status,
                "content": "unsupported report",
                "metadata": {
                    "analysis_mode": mode,
                    "requested_model": "openrouter/test/model",
                    "resolved_model": "test/model",
                    "source_home_url": "https://digest.example/",
                    "source_issue_date": "2026-11-06",
                    "source_issue_url": "https://digest.example/archive/2026-11-06/",
                },
            }
            (tmp_path / "report-data.json").write_text(json.dumps(data))

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    executable = fake_bin / "python3"
    executable.write_text('#!/bin/sh\necho "composition refused" >&2\nexit 1\n')
    executable.chmod(0o755)
    output = tmp_path / "output"
    output.touch()
    result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", shell],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        env={
            **os.environ,
            "PATH": f"{fake_bin}:{os.environ['PATH']}",
            "GITHUB_OUTPUT": str(output),
            "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
            "LLM_MODEL": "openrouter/test/model",
            "FEED_URL": "https://digest.example/feed.xml",
            "REPORT_ID": "report-100-1",
        },
    )
    assert result.returncode != 0
    assert ("terminal=true" in output.read_text()) is terminal
    assert "publishable=true" not in output.read_text()


def test_completion_runs_for_terminal_observation_despite_step_failure():
    block, shell = step("Record generation outcome")
    assert "always()" in block
    assert "steps.get-report.outputs.terminal == 'true'" in block
    assert "OUTCOME=not-published" in shell


@pytest.mark.parametrize(
    "published,retained,expected",
    [
        ("", "", "not-published"),
        ("true", "", "published"),
        ("", "true", "retained"),
    ],
)
def test_completion_records_publication_outcome_separately(
    tmp_path, published, retained, expected
):
    _, shell = step("Record generation outcome")
    node = tmp_path / "node"
    node.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > completion-args\n')
    node.chmod(0o755)
    subprocess.run(
        ["bash", "-e", "-c", shell],
        cwd=tmp_path,
        check=True,
        env={
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "PUBLISHED": published,
            "RETAINED": retained,
            "ADMISSION_KEY": "original-key",
            "BINDING": "feed-bytes",
            "GITHUB_RUN_ID": "retry-run",
        },
    )
    args = (tmp_path / "completion-args").read_text().splitlines()
    assert args == [
        "publication/cli.js",
        "complete",
        "--key",
        "original-key",
        "--run-id",
        "retry-run",
        "--outcome",
        expected,
        "--binding",
        "feed-bytes",
    ]
