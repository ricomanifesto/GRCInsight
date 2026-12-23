"""Unit tests for the direct Python report generation CLI (scripts/generate_report.py)."""

from __future__ import annotations

from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

from core.report_plan import load_report_plan, render_report_plan
from core.runtime import get_model_deadline, get_report_id
from models.api import APIError, Report, ReportMetadata, WorkflowResponse
from test_report_evidence import SOURCE, selection_plan, stored_report

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI_PATH = REPO_ROOT / "scripts" / "generate_report.py"
COMPOSER_PATH = REPO_ROOT / "scripts" / "compose_site_report.py"
CHECKER_PATH = REPO_ROOT / "scripts" / "check_site_report.py"
BUILDER_PATH = REPO_ROOT / "scripts" / "build_site.py"
PUB_STATE_PATH = REPO_ROOT / "scripts" / "publication_state.py"
DIAGNOSTICS_PATH = REPO_ROOT / "scripts" / "relevance_diagnostics.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("generate_report_cli", CLI_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_cli_model_completed_output_is_compatible_with_site_composer(tmp_path, monkeypatch):
    cli = load_cli_module()
    report_plan = selection_plan()
    source_articles = [SOURCE]
    stored = stored_report(
        render_report_plan(load_report_plan(report_plan, source_articles), source_articles),
        report_plan,
    )
    stored["metadata"]["relevance_diagnostics"] = {
        "mode": "enabled",
        "route": "decision",
        "keep_violations": 0,
        "models": ["typesafe/jev-1.13"],
        "cost": "0.0000042",
        "positions": 1,
        "dropped_positions": 0,
    }

    async def fake_workflow(feed_url, config, model_deadline=None):
        assert feed_url == "https://digest.example/feed.xml"
        assert config.model == "openrouter/example/model"
        assert config.max_tokens == 8000
        assert config.focus_areas == ["governance", "compliance", "risk"]
        return WorkflowResponse(
            status="completed",
            report=Report(
                title=stored["title"],
                content=stored["content"],
                generated_at=datetime.fromisoformat(stored["generated_at"].replace("Z", "+00:00")),
            ),
            metadata=ReportMetadata(**stored["metadata"]),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    output_path = tmp_path / "report-data.json"
    exit_code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--model",
            "openrouter/example/model",
            "--report-id",
            "report-424242-1",
            "--output",
            str(output_path),
        ],
        env={"OPENROUTER_API_KEY": "synthetic-secret", "GRC_RELEVANCE_MODE": "enabled"},
    )

    assert exit_code == 0
    written = json.loads(output_path.read_text(encoding="utf-8"))
    assert written["id"] == "report-424242-1"
    assert written["status"] == "completed"
    assert written["generated_at"].endswith("Z")
    assert written["metadata"]["report_plan"] == report_plan
    assert written["metadata"]["relevance_diagnostics"]["mode"] == "enabled"

    composer = runpy.run_path(str(COMPOSER_PATH))
    checker = runpy.run_path(str(CHECKER_PATH))
    builder = runpy.run_path(str(BUILDER_PATH))
    markdown = composer["compose_report"](
        written, "https://digest.example/feed.xml", "openrouter/example/model"
    )
    manifest = composer["evidence_manifest"](
        written, composer["source_articles"](written["metadata"])
    )
    checker["validate_evidence_manifest"](
        markdown,
        builder["report_fields"](markdown),
        json.dumps(manifest),
        require_current_schema=True,
        require_current_contract=True,
    )
    assert manifest["report_plan"] == report_plan
    assert "relevance_diagnostics" not in json.dumps(manifest)


@pytest.mark.parametrize(
    "report_id",
    ["report-987654-2", "report_20261107_181614_123"],
)
def test_cli_output_is_compatible_with_relevance_diagnostics(tmp_path, monkeypatch, report_id):
    cli = load_cli_module()
    observed_ids = []

    async def fake_workflow(_feed_url, _config, model_deadline=None):
        observed_ids.append(get_report_id())
        return WorkflowResponse(
            status="completed",
            report=Report(
                title="GRC Intelligence Report - 2026-11-07",
                content="## Executive Summary\nTest.",
                generated_at=datetime(2026, 11, 7, 13, 0, 0, tzinfo=timezone.utc),
            ),
            metadata=ReportMetadata(
                article_count=2,
                grc_article_count=1,
                analysis_mode="model",
                relevance_diagnostics={"mode": "shadow", "keep_violations": 0, "positions": 2},
            ),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    output_path = tmp_path / "report-data.json"
    summary_path = tmp_path / "summary.md"
    exit_code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--model",
            "openrouter/example/model",
            "--report-id",
            report_id,
            "--output",
            str(output_path),
        ],
        env={"GRC_RELEVANCE_MODE": "shadow"},
    )
    assert exit_code == 0
    assert observed_ids == [report_id]
    assert get_report_id() is None

    diag = subprocess.run(
        [
            sys.executable,
            str(DIAGNOSTICS_PATH),
            "--report-id",
            report_id,
            "--report-data",
            str(output_path),
            "--summary",
            str(summary_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert diag.returncode == 0, diag.stderr
    summary_text = summary_path.read_text(encoding="utf-8")
    assert f"Report `{report_id}`" in summary_text
    assert '"mode":"shadow"' in summary_text
    assert '"keep_violations":0' in summary_text


def test_cli_fallback_output_is_compatible_with_publication_state_classify(tmp_path, monkeypatch):
    cli = load_cli_module()

    async def fake_workflow(_feed_url, _config, model_deadline=None):
        return WorkflowResponse(
            status="completed",
            report=Report(
                title="GRC Intelligence Report - 2026-11-07",
                content="# GRC Intelligence Report - Unavailable",
                generated_at=datetime(2026, 11, 7, 13, 0, 0, tzinfo=timezone.utc),
            ),
            metadata=ReportMetadata(
                article_count=4,
                grc_article_count=1,
                analysis_mode="fallback",
                fallback_reason="OpenRouter returned HTTP 429 rate limit",
                requested_model="openrouter/example/model",
            ),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    output_path = tmp_path / "report-data.json"
    exit_code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--model",
            "openrouter/example/model",
            "--report-id",
            "report-555-1",
            "--output",
            str(output_path),
        ],
        env={},
    )
    assert exit_code == 0

    classified = subprocess.run(
        [sys.executable, str(PUB_STATE_PATH), "classify", "--report-data", str(output_path)],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert classified.returncode == 0, classified.stderr
    assert classified.stdout.strip() == "provider_rate_limit"


def test_cli_propagates_and_resets_deadline_and_report_id(tmp_path, monkeypatch):
    cli = load_cli_module()
    observed = {}

    async def fake_workflow(_feed_url, config, model_deadline=None):
        observed["arg_deadline"] = model_deadline
        observed["ctx_deadline"] = get_model_deadline()
        observed["ctx_report_id"] = get_report_id()
        observed["max_tokens"] = config.max_tokens
        observed["focus_areas"] = config.focus_areas
        return WorkflowResponse(
            status="completed",
            report=Report(
                title="GRC Report",
                content="body",
                generated_at=datetime(2026, 11, 7, 13, 0, 0, tzinfo=timezone.utc),
            ),
            metadata=ReportMetadata(article_count=1, grc_article_count=1, analysis_mode="model"),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    monkeypatch.setattr(cli.time, "monotonic", lambda: 1000.0)
    output_path = tmp_path / "report-data.json"
    exit_code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--model",
            "openrouter/example/model",
            "--max-tokens",
            "4096",
            "--focus-areas",
            "governance",
            "audit",
            "--report-id",
            "report-777-3",
            "--deadline-seconds",
            "120",
            "--output",
            str(output_path),
        ],
        env={},
    )
    assert exit_code == 0
    assert observed == {
        "arg_deadline": 1120.0,
        "ctx_deadline": 1120.0,
        "ctx_report_id": "report-777-3",
        "max_tokens": 4096,
        "focus_areas": ["governance", "audit"],
    }
    assert get_model_deadline() is None
    assert get_report_id() is None


def test_cli_failed_workflow_sanitizes_error_and_exits_nonzero(tmp_path, monkeypatch, capsys):
    cli = load_cli_module()

    async def fake_workflow(_feed_url, _config, model_deadline=None):
        return WorkflowResponse(
            status="failed",
            error=APIError(
                code="RSS_FETCH_FAILED",
                message="Failed to fetch RSS feed",
                details="raw-upstream-secret-payload-must-not-leak",
            ),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    output_path = tmp_path / "report-data.json"
    exit_code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--model",
            "openrouter/example/model",
            "--report-id",
            "report-888-1",
            "--output",
            str(output_path),
        ],
        env={"OPENROUTER_API_KEY": "synthetic-secret-value"},
    )
    captured = capsys.readouterr()
    assert exit_code == 1
    data = json.loads(output_path.read_text(encoding="utf-8"))
    assert captured.out == ""
    assert captured.err.strip() == "Report generation failed; details recorded in output JSON."
    assert data["id"] == "report-888-1"
    assert data["status"] == "failed"
    assert data["error"] == "RSS_FETCH_FAILED: Failed to fetch RSS feed"
    assert "raw-upstream-secret-payload-must-not-leak" not in output_path.read_text(
        encoding="utf-8"
    )
    assert "raw-upstream-secret-payload-must-not-leak" not in captured.out + captured.err
    assert "synthetic-secret-value" not in captured.out + captured.err


def test_cli_defaults_relevance_mode_to_off_when_unset():
    cli = load_cli_module()
    cfg = cli.validate_runtime_config({}, feed_url="https://digest.example/feed.xml")
    assert cfg.model == "openrouter/nvidia/nemotron-3.5-lightning:free"
    assert cfg.max_tokens == 8000
    assert cfg.focus_areas == ("governance", "compliance", "risk")
    assert cfg.relevance_mode == "off"
    assert cfg.relevance_min_probability == 0.95
    assert cfg.relevance_timeout_seconds == 4.0


@pytest.mark.parametrize(
    ("extra_args", "env_overrides"),
    [
        (["--model", "anthropic/claude-sonnet-4-6"], {}),
        (["--model", "openrouter/"], {}),
        ([], {"LLM_MODEL": "gpt-5"}),
        (["--max-tokens", "0"], {}),
        (["--max-tokens", "16001"], {}),
        (["--extended-report-budget"], {}),
        (["--extended-report-budget", "--extended-report-budget", "--max-tokens=16000"], {}),
        (["--extended-report-budget", "--max-tokens", "4096"], {}),
        (
            ["--extended-report-budget", "--max-tokens", "16000"],
            {"LLM_MODEL": "openrouter/other:free"},
        ),
        (["--extended-report-budget", "--max-tokens", "4096", "--max-tokens=16000"], {}),
        (["--deadline-seconds", "0"], {}),
        (["--deadline-seconds", "nan"], {}),
        ([], {"GRC_RELEVANCE_MODE": "enabled,LOG_LEVEL=DEBUG"}),
        ([], {"GRC_RELEVANCE_MODE": ""}),
        ([], {"GRC_RELEVANCE_MIN_PROBABILITY": "nan"}),
        ([], {"GRC_RELEVANCE_MIN_PROBABILITY": "0.49"}),
        ([], {"GRC_RELEVANCE_MIN_PROBABILITY": "1.01"}),
        ([], {"GRC_RELEVANCE_MIN_PROBABILITY": "invalid"}),
        ([], {"GRC_RELEVANCE_TIMEOUT_SECONDS": "0"}),
        ([], {"GRC_RELEVANCE_TIMEOUT_SECONDS": "11"}),
    ],
)
def test_cli_rejects_invalid_runtime_config_before_workflow_without_leaking_secrets(
    tmp_path, monkeypatch, capsys, extra_args, env_overrides
):
    cli = load_cli_module()
    secret = "sk-or-v1-synthetic-never-print-this"

    async def forbidden(*_args, **_kwargs):
        raise AssertionError("workflow must not run on invalid configuration")

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", forbidden)
    output_path = tmp_path / "report-data.json"
    env = {"OPENROUTER_API_KEY": secret, **env_overrides}
    exit_code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--output",
            str(output_path),
            *extra_args,
        ],
        env=env,
    )
    captured = capsys.readouterr()
    assert exit_code != 0
    assert not output_path.exists()
    assert secret not in captured.out + captured.err


def test_cli_adds_route_provenance_to_report_data_metadata(tmp_path, monkeypatch):
    cli = load_cli_module()

    async def fake_workflow(_feed_url, _config, model_deadline=None):
        return WorkflowResponse(
            status="completed",
            report=Report(
                title="GRC Intelligence Report - 2026-12-05",
                content="## Executive Summary\nTest.",
                generated_at=datetime(2026, 12, 5, 13, 0, 0, tzinfo=timezone.utc),
            ),
            metadata=ReportMetadata(
                article_count=2,
                grc_article_count=1,
                analysis_mode="model",
                requested_model="openrouter/nvidia/nemotron-3-ultra-550b-a55b:free",
                resolved_model="nvidia/nemotron-3-ultra-550b-a55b:free",
            ),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    output_path = tmp_path / "report-data.json"
    exit_code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--model",
            "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free",
            "--report-id",
            "report-20261205-1",
            "--output",
            str(output_path),
        ],
        env={},
    )
    assert exit_code == 0
    data = json.loads(output_path.read_text(encoding="utf-8"))
    provenance = data["metadata"]["route_provenance"]
    assert provenance["requested_models"] == ["nvidia/nemotron-3-ultra-550b-a55b:free"]
    assert provenance["requested_providers"] == ["openrouter"]
    assert provenance["selected_models"] == ["nvidia/nemotron-3-ultra-550b-a55b:free"]
    assert provenance["actual_models"] == ["nvidia/nemotron-3-ultra-550b-a55b:free"]
    assert provenance["providers"] == ["openrouter"]
    assert provenance["used_fallback"] is False
    assert provenance["request_count"] == 1
    assert len(provenance["attempts"]) == 1
    assert provenance["attempts"][0]["outcome"] == "succeeded"


def test_cli_route_provenance_records_fallback_failure(tmp_path, monkeypatch):
    cli = load_cli_module()

    async def fake_workflow(_feed_url, _config, model_deadline=None):
        return WorkflowResponse(
            status="completed",
            report=Report(
                title="GRC Intelligence Report - 2026-12-05",
                content="# GRC Intelligence Report - Unavailable",
                generated_at=datetime(2026, 12, 5, 13, 0, 0, tzinfo=timezone.utc),
            ),
            metadata=ReportMetadata(
                article_count=2,
                grc_article_count=1,
                analysis_mode="fallback",
                fallback_reason="OpenRouter returned HTTP 503",
                requested_model="openrouter/nvidia/nemotron-3-ultra-550b-a55b:free",
                resolved_model="",
            ),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    output_path = tmp_path / "report-data.json"
    exit_code = cli.main(
        [
            "--feed-url",
            "https://digest.example/feed.xml",
            "--model",
            "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free",
            "--report-id",
            "report-20261205-2",
            "--output",
            str(output_path),
        ],
        env={},
    )
    assert exit_code == 0
    data = json.loads(output_path.read_text(encoding="utf-8"))
    provenance = data["metadata"]["route_provenance"]
    assert provenance["requested_models"] == ["nvidia/nemotron-3-ultra-550b-a55b:free"]
    assert provenance["selected_models"] == []
    assert provenance["actual_models"] == []
    assert provenance["providers"] == []
    assert provenance["used_fallback"] is False
    assert provenance["request_count"] == 0
    assert len(provenance["attempts"]) == 1
    assert provenance["attempts"][0]["outcome"] == "failed"


def test_cli_logs_only_known_attempt_fields_in_order(tmp_path, monkeypatch, capfd):
    cli = load_cli_module()
    model = "nvidia/nemotron-3-ultra-550b-a55b:free"
    private = "private\n::warning::unexpected"
    attempt = {
        "purpose": "report",
        "selected_model": model,
        "actual_model": private,
        "outcome": "succeeded",
    }
    attempts = [
        None,
        attempt,
        dict(attempt, purpose=private),
        dict(attempt, selected_model=private),
        dict(attempt, outcome=private),
        dict(attempt, selected_model=[]),
        dict(attempt, outcome="failed", error_code=private),
        attempt,
    ]

    async def fake_workflow(*args, **kwargs):
        return WorkflowResponse(
            status="completed",
            metadata=ReportMetadata(
                article_count=1, grc_article_count=1, route_provenance={"attempts": attempts}
            ),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    output = tmp_path / "report-data.json"
    assert (
        cli.main(["--feed-url", "https://example.org/feed", "--output", str(output)], env={}) == 0
    )
    assert json.loads(output.read_text())["metadata"]["route_provenance"]["attempts"] == attempts
    captured = capfd.readouterr()
    assert captured.out == ""
    assert captured.err.splitlines() == [
        f"model_attempt stage=report model={model} outcome=succeeded",
        f"model_attempt stage=report model={model} outcome=failed error_code=unknown",
        f"model_attempt stage=report model={model} outcome=succeeded",
    ]


def test_cli_closed_stderr_pipe_preserves_exit_at_shutdown(tmp_path):
    output = tmp_path / "report-data.json"
    program = """
import sys
from unittest.mock import AsyncMock
from scripts import generate_report as cli
from models.api import ReportMetadata, WorkflowResponse

attempt = {"purpose": "report", "selected_model": cli.PAID_BACKUP.model_id, "outcome": "succeeded"}
metadata = ReportMetadata(article_count=1, grc_article_count=1, route_provenance={"attempts": [attempt]})
cli.execute_generation = AsyncMock(return_value=WorkflowResponse(status="completed", metadata=metadata))
sys.exit(cli.main(["--feed-url", "https://example.org/feed", "--output", sys.argv[1]], env={}))
"""
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, "wb") as pipe:
        result = subprocess.run(
            [sys.executable, "-E", "-c", program, str(output)],
            cwd=REPO_ROOT,
            stderr=pipe,
            stdout=subprocess.PIPE,
        )
    assert json.loads(output.read_text())["status"] == "completed"
    assert result.returncode == 0
    assert result.stdout == b""
