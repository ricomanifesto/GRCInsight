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
    assert "if: always() && steps.start.outcome == 'success'" in block
    assert "TERMINAL: ${{ steps.get-report.outputs.terminal }}" in block
    assert "GENERATE_OUTCOME: ${{ steps.generate.outcome }}" in block
    assert "JOB_STATUS: ${{ job.status }}" in block
    assert "UNCHANGED: ${{ steps.get-report.outputs.unchanged }}" in block
    assert "OUTCOME=unchanged" in shell
    assert "OUTCOME=not-published" in shell
    assert "OUTCOME=cancelled" in shell
    assert "OUTCOME=failed" in shell


def test_evaluate_generated_report_handles_unchanged_mode_without_modifying_site(tmp_path):
    _, shell = step("Evaluate generated report")
    data = {
        "id": "report-100-1",
        "status": "completed",
        "content": "# GRC Intelligence Report - 2026-12-06 - Unchanged\n",
        "metadata": {
            "analysis_mode": "unchanged",
            "requested_model": "openrouter/test/model",
            "resolved_model": "",
            "source_home_url": "https://digest.example/",
            "source_issue_date": "2026-12-06",
            "source_issue_url": "https://digest.example/archive/2026-12-06/",
        },
    }
    (tmp_path / "report-data.json").write_text(json.dumps(data))

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    executable = fake_bin / "python3"
    executable.write_text('#!/bin/sh\necho "must not invoke composer" >&2\nexit 99\n')
    executable.chmod(0o755)

    output = tmp_path / "output"
    output.touch()
    summary = tmp_path / "summary"
    summary.touch()
    result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", shell],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        env={
            **os.environ,
            "PATH": f"{fake_bin}:{os.environ['PATH']}",
            "GITHUB_OUTPUT": str(output),
            "GITHUB_STEP_SUMMARY": str(summary),
            "LLM_MODEL": "openrouter/test/model",
            "FEED_URL": "https://digest.example/feed.xml",
            "REPORT_ID": "report-100-1",
        },
    )
    assert result.returncode == 0, result.stderr
    outputs = output.read_text().splitlines()
    assert "terminal=true" in outputs
    assert "unchanged=true" in outputs
    assert "publishable=true" not in outputs
    assert "refused=true" not in outputs
    summary_text = summary.read_text()
    assert "## Report unchanged" in summary_text
    assert "2026-12-06" in summary_text
    assert not (tmp_path / "site").exists()


@pytest.mark.parametrize(
    "terminal,published,retained,unchanged,generate_outcome,job_status,expected",
    [
        ("true", "", "", "", "success", "success", "not-published"),
        ("true", "true", "", "", "success", "success", "published"),
        ("true", "", "true", "", "success", "success", "retained"),
        ("true", "", "", "true", "success", "success", "unchanged"),
        ("true", "", "", "", "cancelled", "cancelled", "not-published"),
        ("", "", "", "", "cancelled", "failure", "cancelled"),
        ("", "", "", "", "success", "cancelled", "cancelled"),
        ("", "", "", "", "failure", "failure", "failed"),
    ],
)
def test_completion_records_publication_outcome_separately(
    tmp_path,
    terminal,
    published,
    retained,
    unchanged,
    generate_outcome,
    job_status,
    expected,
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
            "TERMINAL": terminal,
            "PUBLISHED": published,
            "RETAINED": retained,
            "UNCHANGED": unchanged,
            "GENERATE_OUTCOME": generate_outcome,
            "JOB_STATUS": job_status,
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


LIGHTNING = "openrouter/nvidia/nemotron-3.5-lightning:free"


@pytest.mark.parametrize(
    "llm_model,analysis,report,input_readmit,expected_readmit",
    [
        (LIGHTNING, "", "", "false", "false"),
        (LIGHTNING, "", "", "true", "true"),
        (LIGHTNING, "off", " ", "false", "false"),
        (LIGHTNING, "", "off", "false", "false"),
        (LIGHTNING, "off", "off", "false", "true"),
        (LIGHTNING, "openrouter/z-ai/glm-5.3:free", "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free", "false", "true"),
        ("openrouter/test/model:free", "", "", "false", "true"),
        ("openrouter/test/model", "", "", "false", "false"),
        ("openrouter/test/model", "", "", "true", "true"),
    ],
)
def test_admit_generation_enables_readmit_for_free_routes_only(
    tmp_path, llm_model, analysis, report, input_readmit, expected_readmit
):
    _, shell = step("Admit generation")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    git = fake_bin / "git"
    git.write_text("#!/bin/sh\nexit 0\n")
    git.chmod(0o755)
    node = fake_bin / "node"
    node.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > admit-args\n')
    node.chmod(0o755)
    subprocess.run(
        ["bash", "-e", "-c", shell],
        cwd=tmp_path,
        check=True,
        env={
            **os.environ,
            "PATH": f"{fake_bin}:{os.environ['PATH']}",
            "LLM_MODEL": llm_model,
            "READMIT": input_readmit,
            "GRC_ANALYSIS_FALLBACK_MODEL": analysis,
            "GRC_REPORT_FALLBACK_MODEL": report,
            "GITHUB_EVENT_NAME": "schedule",
            "GITHUB_EVENT_PATH": "/tmp/event.json",
            "GITHUB_RUN_ID": "77",
            "GITHUB_RUN_ATTEMPT": "1",
        },
    )
    args = (tmp_path / "admit-args").read_text().splitlines()
    assert args == [
        "publication/cli.js",
        "admit",
        "--event-name",
        "schedule",
        "--event-path",
        "/tmp/event.json",
        "--run-id",
        "77",
        "--run-attempt",
        "1",
        "--readmit",
        expected_readmit,
    ]


def test_record_generation_start_omits_handle_and_exports_report_id(tmp_path):
    _, shell = step("Record generation start")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    node = fake_bin / "node"
    node.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > invoked-args\n')
    node.chmod(0o755)
    output = tmp_path / "output"
    output.touch()
    subprocess.run(
        ["bash", "-e", "-c", shell],
        cwd=tmp_path,
        check=True,
        env={
            **os.environ,
            "PATH": f"{fake_bin}:{os.environ['PATH']}",
            "ADMISSION_KEY": "digest:deadbeef",
            "GITHUB_RUN_ID": "99",
            "GITHUB_RUN_ATTEMPT": "2",
            "GITHUB_OUTPUT": str(output),
        },
    )
    args = (tmp_path / "invoked-args").read_text().splitlines()
    assert args == [
        "publication/cli.js",
        "invoked",
        "--key",
        "digest:deadbeef",
        "--run-id",
        "99",
    ]
    assert output.read_text().splitlines() == ["REPORT_ID=report-99-2"]


@pytest.mark.parametrize(
    "admission_key,admission_feed,expected_feed",
    [
        (
            "digest:0123456789abcdef0123456789abcdef01234567",
            "https://raw.githubusercontent.com/ricomanifesto/SentryDigest/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/payload/feed.xml",
            "https://raw.githubusercontent.com/ricomanifesto/SentryDigest/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/payload/feed.xml",
        ),
        ("run:12345", "", "none"),
    ],
)
def test_commit_and_push_writes_and_preserves_admission_trailers(
    tmp_path, admission_key, admission_feed, expected_feed
):
    block, shell = step("Commit and push report")
    assert "ADMISSION_KEY: ${{ steps.admission.outputs.admission_key }}" in block
    assert "ADMISSION_FEED: ${{ steps.admission.outputs.feed_url }}" in block

    git_env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture",
        "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    }

    origin = tmp_path / "origin.git"
    repo = tmp_path / "repo"
    subprocess.run(
        ["git", "init", "--bare", "--quiet", "--initial-branch=main", str(origin)],
        env=git_env,
        check=True,
    )
    subprocess.run(["git", "clone", "--quiet", str(origin), str(repo)], env=git_env, check=True)
    for rel, text in (
        ("site/index.md", "# Old report\n"),
        ("site/index.html", "<html>old</html>\n"),
        (
            "site/evidence-manifest.json",
            json.dumps(
                {
                    "generated_at": "2026-12-05T00:00:00Z",
                    "requested_model": "openrouter/test/model:free",
                    "resolved_model": "test/model:free",
                    "digest_issue_url": "https://sentrydigest.ricomanifesto.com/archive/2026-12-05/",
                }
            )
            + "\n",
        ),
        ("site/publication-state.json", '{"outcome":"published"}\n'),
        ("site/publication-history.json", '{"events":[]}\n'),
        ("site/publication-history/index.html", "<html>history</html>\n"),
        ("site/archive/index.html", "<html>archive</html>\n"),
        ("site/current-findings.json", '{"schema_version":1}\n'),
        ("site/control-trends.json", '{"schema_version":1}\n'),
        ("site/llms.txt", "# GRCInsight\n"),
        (
            "site/robots.txt",
            "User-agent: *\nAllow: /\n\nSitemap: https://grcinsight.ricomanifesto.com/sitemap.xml\n",
        ),
        ("site/sitemap.xml", "<urlset></urlset>\n"),
    ):
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    subprocess.run(["git", "add", "."], cwd=repo, env=git_env, check=True)
    subprocess.run(
        ["git", "commit", "--quiet", "--no-gpg-sign", "-m", "initial"],
        cwd=repo,
        env=git_env,
        check=True,
    )
    subprocess.run(["git", "push", "--quiet", "origin", "main"], cwd=repo, env=git_env, check=True)

    (repo / "site/index.md").write_text("# New report\n")
    (repo / "site/index.html").write_text("<html>new</html>\n")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    for tool in ("python3", "make"):
        stub = fake_bin / tool
        stub.write_text("#!/bin/sh\nexit 0\n")
        stub.chmod(0o755)
    real_git = subprocess.run(
        ["which", "git"], capture_output=True, text=True, check=True
    ).stdout.strip()
    git_wrapper = fake_bin / "git"
    git_wrapper.write_text(
        f"#!/bin/sh\n"
        f'if [ "$1" = "push" ] && [ ! -f "{tmp_path}/pushed-once" ]; then\n'
        f'  touch "{tmp_path}/pushed-once"\n'
        f"  exit 1\n"
        f"fi\n"
        f'exec "{real_git}" "$@"\n'
    )
    git_wrapper.chmod(0o755)

    output = tmp_path / "output"
    output.touch()
    summary = tmp_path / "summary"
    summary.touch()
    subprocess.run(
        ["bash", "-e", "-c", shell],
        cwd=repo,
        check=True,
        env={
            **git_env,
            "PATH": f"{fake_bin}:{os.environ['PATH']}",
            "GITHUB_REF_NAME": "main",
            "GITHUB_OUTPUT": str(output),
            "GITHUB_STEP_SUMMARY": str(summary),
            "FEED_URL": "https://sentrydigest.ricomanifesto.com/feed.xml",
            "LLM_MODEL": "openrouter/test/model:free",
            "PUBLISHED_AT": "2026-12-05T00:00:00.000000Z",
            "ADMISSION_KEY": admission_key,
            "ADMISSION_FEED": admission_feed,
        },
    )
    assert "published=true" in output.read_text()

    commit_body = subprocess.run(
        [real_git, "log", "-1", "--format=%B", "main"],
        cwd=origin,
        env=git_env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert commit_body.strip() == (
        "Update GRC intelligence report [automated]\n\n"
        f"Admission-Key: {admission_key}\n"
        f"Admission-Feed: {expected_feed}"
    )

    # Verify the exact git trailer query used by publication/src/admission.ts findAdmissionReport.
    trailer_format = (
        "%H%x1f%(trailers:key=Admission-Key,valueonly,separator=%x1d)"
        "%x1f%(trailers:key=Admission-Feed,valueonly,separator=%x1d)%x1e"
    )
    trailer_log = subprocess.run(
        [real_git, "log", "main", f"--format={trailer_format}", "--", "site/index.md"],
        cwd=origin,
        env=git_env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    matches = [
        parts[0]
        for chunk in trailer_log.split("\x1e")
        if len(parts := chunk.strip().split("\x1f")) == 3
        and parts[0]
        and parts[1] == admission_key
        and parts[2] == expected_feed
    ]
    assert len(matches) == 1


@pytest.mark.parametrize(
    ("decision", "expected_code"),
    [
        ("reattach", 1),
        ("admitted", 0),
        ("skipped-duplicate", 0),
        ("uncertain", 0),
        ("", 0),
    ],
)
def test_verify_admission_decision_fails_closed_on_reattach(tmp_path, decision, expected_code):
    block, shell = step("Verify admission decision")
    assert "ADMISSION_DECISION: ${{ steps.admission.outputs.decision }}" in block
    assert "${{" not in shell
    result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", shell],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        env={
            **os.environ,
            "ADMISSION_DECISION": decision,
        },
    )
    assert result.returncode == expected_code
    if decision == "reattach":
        assert (
            "::error::Stateless Actions workflow cannot reattach to prior handle; "
            "re-run with readmit=true after verifying prior run status"
        ) in result.stderr


def test_evaluate_generated_report_skips_no_eligible_evidence_without_retained_refusal(tmp_path):
    _, shell = step("Evaluate generated report")
    data = {
        "id": "report-100-1",
        "status": "completed",
        "outcome": "no_eligible_evidence",
        "content": "# GRC Intelligence Report - 2026-12-16 - Unavailable\n",
        "metadata": {
            "outcome": "no_eligible_evidence",
            "analysis_mode": "fallback",
            "refusal_category": None,
            "fallback_reason": (
                "Report quality validation failed: no GRC-relevant articles or "
                "primary regulatory sources in feed"
            ),
            "requested_model": "openrouter/test/model",
            "resolved_model": "",
            "source_home_url": "https://digest.example/",
            "source_issue_date": "2026-12-16",
            "source_issue_url": "https://digest.example/archive/2026-12-16/",
        },
    }
    (tmp_path / "report-data.json").write_text(json.dumps(data))

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    executable = fake_bin / "python3"
    executable.write_text('#!/bin/sh\necho "must not invoke composer or classifier" >&2\nexit 99\n')
    executable.chmod(0o755)

    output = tmp_path / "output"
    output.touch()
    summary = tmp_path / "summary"
    summary.touch()
    result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", shell],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        env={
            **os.environ,
            "PATH": f"{fake_bin}:{os.environ['PATH']}",
            "GITHUB_OUTPUT": str(output),
            "GITHUB_STEP_SUMMARY": str(summary),
            "LLM_MODEL": "openrouter/test/model",
            "FEED_URL": "https://digest.example/feed.xml",
            "REPORT_ID": "report-100-1",
        },
    )
    assert result.returncode == 0, result.stderr
    outputs = output.read_text().splitlines()
    assert "terminal=true" in outputs
    assert "refused=true" not in outputs
    assert "publishable=true" not in outputs
    assert not (tmp_path / "site").exists()


def test_evaluate_generated_report_routes_typed_fallback_refusal_and_rejects_bad_outcome(tmp_path):
    _, shell = step("Evaluate generated report")

    # Typed fallback_refused uses metadata.refusal_category via scripts/publication_state.py.
    refused_data = {
        "id": "report-100-1",
        "status": "completed",
        "outcome": "fallback_refused",
        "content": "# GRC Intelligence Report - Unavailable\n",
        "metadata": {
            "outcome": "fallback_refused",
            "analysis_mode": "fallback",
            "refusal_category": "provider_rate_limit",
            "fallback_reason": "Model report generation unavailable",
            "requested_model": "openrouter/test/model",
            "resolved_model": "",
            "source_home_url": "https://digest.example/",
            "source_issue_date": "2026-12-16",
            "source_issue_url": "https://digest.example/archive/2026-12-16/",
        },
    }
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    (scripts_dir / "publication_state.py").write_text(
        (ROOT / "scripts" / "publication_state.py").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (tmp_path / "report-data.json").write_text(json.dumps(refused_data))
    output = tmp_path / "output"
    output.touch()
    summary = tmp_path / "summary"
    summary.touch()
    result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", shell],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        env={
            **os.environ,
            "GITHUB_OUTPUT": str(output),
            "GITHUB_STEP_SUMMARY": str(summary),
            "LLM_MODEL": "openrouter/test/model",
            "FEED_URL": "https://digest.example/feed.xml",
            "REPORT_ID": "report-100-1",
        },
    )
    assert result.returncode == 0, result.stderr
    outputs = output.read_text().splitlines()
    assert "terminal=true" in outputs
    assert "refused=true" in outputs
    assert "refusal_category=provider_rate_limit" in outputs

    # Unrecognized or contradictory .outcome fails closed.
    for bad_outcome, mode in (
        ("unexpected_state", "model"),
        ("model_ready", "fallback"),
        ("fallback_refused", "model"),
        ("evidence_unchanged", "model"),
        ("pre_model_failed", "model"),
    ):
        bad_data = {
            **refused_data,
            "outcome": bad_outcome,
            "metadata": {
                **refused_data["metadata"],
                "outcome": bad_outcome,
                "analysis_mode": mode,
                "resolved_model": "test/model" if mode == "model" else "",
            },
        }
        (tmp_path / "report-data.json").write_text(json.dumps(bad_data))
        bad_output = tmp_path / f"bad-output-{bad_outcome}-{mode}"
        bad_output.touch()
        bad_res = subprocess.run(
            ["bash", "-e", "-o", "pipefail", "-c", shell],
            cwd=tmp_path,
            text=True,
            capture_output=True,
            env={
                **os.environ,
                "GITHUB_OUTPUT": str(bad_output),
                "GITHUB_STEP_SUMMARY": str(summary),
                "LLM_MODEL": "openrouter/test/model",
                "FEED_URL": "https://digest.example/feed.xml",
                "REPORT_ID": "report-100-1",
            },
        )
        assert bad_res.returncode != 0, (bad_outcome, mode)
        assert "publishable=true" not in bad_output.read_text()

