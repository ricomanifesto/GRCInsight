"""Unit tests for scripts/generate_report.py SentryDigest cve-signals.json resolution."""

from __future__ import annotations

from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI_PATH = REPO_ROOT / "scripts" / "generate_report.py"
AGENT_DIR = REPO_ROOT / "agent"
if str(AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(AGENT_DIR))

from config.settings import settings  # noqa: E402
from models.api import Report, ReportMetadata, WorkflowResponse  # noqa: E402

SAMPLE_SHA = "0123456789abcdef0123456789abcdef01234567"


def _load_cli_module():
    spec = importlib.util.spec_from_file_location("generate_report_cli_signals", CLI_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("feed_url", "expected"),
    [
        (
            "https://sentrydigest.ricomanifesto.com/feed.xml",
            "https://sentrydigest.ricomanifesto.com/cve-signals.json",
        ),
        (
            f"https://raw.githubusercontent.com/ricomanifesto/SentryDigest/{SAMPLE_SHA}/feed.xml",
            f"https://raw.githubusercontent.com/ricomanifesto/SentryDigest/{SAMPLE_SHA}/cve-signals.json",
        ),
        ("https://example.com/feed.xml", ""),
        ("https://sentrydigest.ricomanifesto.com/other.xml", ""),
        (
            "https://raw.githubusercontent.com/ricomanifesto/SentryDigest/main/feed.xml",
            "",
        ),
        (
            f"https://raw.githubusercontent.com/ricomanifesto/SentryDigest/{SAMPLE_SHA.upper()}/feed.xml",
            "",
        ),
        (
            "https://raw.githubusercontent.com/other-org/SentryDigest/"
            f"{SAMPLE_SHA}/feed.xml",
            "",
        ),
    ],
)
def test_default_cve_signals_url_derives_only_known_sentrydigest_feeds(feed_url, expected):
    cli = _load_cli_module()
    assert cli.default_cve_signals_url(feed_url) == expected


def test_validate_runtime_config_auto_derives_and_overrides_cve_signals_url():
    cli = _load_cli_module()

    public_feed = "https://sentrydigest.ricomanifesto.com/feed.xml"
    pinned_feed = (
        f"https://raw.githubusercontent.com/ricomanifesto/SentryDigest/{SAMPLE_SHA}/feed.xml"
    )
    other_feed = "https://example.com/feed.xml"

    # Automatic derivation for public and commit-pinned SentryDigest feeds.
    cfg_public = cli.validate_runtime_config({}, feed_url=public_feed)
    assert cfg_public.cve_signals_url == "https://sentrydigest.ricomanifesto.com/cve-signals.json"

    cfg_pinned = cli.validate_runtime_config({}, feed_url=pinned_feed)
    assert cfg_pinned.cve_signals_url == (
        f"https://raw.githubusercontent.com/ricomanifesto/SentryDigest/{SAMPLE_SHA}/cve-signals.json"
    )

    # Non-SentryDigest feeds leave cve_signals_url empty.
    cfg_other = cli.validate_runtime_config({}, feed_url=other_feed)
    assert cfg_other.cve_signals_url == ""

    # Explicit CVE_SIGNALS_URL="" disables automatic derivation.
    cfg_disabled_env = cli.validate_runtime_config(
        {"CVE_SIGNALS_URL": ""}, feed_url=public_feed
    )
    assert cfg_disabled_env.cve_signals_url == ""

    # Explicit --cve-signals-url="" disables automatic derivation even when env is set.
    cfg_disabled_cli = cli.validate_runtime_config(
        {"CVE_SIGNALS_URL": "https://env.example/cve-signals.json"},
        feed_url=public_feed,
        cve_signals_url="",
    )
    assert cfg_disabled_cli.cve_signals_url == ""

    # Explicit CVE_SIGNALS_URL env overrides derivation.
    cfg_env_override = cli.validate_runtime_config(
        {"CVE_SIGNALS_URL": "https://env.example/cve-signals.json"},
        feed_url=public_feed,
    )
    assert cfg_env_override.cve_signals_url == "https://env.example/cve-signals.json"

    # Explicit --cve-signals-url CLI flag overrides both derivation and env.
    cfg_cli_override = cli.validate_runtime_config(
        {"CVE_SIGNALS_URL": "https://env.example/cve-signals.json"},
        feed_url=public_feed,
        cve_signals_url="https://cli.example/cve-signals.json",
    )
    assert cfg_cli_override.cve_signals_url == "https://cli.example/cve-signals.json"


@pytest.mark.parametrize(
    ("extra_args", "env_overrides"),
    [
        ([], {"CVE_SIGNALS_URL": "ftp://sentrydigest.example/cve-signals.json"}),
        ([], {"CVE_SIGNALS_URL": "not-a-url"}),
        ([], {"CVE_SIGNALS_URL": "https://sentrydigest.example/bad path"}),
        ([], {"CVE_SIGNALS_URL": "   "}),
        (["--cve-signals-url", "javascript:alert(1)"], {}),
        (["--cve-signals-url", "https://sentrydigest.example/bad\nurl"], {}),
    ],
)
def test_cli_rejects_malformed_cve_signals_url_fail_closed(
    tmp_path, monkeypatch, capsys, extra_args, env_overrides
):
    cli = _load_cli_module()

    async def forbidden(*_args, **_kwargs):
        raise AssertionError("workflow must not run on invalid CVE_SIGNALS_URL")

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", forbidden)
    output_path = tmp_path / "report-data.json"
    exit_code = cli.main(
        [
            "--feed-url",
            "https://sentrydigest.ricomanifesto.com/feed.xml",
            "--output",
            str(output_path),
            *extra_args,
        ],
        env=env_overrides,
    )
    captured = capsys.readouterr()
    assert exit_code == 2
    assert not output_path.exists()
    assert "CVE_SIGNALS_URL" in captured.err


def test_cli_applies_and_restores_derived_cve_signals_url_during_workflow(
    tmp_path, monkeypatch
):
    cli = _load_cli_module()
    observed_signals_urls: list[str] = []

    async def fake_workflow(_feed_url, _config, model_deadline=None):
        observed_signals_urls.append(settings.cve_signals_url)
        return WorkflowResponse(
            status="completed",
            report=Report(
                title="GRC Intelligence Report - 2026-12-09",
                content="## Executive Summary\nTest.",
                generated_at=datetime(2026, 12, 9, 13, 0, 0, tzinfo=timezone.utc),
            ),
            metadata=ReportMetadata(
                article_count=1,
                grc_article_count=1,
                analysis_mode="model",
                requested_model="openrouter/example/model",
                resolved_model="example/model",
            ),
        )

    monkeypatch.setattr(cli, "run_grc_analysis_endpoint", fake_workflow)
    monkeypatch.setattr(settings, "cve_signals_url", "")
    output_path = tmp_path / "report-data.json"

    pinned_feed = (
        f"https://raw.githubusercontent.com/ricomanifesto/SentryDigest/{SAMPLE_SHA}/feed.xml"
    )
    exit_code = cli.main(
        [
            "--feed-url",
            pinned_feed,
            "--model",
            "openrouter/example/model",
            "--report-id",
            "report-20261209-1",
            "--output",
            str(output_path),
        ],
        env={},
    )
    assert exit_code == 0
    assert observed_signals_urls == [
        f"https://raw.githubusercontent.com/ricomanifesto/SentryDigest/{SAMPLE_SHA}/cve-signals.json"
    ]
    assert settings.cve_signals_url == ""

    # Explicit --cve-signals-url="" disables auto-derivation at runtime.
    observed_signals_urls.clear()
    exit_code_disabled = cli.main(
        [
            "--feed-url",
            "https://sentrydigest.ricomanifesto.com/feed.xml",
            "--cve-signals-url",
            "",
            "--model",
            "openrouter/example/model",
            "--report-id",
            "report-20261209-2",
            "--output",
            str(output_path),
        ],
        env={},
    )
    assert exit_code_disabled == 0
    assert observed_signals_urls == [""]
    assert settings.cve_signals_url == ""
