"""A run held by an unresolved earlier generation fails and says why."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import textwrap

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = (ROOT / ".github/workflows/generate-report.yml").read_text()
MODEL = "openrouter/nvidia/nemotron-3.5-lightning:free"
RELEASE_EVENT = {
    "client_payload": {
        "schema": "sentrydigest-release/v1",
        "site": "SentryDigest",
        "release_key": "a" * 64,
        "release_ref": "b" * 40,
        "source_revision": "c" * 40,
        "payload_digest": "d" * 64,
        "digest_content_digest": "e" * 64,
        "feed_sha256": "f" * 64,
        "news_data_sha256": "0" * 64,
    }
}
GIT_ENV = {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_AUTHOR_NAME": "Fixture",
    "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
    "GIT_COMMITTER_NAME": "Fixture",
    "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
}


def job(name: str) -> str:
    return re.split(r"\n  (?=\S)", WORKFLOW.split(f"\n  {name}:\n", 1)[1], maxsplit=1)[0]


def parse_step(block: str) -> dict:
    """Read the step keys these tests use."""
    parsed: dict = {"name": block.split("\n", 1)[0], "env": {}, "text": block}
    for key in ("id", "if"):
        if match := re.search(rf"^      {key}: (.+)$", block, re.M):
            parsed[key] = match.group(1)
    if match := re.search(r"^      env:\n((?:        .*\n)+)", block, re.M):
        parsed["env"] = dict(re.findall(r"^        (\w+): (.*)$", match.group(1), re.M))
    if match := re.search(r"^      run: \|\n((?:(?:        .*)?(?:\n|\Z))+)", block, re.M):
        parsed["run"] = textwrap.dedent(match.group(1))
    elif match := re.search(r"^      run: (.+)$", block, re.M):
        parsed["run"] = match.group(1)
    return parsed


GENERATE = job("generate-report")
STEPS = [parse_step(block) for block in GENERATE.split("\n    - name: ")[1:]]
ADMIT = next(i for i, step in enumerate(STEPS) if step.get("id") == "admission")


class Site:
    """A checkout with a local remote that runs the job's own admission steps."""

    def __init__(self, root: Path):
        self.root = root
        self.repo = root / "repo"
        self.remote = root / "remote.git"
        self.repo.mkdir()
        self.run("git", "init", "-q", "--bare", str(self.remote))
        self.run("git", "init", "-q", "--initial-branch=main")
        self.run("git", "remote", "add", "origin", str(self.remote))
        for name in ("publication", "scripts"):
            shutil.copytree(
                ROOT / name,
                self.repo / name,
                ignore=shutil.ignore_patterns("test", "tests", "__pycache__"),
            )
        self.run("git", "add", ".")
        self.run("git", "commit", "-q", "-m", "Fixture")
        self.run("git", "push", "-q", "origin", "HEAD:main")

    def run(self, *argv: str, check: bool = True, **env: str):
        return subprocess.run(
            argv,
            cwd=self.repo,
            env={"PATH": os.environ["PATH"], "HOME": str(self.root), **GIT_ENV, **env},
            capture_output=True,
            text=True,
            check=check,
        )

    def cli(self, *argv: str) -> None:
        self.run("node", "publication/cli.js", *argv)

    def complete(self, key: str, run_id: str, outcome: str) -> None:
        self.cli(
            *("complete", "--key", key, "--run-id", run_id),
            *("--outcome", outcome, "--binding", "none"),
        )

    def start_generation(self, run_id: str, outcome: str | None, handle: str | None = None) -> None:
        """Admit and start one generation; no outcome means its runner was lost."""
        event = self.root / "empty-event.json"
        event.write_text("{}")
        key = f"run:{run_id}"
        self.cli(
            *("admit", "--event-name", "schedule", "--event-path", str(event)),
            *("--run-id", run_id, "--run-attempt", "1"),
        )
        self.cli(
            *("invoked", "--key", key, "--run-id", run_id),
            *(("--handle", handle) if handle else ()),
        )
        if outcome:
            self.complete(key, run_id, outcome)

    def run_job(self, run_id: str, event_name: str = "schedule", fallback: str = ""):
        """Run the steps from admission on, up to the first that starts generation."""
        event = self.root / "event.json"
        event.write_text(json.dumps(RELEASE_EVENT if event_name == "repository_dispatch" else {}))
        files = {name: self.root / f"{run_id}-{name}" for name in ("output", "summary")}
        for path in files.values():
            path.write_text("")
        outputs: dict[str, dict[str, str]] = {}
        failed, ran, log = False, [], ""
        for step in STEPS[ADMIT:]:
            if not runs(step, outputs, failed):
                continue
            ran.append(step["name"])
            if step["name"] == "Record generation start":
                break
            env = {
                name: "false" if name == "READMIT" else resolve(value, outputs)
                for name, value in step["env"].items()
            }
            env.update(
                LLM_MODEL=MODEL,
                GRC_ANALYSIS_FALLBACK_MODEL=fallback,
                GRC_REPORT_FALLBACK_MODEL=fallback,
                GITHUB_EVENT_NAME=event_name,
                GITHUB_EVENT_PATH=str(event),
                GITHUB_REPOSITORY="fixture/report",
                GITHUB_REF_NAME="main",
                GITHUB_RUN_ID=run_id,
                GITHUB_RUN_ATTEMPT="1",
                GITHUB_OUTPUT=str(files["output"]),
                GITHUB_STEP_SUMMARY=str(files["summary"]),
            )
            files["output"].write_text("")
            result = self.run(
                *("bash", "--noprofile", "--norc", "-eo", "pipefail"),
                *("-c", step["run"]),
                check=False,
                **env,
            )
            failed = failed or result.returncode != 0
            log += result.stdout + result.stderr
            if "id" in step:
                outputs[step["id"]] = dict(
                    line.split("=", 1) for line in files["output"].read_text().splitlines()
                )
        return failed, ran, outputs, log, files["summary"].read_text()

    def records(self) -> list[dict]:
        shown = self.run(
            *("git", "--git-dir", str(self.remote)),
            *("show", "publication-admission:state.json"),
        )
        return json.loads(shown.stdout)["records"]


def lookup(name: str, outputs: dict) -> str:
    if match := re.fullmatch(r"steps\.([\w-]+)\.outputs\.(\w+)", name):
        return outputs.get(match.group(1), {}).get(match.group(2), "")
    # No step whose outcome is read has run yet.
    return {"github.token": "fixture-token"}.get(
        name, "skipped" if name.endswith(".outcome") else ""
    )


def resolve(value: str, outputs: dict) -> str:
    return re.sub(r"\$\{\{ ([\w.-]+) \}\}", lambda m: lookup(m.group(1), outputs), value)


def runs(step: dict, outputs: dict, failed: bool) -> bool:
    """Evaluate a step's condition as the job would."""
    condition = step.get("if", "success()")
    if not re.search(r"\b(always|success|failure|cancelled)\(\)", condition):
        condition = f"success() && ({condition})"
    expression = re.sub(r"\bsteps\.[\w.-]+", lambda m: repr(lookup(m.group(), outputs)), condition)
    for source, target in (
        ("always()", "True"),
        ("!cancelled()", "True"),
        ("success()", str(not failed)),
        ("&&", " and "),
        ("||", " or "),
    ):
        expression = expression.replace(source, target)
    return bool(eval(expression, {"__builtins__": {}}))


@pytest.fixture
def site(tmp_path):
    return Site(tmp_path)


@pytest.mark.parametrize(
    ("event_name", "outcome"),
    [
        ("schedule", "failed"),
        ("repository_dispatch", "failed"),
        ("workflow_dispatch", "cancelled"),
        ("schedule", None),
    ],
)
def test_held_run_fails_and_names_the_run_that_caused_the_hold(site, event_name, outcome):
    site.start_generation("301", outcome)
    before = site.records()

    failed, ran, outputs, log, summary = site.run_job("302", event_name)

    assert outputs["admission"]["decision"] == "uncertain"
    assert failed, "a held run must not end green"
    # After the failure only the always() step that gives the publisher its
    # commit still runs.
    assert ran == [
        "Admit generation",
        "Verify admission decision",
        "Fail a run held by an unresolved earlier generation",
        "Record published head",
    ]
    head = site.run("git", "--git-dir", str(site.remote), "rev-parse", "main")
    assert outputs["head"]["head_sha"] == head.stdout.strip()
    error = next(line for line in log.splitlines() if line.startswith("::error"))
    for text in (error, summary):
        assert "Run 301" in text
        assert "https://github.com/fixture/report/actions/runs/301" in text
    assert "`readmit` set to `true`" in summary
    assert "fixture-token" not in log + summary

    # Reporting the hold does not release it: the next run is held as well.
    after = site.records()
    assert after[: len(before)] == before
    assert [record["stage"] for record in after[len(before) :]] == ["skipped"]
    assert site.run_job("303")[2]["admission"]["decision"] == "uncertain"


def test_reattach_keeps_its_own_failure_and_does_not_hide_the_original_run(site):
    site.start_generation("301", None, handle="report-301-1")

    failed, ran, outputs, log, summary = site.run_job("302")
    assert outputs["admission"]["decision"] == "reattach"
    assert failed
    assert ran == [
        "Admit generation",
        "Verify admission decision",
        "Record published head",
    ]
    assert "cannot reattach to prior handle" in log
    assert "on hold" not in log + summary

    # The reattaching run now owns the open invocation, but run 301 sent it.
    site.complete("run:301", "302", "failed")
    failed, _, outputs, log, _ = site.run_job("303")
    assert outputs["admission"]["decision"] == "uncertain"
    assert failed
    assert "::error title=Report generation is on hold::Run 301," in log


def test_held_run_fails_when_the_admission_log_cannot_be_read(site):
    site.start_generation("301", "failed")
    shutil.rmtree(site.remote)
    result = site.run(
        *("node", "scripts/report_generation_hold.mjs"),
        check=False,
        UNCERTAIN_KEY="digest:" + "a" * 40,
        GITHUB_REPOSITORY="fixture/report",
    )
    assert result.returncode == 1
    assert "::error title=Report generation is on hold::" in result.stdout
    assert "admission key digest:" + "a" * 40 in result.stdout


def test_run_with_nothing_to_do_stays_green(site):
    site.start_generation("301", "published")
    failed, ran, outputs, log, _ = site.run_job("301")
    assert outputs["admission"]["decision"] == "skipped-duplicate"
    assert not failed
    assert ran == [
        "Admit generation",
        "Verify admission decision",
        "Record published head",
    ]
    assert "::error" not in log


@pytest.mark.parametrize(
    ("earlier_outcome", "fallback"),
    # A plan that cannot send a paid request is never held.
    [("not-published", ""), ("failed", "off")],
)
def test_admitted_run_goes_on_to_generation(site, earlier_outcome, fallback):
    site.start_generation("301", earlier_outcome)
    failed, ran, outputs, log, _ = site.run_job("302", fallback=fallback)
    assert outputs["admission"]["decision"] == "admitted"
    assert not failed
    assert ran == [
        "Admit generation",
        "Verify admission decision",
        "Set feed URL",
        "Record generation start",
    ]
    assert "::error" not in log


def test_publisher_still_runs_after_a_held_run():
    publish = job("publish")
    assert "\n    if: always() && github.ref == 'refs/heads/main'\n" in publish
    assert "head_sha: ${{ steps.head.outputs.head_sha }}" in GENERATE
    # The hold must fail the job, not only its step.
    assert "continue-on-error" not in GENERATE.split("\n    steps:\n", 1)[0]
    held = next(step for step in STEPS if step["name"].startswith("Fail a run held"))
    assert "continue-on-error" not in held["text"]
