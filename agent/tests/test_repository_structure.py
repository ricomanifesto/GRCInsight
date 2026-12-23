from pathlib import Path
import os
import subprocess
import textwrap
import tomllib

import pytest

from config.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_retired_go_lambda_and_dynamodb_stack_stays_removed():
    retired_paths = (
        "go.mod",
        "go.sum",
        "cmd",
        "internal",
        "Dockerfile",
        "Dockerfile.lambda",
        "agent/Dockerfile.lambda",
        "agent/lambda_main.py",
        "agent/history",
        ".github/workflows/deploy-lambda.yml",
        ".github/workflows/deploy-site.yml",
        ".github/workflows/lambda-report-generation.yml",
        "agent/tests/test_pages_dependencies.py",
        "configs",
        "configs/terraform",
        "deployments",
        "docs/README-Lambda-Deployment.md",
        "docs/report-history.md",
        "scripts/configure_pages_apt.py",
        "scripts/deploy-lambda.sh",
        "scripts/update_lambda_environment.py",
        "scripts/check_lambda_maintenance.py",
        "scripts/check_ecr_retrieval_policy.py",
    )
    for rel_path in retired_paths:
        assert not (REPO_ROOT / rel_path).exists(), rel_path

    project = tomllib.loads((REPO_ROOT / "agent/pyproject.toml").read_text(encoding="utf-8"))
    dependencies = project["project"]["dependencies"]
    for retired_pkg in ("awslambdaric", "boto3", "mangum"):
        assert not any(dep.split("==", 1)[0] == retired_pkg for dep in dependencies), retired_pkg


@pytest.mark.parametrize(
    ("mode", "probability", "timeout", "valid"),
    [
        ("off", "0.95", "4", True),
        ("shadow", "0.5", "10", True),
        ("enabled", "1", "0.1", True),
        ("enabled,LOG_LEVEL=DEBUG", "0.95", "4", False),
        ("off", "nan", "4", False),
        ("off", "0.49", "4", False),
        ("off", "1.01", "4", False),
        ("off", "0.95", "0", False),
        ("off", "0.95", "11", False),
        ("off", "invalid", "4", False),
    ],
)
def test_report_workflow_configuration_is_validated_before_generation(
    mode, probability, timeout, valid
):
    workflow_source = (REPO_ROOT / ".github/workflows/generate-report.yml").read_text()
    validation = workflow_source.split("- name: Validate model runtime configuration", 1)[1]
    script = textwrap.dedent(validation.split("run: |\n", 1)[1].split("\n    #", 1)[0])
    result = subprocess.run(
        ["bash", "-c", script],
        env={
            **os.environ,
            "LLM_MODEL": "openrouter/test/model",
            "OPENROUTER_API_KEY": "dummy-test-key",
            "GRC_RELEVANCE_MODE": mode,
            "GRC_RELEVANCE_MIN_PROBABILITY": probability,
            "GRC_RELEVANCE_TIMEOUT_SECONDS": timeout,
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert (result.returncode == 0) is valid
    assert "dummy-test-key" not in result.stdout + result.stderr


def test_readme_documents_workflow_feed_url_without_retired_configs():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    assert "configs/config.json" not in readme
    assert ".github/workflows/generate-report.yml" in readme
    assert "--feed-url" in readme
    assert "https://sentrydigest.ricomanifesto.com/feed.xml" in readme


def test_readme_and_verification_docs_maintain_modular_structure():
    import re

    readme_path = REPO_ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    assert 6_000 <= len(readme.encode("utf-8")) <= 14_000

    h2s = re.findall(r"^## (.+)$", readme, re.MULTILINE)
    assert h2s == [
        "What the Report Shows",
        "How It Works",
        "Run It Locally",
        "Agentic Evaluations",
        "Checks",
        "Deployment and Publishing",
    ]
    for doc_link in (
        "docs/verification-and-contracts.md",
        "docs/DEVELOPER.md",
        "docs/analysis-text-contract.md",
        "site/README.md",
        "publication/README.md",
    ):
        assert doc_link in readme

    verification_doc = (REPO_ROOT / "docs/verification-and-contracts.md").read_text(
        encoding="utf-8"
    )
    doc_h2s = re.findall(r"^## (.+)$", verification_doc, re.MULTILINE)
    assert doc_h2s == [
        "Jev Relevance Selection and Offline Replay",
        "Report Plan v7 and Grounding Verification",
        "Static Artifact and Publication Admission",
    ]


def test_cors_allowed_origins_defaults_to_production_origin(monkeypatch):
    monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)

    settings = Settings(_env_file=None)  # ty: ignore[unknown-argument]
    assert settings.cors_allowed_origins == ["https://grcinsight.ricomanifesto.com"]
