"""Contract tests for source revision provenance and integer schema versions."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any, cast

import httpx
import pytest

from core.article_evidence import EXTRACTION_VERSION as ARTICLE_EXTRACTION_VERSION
from core.report_evidence import REPORT_CONTRACT_VERSION as EVIDENCE_REPORT_CONTRACT_VERSION
from core.versioning import (
    EVIDENCE_MANIFEST_SCHEMA_VERSION,
    EXTRACTION_VERSION,
    REPORT_CONTRACT_VERSION,
    REPORT_DATA_SCHEMA_VERSION,
    resolve_source_revision,
)
from main import app
from models.api import APIError, HealthStatus, Report, ReportMetadata, WorkflowResponse

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI_PATH = REPO_ROOT / "scripts" / "generate_report.py"
REVISION_ENV_VARS = ("GRCINSIGHT_SOURCE_REVISION", "VERCEL_GIT_COMMIT_SHA", "GITHUB_SHA")


def _clear_revision_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in REVISION_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


def _request(method: str, url: str) -> httpx.Response:
    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=cast(Any, app))
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await client.request(method, url)

    return asyncio.run(send())


def _load_cli_module():
    spec = importlib.util.spec_from_file_location("generate_report_cli_versioning", CLI_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_canonical_schema_and_contract_version_constants():
    assert type(REPORT_DATA_SCHEMA_VERSION) is int
    assert REPORT_DATA_SCHEMA_VERSION == 1

    assert type(EVIDENCE_MANIFEST_SCHEMA_VERSION) is int
    assert EVIDENCE_MANIFEST_SCHEMA_VERSION == 3

    assert type(REPORT_CONTRACT_VERSION) is int
    assert REPORT_CONTRACT_VERSION == 7
    assert REPORT_CONTRACT_VERSION == EVIDENCE_REPORT_CONTRACT_VERSION

    assert type(EXTRACTION_VERSION) is int
    assert EXTRACTION_VERSION == 1
    assert EXTRACTION_VERSION == ARTICLE_EXTRACTION_VERSION


def test_resolve_source_revision_precedence():
    sha_primary = "1111111111111111111111111111111111111111"
    sha_vercel = "2222222222222222222222222222222222222222"
    sha_github = "3333333333333333333333333333333333333333"

    assert (
        resolve_source_revision(
            {
                "GRCINSIGHT_SOURCE_REVISION": sha_primary,
                "VERCEL_GIT_COMMIT_SHA": sha_vercel,
                "GITHUB_SHA": sha_github,
            }
        )
        == sha_primary
    )
    assert (
        resolve_source_revision(
            {
                "VERCEL_GIT_COMMIT_SHA": sha_vercel,
                "GITHUB_SHA": sha_github,
            }
        )
        == sha_vercel
    )
    assert resolve_source_revision({"GITHUB_SHA": sha_github}) == sha_github


def test_resolve_source_revision_normalizes_uppercase_and_whitespace():
    assert resolve_source_revision({"GRCINSIGHT_SOURCE_REVISION": "  AbCdEf0123  "}) == "abcdef0123"
    assert resolve_source_revision({"GITHUB_SHA": "\t0123456\n"}) == "0123456"
    assert resolve_source_revision({"VERCEL_GIT_COMMIT_SHA": "A" * 40}) == "a" * 40


@pytest.mark.parametrize(
    "invalid_value",
    [
        "",
        "   ",
        "1.0.0",
        "v1.2.3",
        "123456",
        "a" * 41,
        "123456g",
        "deadbeef!",
        "abcdef1\ninjected",
        "HEAD",
    ],
)
def test_resolve_source_revision_rejects_malformed_values(invalid_value: str):
    assert resolve_source_revision({"GRCINSIGHT_SOURCE_REVISION": invalid_value}) == "unknown"


def test_resolve_source_revision_skips_malformed_and_defaults_to_unknown(monkeypatch):
    assert (
        resolve_source_revision(
            {
                "GRCINSIGHT_SOURCE_REVISION": "not-a-sha",
                "VERCEL_GIT_COMMIT_SHA": "  ",
                "GITHUB_SHA": "DEADbeef",
            }
        )
        == "deadbeef"
    )
    assert resolve_source_revision({}) == "unknown"

    _clear_revision_env(monkeypatch)
    assert resolve_source_revision() == "unknown"

    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "CAFEBABE")
    assert resolve_source_revision() == "cafebabe"


def test_root_endpoint_reports_dynamic_source_revision_and_contract_version(monkeypatch):
    assert app.version != "1.0.0"

    _clear_revision_env(monkeypatch)
    resp_unknown = _request("GET", "/")
    assert resp_unknown.status_code == 200
    assert resp_unknown.json() == {
        "message": "GRCInsight Python Agent Service",
        "version": "unknown",
        "source_revision": "unknown",
        "report_contract_version": 7,
        "status": "running",
    }

    monkeypatch.setenv("GRCINSIGHT_SOURCE_REVISION", "  ABCDEF1234567  ")
    resp_set = _request("GET", "/")
    assert resp_set.status_code == 200
    data = resp_set.json()
    assert data == {
        "message": "GRCInsight Python Agent Service",
        "version": "abcdef1234567",
        "source_revision": "abcdef1234567",
        "report_contract_version": 7,
        "status": "running",
    }
    assert data["version"] != "1.0.0"
    assert type(data["report_contract_version"]) is int


def test_health_model_and_endpoint_report_provenance(monkeypatch):
    _clear_revision_env(monkeypatch)
    default_health = HealthStatus(status="healthy", timestamp=datetime.now(timezone.utc))
    assert default_health.version == "unknown"
    assert default_health.source_revision == "unknown"
    assert default_health.report_contract_version == 7
    assert type(default_health.report_contract_version) is int

    monkeypatch.setenv("GITHUB_SHA", "0123456789ABCDEF")
    env_health = HealthStatus(status="healthy", timestamp=datetime.now(timezone.utc))
    assert env_health.version == "0123456789abcdef"
    assert env_health.source_revision == "0123456789abcdef"
    assert env_health.report_contract_version == 7

    from api.routes import health as health_route

    class FakeGRCModelService:
        def __init__(self):
            class Model:
                provider_id = "openrouter"
                model_id = "example/model"

            self.model = Model()

    monkeypatch.setattr(health_route, "GRCModelService", FakeGRCModelService)

    resp = _request("GET", "/api/v1/health")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["version"] == "0123456789abcdef"
    assert payload["source_revision"] == "0123456789abcdef"
    assert payload["version"] != "1.0.0"
    assert payload["report_contract_version"] == 7
    assert type(payload["report_contract_version"]) is int


def test_serialize_report_data_stamps_schema_version_and_source_revision():
    cli = _load_cli_module()
    completed = WorkflowResponse(
        status="completed",
        report=Report(
            title="GRC Intelligence Report - 2026-12-16",
            content="## Executive Summary\nTest.",
            generated_at=datetime(2026, 12, 16, 13, 0, 0, tzinfo=timezone.utc),
        ),
        metadata=ReportMetadata(article_count=1, grc_article_count=1, analysis_mode="model"),
    )

    payload = cli.serialize_report_data(
        "report-123-1",
        completed,
        env={"GITHUB_SHA": "  AABBCCDDEE112233  "},
    )
    assert type(payload["schema_version"]) is int
    assert payload["schema_version"] == 1
    assert payload["source_revision"] == "aabbccddee112233"
    assert payload["id"] == "report-123-1"
    assert payload["status"] == "completed"

    failed = WorkflowResponse(
        status="failed",
        error=APIError(code="RSS_FETCH_FAILED", message="Fetch failed"),
    )
    failed_payload = cli.serialize_report_data(
        "report-123-2",
        failed,
        env={"GRCINSIGHT_SOURCE_REVISION": "invalid-semver-1.0.0"},
    )
    assert type(failed_payload["schema_version"]) is int
    assert failed_payload["schema_version"] == 1
    assert failed_payload["source_revision"] == "unknown"


def test_cli_main_writes_schema_version_and_source_revision_from_env(tmp_path, monkeypatch):
    cli = _load_cli_module()

    async def fake_workflow(_feed_url, _config, model_deadline=None):
        return WorkflowResponse(
            status="completed",
            report=Report(
                title="GRC Intelligence Report - 2026-12-16",
                content="## Executive Summary\nTest.",
                generated_at=datetime(2026, 12, 16, 13, 0, 0, tzinfo=timezone.utc),
            ),
            metadata=ReportMetadata(article_count=1, grc_article_count=1, analysis_mode="model"),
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
            "report-20261216-1",
            "--output",
            str(output_path),
        ],
        env={"VERCEL_GIT_COMMIT_SHA": "DEADBEEF01234567"},
    )
    assert exit_code == 0
    written = json.loads(output_path.read_text(encoding="utf-8"))
    assert type(written["schema_version"]) is int
    assert written["schema_version"] == 1
    assert written["source_revision"] == "deadbeef01234567"
