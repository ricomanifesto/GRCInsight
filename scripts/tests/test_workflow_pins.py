"""PR tokens are bounded and workflow dependencies are immutable."""

import os
from pathlib import Path
import re
import subprocess
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[2]


def test_all_external_actions_are_pinned_to_immutable_commits():
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        for action in re.findall(r"uses:\s*(\S+)", path.read_text()):
            assert action.startswith("./") or re.fullmatch(r"[^@]+@[a-f0-9]{40}", action), (
                path.name,
                action,
            )


def test_pull_request_ci_token_is_explicitly_read_only():
    source = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "\npermissions:\n  contents: read\n" in source
    assert "\n    permissions:" not in source
    assert "pull_request:" in source


def test_ci_checks_main_after_report_generation_without_consuming_run_data():
    workflows = ROOT / ".github/workflows"
    generator = (workflows / "generate-report.yml").read_text()
    assert generator.startswith("name: Generate GRC Report\n")
    ci = (workflows / "ci.yml").read_text()
    triggers, jobs = ci.split("\njobs:\n")
    assert "  workflow_dispatch:\n" in triggers
    for event in ("push", "pull_request"):
        assert f"  {event}:\n    branches: [ main, master ]" in triggers
    assert "  workflow_run:\n" in triggers
    event = triggers.split("  workflow_run:\n", 1)[1].split("\n\n", 1)[0]
    assert event.splitlines() == [
        '    workflows: ["Generate GRC Report"]',
        "    types: [completed]",
        "    branches: [main]",
    ]

    # A generator can push commits after it starts. Use the event's default
    # checkout and keep the downstream jobs independent of the upstream run.
    assert triggers.split("\npermissions:\n", 1)[1].strip() == "contents: read"
    assert not re.search(r"^\s*(permissions|ref|repository):", jobs, re.M)
    for forbidden in ("secrets.", "github.event.", "github.head_ref", "download-artifact"):
        assert forbidden not in jobs


def test_repository_script_contracts_run_in_ci():
    source = (ROOT / ".github/workflows/ci.yml").read_text()
    makefile = (ROOT / "Makefile").read_text()
    assert "run: make setup" in source
    assert "run: make check\n" in source
    assert "run: make audit" in source
    assert "check: check-agent check-site test-static-artifact check-node" in makefile
    assert "python -m pytest -q scripts/tests -p no:cacheprovider" in makefile
    assert "uv sync --locked" in makefile and "npm ci --ignore-scripts" in makefile


def test_all_jobs_are_bounded_and_checkout_does_not_store_credentials():
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        source = path.read_text()
        assert "\npermissions:\n  contents: read\n" in source, path
        for job in re.split(r"^  [\w-]+:\n", source.split("jobs:\n")[1], flags=re.M):
            if "runs-on:" in job:
                assert re.search(r"^    timeout-minutes: [1-9]\d*$", job, re.M), path
        for checkout in source.split("uses: actions/checkout@")[1:]:
            assert (
                "persist-credentials: false" in checkout.split("\n      - ")[0].split("\n    - ")[0]
            ), path


def test_git_credentials_are_limited_to_publication_writes():
    expected = {
        "generate-report.yml": {
            "Admit generation",
            "Record generation start",
            "Record generation outcome",
            "Persist retained publication state",
            "Commit and push report",
        },
        "publish-production.yml": {"Run publisher"},
    }
    for filename, writers in expected.items():
        source = (ROOT / ".github/workflows" / filename).read_text()
        assert "credential.https://github.com.helper" in source
        steps = source.split("- name: ")[1:]
        authenticated = {
            step.splitlines()[0] for step in steps if "GH_TOKEN: ${{ github.token }}" in step
        }
        assert authenticated == writers
        assert source.count("github.token") == len(writers)


def test_git_helper_only_answers_for_this_repository(tmp_path):
    for filename in ("generate-report.yml", "publish-production.yml"):
        source = (ROOT / ".github/workflows" / filename).read_text()
        config = dict(re.findall(r"^      (GIT_CONFIG_\w+): (.*)$", source, re.M))
        helper = source.split("GIT_CONFIG_VALUE_1: >-\n", 1)[1]
        config["GIT_CONFIG_VALUE_1"] = " ".join(
            line.strip() for line in re.match(r"(?:        .*\n)+", helper)[0].splitlines()
        )
        env = {
            "PATH": os.environ["PATH"],
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GH_TOKEN": "synthetic",
            "GITHUB_REPOSITORY": "owner/repo",
            **{key: value.strip("'") for key, value in config.items()},
        }
        for target, allowed in (
            ("github.com/owner/repo", True),
            ("github.com/owner/repo.git", True),
            ("github.com/owner/repo/subpath", False),
            ("github.com/owner/other", False),
            ("example.invalid/owner/repo", False),
        ):
            result = subprocess.run(
                ["git", "credential", "fill"],
                cwd=tmp_path,
                env=env,
                input=f"url=https://{target}\n\n",
                capture_output=True,
                text=True,
            )
            assert (result.returncode == 0) == allowed, target
            assert ("password=synthetic" in result.stdout) == allowed, target


def test_publisher_checks_main_history_before_selecting_source(tmp_path):
    source = (ROOT / ".github/workflows/publish-production.yml").read_text()
    assert "ref: ${{ github.sha }}" in source
    assert source.index("Select trusted source") < source.index("Run repository gate")
    step = source.split("- name: Select trusted source\n")[1].split("- name:", 1)[0]
    shell = dedent(step.split("run: |\n", 1)[1])
    env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "Fixture",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, env=env, text=True).strip()

    git("init", "-b", "main")
    git("remote", "add", "origin", str(tmp_path))
    git("commit", "--allow-empty", "-m", "first")
    first = git("rev-parse", "HEAD")
    git("commit", "--allow-empty", "-m", "second")
    trusted = git("rev-parse", "HEAD")
    git("checkout", "-b", "other")
    git("commit", "--allow-empty", "-m", "unmerged")
    other = git("rev-parse", "HEAD")
    git("checkout", "main")
    for revision in (other, "other", "main", "0" * 40, first):
        result = subprocess.run(
            ["bash", "-e", "-c", shell],
            cwd=tmp_path,
            env={**env, "SOURCE_SHA": revision},
        )
        assert (result.returncode == 0) == (revision == first)
        assert git("rev-parse", "HEAD") == (first if revision == first else trusted)
