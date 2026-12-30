"""A publishing job ends red unless the release was proved live."""

import os
from pathlib import Path
import re
import shutil
import subprocess
from textwrap import dedent

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _steps() -> list[str]:
    source = (ROOT / ".github/workflows/publish-production.yml").read_text()
    return source.split("      - name: ")[1:]


def _run_check(outcome: str, tip_outcome: str) -> subprocess.CompletedProcess[str]:
    bash = shutil.which("bash")
    assert bash
    return subprocess.run(
        [bash, "-e", "-c", dedent(_steps()[-1].split("run: |\n", 1)[1])],
        env={"OUTCOME": outcome, "TIP_OUTCOME": tip_outcome},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("outcome", "tip_outcome", "live"),
    [
        # A publish reports its own outcome and the state it resumed first.
        ("serving", "serving", True),
        ("serving", "alias-regressed", True),
        ("released", "none", True),
        ("disabled", "not-resumed", True),
        ("no-op", "serving", True),
        ("no-op", "pre-boundary", True),
        ("superseded", "serving", True),
        ("verification-failed", "serving", False),
        ("held", "verification-failed", False),
        ("no-op", "verification-failed", False),
        ("no-op", "failed-attested", False),
        ("no-op", "alias-regressed", False),
        ("superseded", "verification-failed", False),
        ("rejected", "serving", False),
        # A resume reports the current release under both names.
        ("serving", "serving", True),
        ("none", "none", True),
        ("pre-boundary", "pre-boundary", True),
        ("failed-attested", "failed-attested", True),
        ("verification-failed", "verification-failed", False),
        ("alias-regressed", "alias-regressed", False),
        # Rollback and resolve report no current release.
        ("serving", "", True),
        ("failed-attested", "", True),
        ("verification-failed", "", False),
        ("held", "", False),
        ("no-op", "", False),
        # A result this job does not know is never taken as success.
        ("", "", False),
        ("some-new-outcome", "serving", False),
    ],
)
def test_the_job_passes_only_when_the_release_is_proved_live(
    outcome: str, tip_outcome: str, live: bool
):
    result = _run_check(outcome, tip_outcome)
    assert result.returncode == (0 if live else 1), result.stdout + result.stderr
    assert ("::error::" in result.stdout) is not live


def test_the_check_always_follows_the_publisher_and_reads_its_result():
    publisher, check = _steps()[-2:]
    assert publisher.startswith("Run publisher\n        id: publisher\n")
    assert check.startswith("Require a release proved live\n")
    for step in (publisher, check):
        assert not re.search(r"^        (if|continue-on-error):", step, re.M)
    assert "OUTCOME: ${{ steps.publisher.outputs.outcome }}\n" in check
    assert "TIP_OUTCOME: ${{ steps.publisher.outputs.tip_outcome }}\n" in check


def test_the_publisher_writes_the_outputs_the_check_reads(tmp_path):
    """A real resume in a repository with no release yet, without a network."""
    site, remote, output = (tmp_path / name for name in ("site", "remote.git", "output"))
    shutil.copytree(ROOT / "publication", site / "publication")
    env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GITHUB_OUTPUT": str(output),
    }
    for command in (
        ["git", "init", "-q", "--bare", str(remote)],
        ["git", "init", "-q", str(site)],
        ["git", "-C", str(site), "remote", "add", "origin", str(remote)],
        ["node", str(site / "publication/cli.js"), "resume"],
    ):
        subprocess.run(command, env=env, check=True, capture_output=True)
    written = dict(line.split("=", 1) for line in output.read_text().splitlines())
    assert written == {"outcome": "none", "tip_outcome": "none"}
