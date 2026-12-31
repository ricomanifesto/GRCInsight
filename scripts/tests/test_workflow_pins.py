"""PR tokens are bounded and workflow dependencies are immutable."""

import ast
import fnmatch
from importlib.metadata import packages_distributions
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from textwrap import dedent
import tomllib

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_all_external_actions_are_pinned_to_immutable_commits():
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        for action in re.findall(r"uses:\s*(\S+)", path.read_text()):
            assert action.startswith("./") or re.fullmatch(r"[^@]+@[a-f0-9]{40}", action), (
                path.name,
                action,
            )


def test_ci_checks_main_after_report_generation_without_consuming_run_data():
    workflows = ROOT / ".github/workflows"
    generator = (workflows / "generate-report.yml").read_text()
    assert generator.startswith("name: Generate GRC Report\n")
    ci = (workflows / "ci.yml").read_text()
    triggers, jobs = ci.split("\njobs:\n")
    # Compare the whole block: a path filter would let some changes start no checks.
    assert _triggers("ci.yml") == [
        "  workflow_dispatch:",
        "  push:",
        "    branches: [ main, master ]",
        "  pull_request:",
        "    branches: [ main, master ]",
        "  workflow_run:",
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


def test_every_change_starts_the_workflow_lint():
    assert _triggers("workflow-lint.yml") == [
        "  pull_request:",
        "  push:",
        "    branches: [main]",
        "  merge_group:",
    ]


def test_only_the_final_ci_job_has_a_setting_that_can_skip_or_hide_a_result():
    # A skipped step or job counts as passing, so a new condition needs a decision here.
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert _overrides(ci) == ["needs: parts", "if: always()"]
    assert _overrides(_ci_jobs()["checks"]) == ["needs: parts", "if: always()"]
    assert _overrides((ROOT / ".github/workflows/workflow-lint.yml").read_text()) == []


@pytest.mark.parametrize(
    "setting",
    ["if: false", '"if": false', "if : false", "if:", "continue-on-error: true", "shell: bash {0}"],
)
def test_a_setting_on_the_check_step_is_found_however_it_is_written(setting):
    step = "      - name: Run checks\n"
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert ci.count(step) == 1
    changed = ci.replace(step, f"{step}        {setting}\n")
    assert [entry for entry in _overrides(changed) if entry not in _overrides(ci)] == [setting]


def test_a_condition_is_read_to_its_last_line():
    job = _ci_jobs()["checks"]
    condition = "    if: always()\n"
    changed = job.replace(condition, f"{condition}      && github.event_name == 'push'\n")
    assert _overrides(changed) == ["needs: parts", "if: always() && github.event_name == 'push'"]


def _overrides(workflow: str) -> list[str]:
    """Each setting that can skip work or hide a failure.

    A setting is an ``if``, ``needs``, ``continue-on-error``, ``shell``, ``defaults`` or
    ``|| true``, joined with the lines that continue it.
    """
    pattern = r"""\b(?:if|needs|continue-on-error|shell|defaults)["']?\s*:|\|\|\s*(?:true|:)"""
    found: list[str] = []
    column = None
    for line in workflow.splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        if column is not None and len(line) - len(line.lstrip()) > column:
            found[-1] += f" {text}"
            continue
        column = None
        if re.search(pattern, line):
            found.append(text)
            column = len(line) - len(line.lstrip(" -"))
    return found


def _triggers(name: str) -> list[str]:
    """The lines of a workflow's ``on`` block, without comments."""
    source = (ROOT / ".github/workflows" / name).read_text()
    block = source.split("\non:\n", 1)[1].split("\npermissions:\n", 1)[0]
    return [line for line in block.splitlines() if line.strip() and line.lstrip()[0] != "#"]


def _ci_jobs() -> dict[str, str]:
    source = (ROOT / ".github/workflows/ci.yml").read_text()
    blocks = re.split(r"^  ([\w-]+):\n", source.split("\njobs:\n")[1], flags=re.M)
    return dict(zip(blocks[1::2], blocks[2::2]))


def _ci_part_targets() -> list[list[str]]:
    matrix = _ci_jobs()["parts"].split("        targets:\n", 1)[1].split("    steps:\n", 1)[0]
    lines = matrix.splitlines()
    assert lines and all(line.startswith("          - ") for line in lines), matrix
    return [line.removeprefix("          - ").split() for line in lines]


def _make_commands(*targets: str) -> list[str]:
    env = {k: v for k, v in os.environ.items() if k not in ("MAKEFLAGS", "MAKELEVEL", "MFLAGS")}
    return subprocess.check_output(
        ["make", "--no-print-directory", "-n", *targets], cwd=ROOT, env=env, text=True
    ).splitlines()


def test_ci_parts_run_every_repository_check_exactly_once():
    makefile = (ROOT / "Makefile").read_text()
    assert "\ncheck: check-agent check-site test-static-artifact check-node\n" in makefile
    assert "uv sync --locked" in makefile and "npm ci --ignore-scripts" in makefile
    parts = [command for part in _ci_part_targets() for command in _make_commands(*part)]
    assert sorted(parts) == sorted(_make_commands("check", "audit"))
    coverage = _make_commands("test-agent-coverage")
    assert coverage[-1] == "cd agent && uv run --locked coverage report"

    # Make must not ignore a failing command.
    assert not re.search(r"^\t[@+]*-|^\.IGNORE|MAKEFLAGS", makefile, re.M)

    job = _ci_jobs()["parts"]
    assert re.findall(r"^\s+(?:- )?run: (.*)$", job, re.M) == [
        "make setup",
        "make ${{ matrix.targets }}",
    ]
    source = (ROOT / ".github/workflows/ci.yml").read_text()
    assert re.findall(r"\S*MAKEFLAGS.*", source) == [
        "MAKEFLAGS: -j4 --keep-going --output-sync=target"
    ]
    assert "fail-fast: false" in job
    for escape in ("if:", "continue-on-error", "include:", "exclude:"):
        assert escape not in job


def test_repository_checks_job_fails_unless_every_part_succeeded():
    job = _ci_jobs()["checks"]
    assert job.startswith("    name: Repository Checks\n    needs: parts\n    if: always()\n")
    assert len(re.findall(r"\bif:", job)) == 1
    assert "RESULT: ${{ needs.parts.result }}" in job
    assert "continue-on-error" not in job
    shell = dedent(job.split("run: |\n", 1)[1])
    for result in ("success", "failure", "cancelled", "skipped", ""):
        gate = subprocess.run(
            ["bash", "-e", "-c", shell], env={"PATH": os.environ["PATH"], "RESULT": result}
        )
        assert (gate.returncode == 0) == (result == "success"), result


@pytest.mark.parametrize(
    ("target", "directory", "suite"),
    [("test-agent", "agent", "tests"), ("test-static-artifact", ".", "scripts/tests")],
)
def test_divided_suites_collect_every_test_exactly_once(tmp_path, target, directory, suite):
    parts = [command for command in _make_commands(target) if " pytest " in command]
    assert len(parts) > 1
    whole = f"cd {directory} && {sys.executable} -m pytest -q -p no:cacheprovider {suite}"
    runs = [
        subprocess.Popen(
            ["bash", "-c", f"{command} --collect-only"],
            cwd=ROOT,
            env={**os.environ, "COVERAGE_FILE": str(tmp_path / "coverage")},
            stdout=subprocess.PIPE,
            text=True,
        )
        for command in (whole, *parts)
    ]
    collected = []
    for run in runs:
        output = run.communicate()[0]
        assert run.returncode == 0, output[-4000:]
        collected.append([line for line in output.splitlines() if "::" in line])
    assert collected[0]
    assert sorted(collected[0]) == sorted(test for part in collected[1:] for test in part)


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


def test_report_job_installs_only_runtime_packages():
    # `uv run` syncs the development group again unless it is told not to.
    source = (ROOT / ".github/workflows/generate-report.yml").read_text()
    assert re.findall(r"\b(?:uvx? |make setup).*", source) == [
        "uv sync --locked --no-dev --project agent",
        "uv run --no-sync --project agent python scripts/generate_report.py \\",
    ]
    assert "UV_" not in source
    # CI saves its package cache after running the development packages.
    setup = source.split("uses: astral-sh/setup-uv@")[1].split("- name:")[0]
    assert re.search(r"^        enable-cache: false$", setup, re.M)


def test_report_code_imports_only_runtime_packages():
    # Tests run with the development group installed, so they cannot notice this.
    packages = {
        package["name"]: package
        for package in tomllib.loads((ROOT / "agent/uv.lock").read_text())["package"]
    }
    runtime, pending = set(), ["grcinsight-agent"]
    while pending:
        name = pending.pop()
        if name not in runtime:
            runtime.add(name)
            pending += [item["name"] for item in packages[name].get("dependencies", [])]
    assert "httpx" in runtime and "pytest" not in runtime

    installed = packages_distributions()
    files = [ROOT / "scripts/generate_report.py"] + [
        path
        for path in (ROOT / "agent").rglob("*.py")
        if not {"tests", ".venv"} & set(path.relative_to(ROOT / "agent").parts)
    ]
    outside = {
        (path.relative_to(ROOT).as_posix(), module)
        for path in files
        for node in ast.walk(ast.parse(path.read_text()))
        for module in (
            [alias.name for alias in node.names]
            if isinstance(node, ast.Import)
            else (
                [node.module]
                if isinstance(node, ast.ImportFrom) and node.module and not node.level
                else []
            )
        )
        for name in installed.get(module.split(".")[0], [])
        if re.sub(r"[-_.]+", "-", name).lower() not in runtime
    }
    assert not outside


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


def test_publisher_requires_current_main_before_selecting_source(tmp_path):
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
    for revision in (other, "other", "main", "0" * 40, first, trusted):
        result = subprocess.run(
            ["bash", "-e", "-c", shell],
            cwd=tmp_path,
            env={**env, "SOURCE_SHA": revision},
        )
        assert (result.returncode == 0) == (revision == trusted)
        assert git("rev-parse", "HEAD") == trusted


def _node_test_globs(script: str) -> list[str]:
    globs: list[str] = []
    for match in re.finditer(r"node\s+--test\b([^&|;]+)", script):
        for token in re.findall(r"'[^']+'|\"[^\"]+\"|\S+", match.group(1)):
            if not token.startswith("-"):
                globs.append(token.strip("'\""))
    return globs


def _verify_js_and_eval_test_reachability(
    tracked: list[str],
    package_scripts: dict[str, str],
    makefile: str,
    task_evals_source: str,
    playwright_config: str,
) -> None:
    pub_tests = [p for p in tracked if p.startswith("publication/test/") and p.endswith(".test.js")]
    assert pub_tests, "Expected tracked publication/test/*.test.js files"
    pub_globs = _node_test_globs(package_scripts["test"])
    unreached_pub = [p for p in pub_tests if not any(fnmatch.fnmatch(p, g) for g in pub_globs)]
    assert not unreached_pub, f"Unreached publication tests: {unreached_pub}"
    assert "scripts/tests/test_publication.py::test_shared_publication_kit" in makefile

    schedule_tests = [
        p
        for p in tracked
        if p.startswith("scripts/tests/") and (p.endswith(".mjs") or p.endswith(".test.js"))
    ]
    assert schedule_tests, "Expected tracked JS/MJS tests under scripts/tests/"
    schedule_globs = _node_test_globs(package_scripts["test:schedule"])
    unreached_schedule = [
        p for p in schedule_tests if not any(fnmatch.fnmatch(p, g) for g in schedule_globs)
    ]
    assert not unreached_schedule, f"Unreached scripts/tests JS/MJS tests: {unreached_schedule}"
    assert "npm run test:schedule" in makefile

    artifact_specs = [
        p
        for p in tracked
        if p.startswith("scripts/tests/artifact_browser/") and p.endswith(".spec.js")
    ]
    assert artifact_specs, "Expected Playwright artifact specs"
    assert "testDir: __dirname" in playwright_config

    eval_tasks = sorted(
        {
            Path(p).parts[2]
            for p in tracked
            if p.startswith("evals/tasks/") and len(Path(p).parts) >= 4
        }
    )
    assert eval_tasks, "Expected tracked evals/tasks packages"
    missing_eval_tasks = [name for name in eval_tasks if name not in task_evals_source]
    assert (
        not missing_eval_tasks
    ), f"Eval tasks not wired into test_task_evals.py: {missing_eval_tasks}"

    selftests = [
        p
        for p in tracked
        if p.startswith("evals/tasks/") and p.endswith("/tests/selftest_verifier.py")
    ]
    assert len(selftests) == len(eval_tasks)
    assert "selftest_verifier.py" in task_evals_source

    stray_js_tests = [
        p
        for p in tracked
        if re.search(r"(?:^|/)(?:test_[^/]+|[^/]+\.(?:test|spec))\.(?:js|mjs|cjs|ts)$", p)
        and p not in set(pub_tests) | set(schedule_tests) | set(artifact_specs)
    ]
    assert not stray_js_tests, f"Unreached JS/TS test files: {stray_js_tests}"


def test_every_js_ts_playwright_and_eval_test_is_reached_by_ci():
    tracked = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    package_scripts = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["scripts"]
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    task_evals_source = (ROOT / "scripts/tests/test_task_evals.py").read_text(encoding="utf-8")
    playwright_config = (ROOT / "scripts/tests/artifact_browser/playwright.config.js").read_text(
        encoding="utf-8"
    )
    _verify_js_and_eval_test_reachability(
        tracked, package_scripts, makefile, task_evals_source, playwright_config
    )


def test_js_and_eval_reachability_rejects_unwired_test_file():
    tracked = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    package_scripts = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["scripts"]
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    task_evals_source = (ROOT / "scripts/tests/test_task_evals.py").read_text(encoding="utf-8")
    playwright_config = (ROOT / "scripts/tests/artifact_browser/playwright.config.js").read_text(
        encoding="utf-8"
    )

    with pytest.raises(AssertionError, match="unwired.test.mjs"):
        _verify_js_and_eval_test_reachability(
            [*tracked, "scripts/tests/unwired.test.mjs"],
            package_scripts,
            makefile,
            task_evals_source,
            playwright_config,
        )
