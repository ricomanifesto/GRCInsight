"""Conformance tests for public artifact boundaries, epistemic surfaces, and verifier CLI."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_static_artifact  # noqa: E402
import public_site  # noqa: E402

CONTRACT_PATH = REPO_ROOT / "contracts" / "portfolio-primitives-v3.json"
VERIFIER_PATH = REPO_ROOT / "contracts" / "portfolio-primitives-verifier-v3.py"
CONTRACT = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
EXPECTED_CONTRACT_SHA256 = (
    "d41487de26edf54712dddf1575e03cf65fb28c267b929c9c84c888ae35ed7947"
)
EXPECTED_VERIFIER_SHA256 = (
    "79dd8205da683d40a519032fa943cac68fa3689a5f3c6e79c2e2f9b3fe7ba805"
)


@pytest.mark.parametrize(
    "case",
    CONTRACT["public_artifact_boundary"]["path_cases"],
    ids=lambda item: f"{item['category']}:{item['path']}",
)
def test_public_artifact_boundary_path_cases(case: dict[str, Any]) -> None:
    if case["allowed"]:
        build_static_artifact.check_public_path(case["path"])
    else:
        with pytest.raises(build_static_artifact.StaticArtifactError):
            build_static_artifact.check_public_path(case["path"])


def test_grcinsight_epistemic_surface_contracts_on_committed_site() -> None:
    assert CONTRACT["epistemic_surface_contracts"]["GRCInsight"] == [
        "GRC.ExecutiveSummary.v1",
        "GRC.ReviewMap.v1",
        "GRC.FindingEvidence.v1",
        "GRC.ClosingProvenance.v1",
    ]
    html = (REPO_ROOT / "site" / "index.html").read_text(encoding="utf-8")

    summary_match = re.search(
        r'<section[^>]*class="[^"]*\bexecutive-summary\b[^"]*"[^>]*>', html
    )
    review_map_match = re.search(
        r'<h2>Findings at a glance</h2>[\s\S]*?<nav[^>]*class="[^"]*\breview-map\b[^"]*"',
        html,
    )
    evidence_match = re.search(
        r'<section[^>]*class="[^"]*\bevidence-section\b[^"]*"[^>]*>', html
    )
    provenance_match = re.search(
        r'<section[^>]*class="[^"]*\breport-provenance\b[^"]*"[^>]*><h2>About this report</h2>',
        html,
    )

    assert summary_match is not None
    assert review_map_match is not None
    assert evidence_match is not None
    assert provenance_match is not None

    # Epistemic ordering: executive summary leads, review map follows, evidence next,
    # and report provenance closes the report.
    assert (
        summary_match.start()
        < review_map_match.start()
        < evidence_match.start()
        < provenance_match.start()
    )

    # Finding evidence and SentryDigest #reporting- handoffs are present.
    assert 'class="finding-evidence"' in html
    assert re.search(
        r'class="digest-handoff"[^>]*href="https://[^"]+#reporting-[0-9a-f]+"', html
    )

    # Closing provenance exposes the machine-readable evidence manifest link.
    provenance_section = html[provenance_match.start() :]
    assert 'href="evidence-manifest.json"' in provenance_section


def test_public_site_rewrite_public_urls() -> None:
    legacy_digest = (
        "https://ricomanifesto.github.io/SentryDigest/archive/2026-12-05/#reporting-abc"
    )
    legacy_grc = "https://ricomanifesto.github.io/GRCInsight/index.html"
    unrelated = "https://example.org/advisory/2026"

    sample = f"Digest: {legacy_digest} | GRC: {legacy_grc} | External: {unrelated}"
    rewritten = public_site.rewrite_public_urls(sample)

    expected_digest = (
        f"{public_site.emitted_origin('SentryDigest')}archive/2026-12-05/#reporting-abc"
    )
    expected_grc = f"{public_site.emitted_origin('GRCInsight')}index.html"

    assert expected_digest in rewritten
    assert expected_grc in rewritten
    assert unrelated in rewritten


def test_portfolio_primitives_verifier_fetch_compare_and_publication_kit(
    tmp_path: Path,
) -> None:
    contract_bytes = CONTRACT_PATH.read_bytes()

    fetched_path = tmp_path / "canonical.json"
    fetch_ok = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "fetch",
            "--artifact",
            "contract",
            "--canonical-url",
            CONTRACT_PATH.resolve().as_uri(),
            "--canonical-output",
            str(fetched_path),
            "--attempts",
            "1",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert fetch_ok.returncode == 0, fetch_ok.stderr
    assert fetched_path.read_bytes() == contract_bytes

    oversized_path = tmp_path / "oversized.json"
    oversized_path.write_bytes(b"x" * 1_000_001)
    fetch_oversized = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "fetch",
            "--artifact",
            "contract",
            "--canonical-url",
            oversized_path.resolve().as_uri(),
            "--canonical-output",
            str(tmp_path / "oversized-out.json"),
            "--attempts",
            "1",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert fetch_oversized.returncode == 2

    fetch_missing = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "fetch",
            "--artifact",
            "contract",
            "--canonical-url",
            "http://127.0.0.1:9/missing",
            "--canonical-output",
            str(tmp_path / "missing.json"),
            "--attempts",
            "1",
            "--timeout-seconds",
            "0.2",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert fetch_missing.returncode == 2

    compare_match = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "compare",
            "--artifact",
            "contract",
            "--local-artifact",
            str(CONTRACT_PATH),
            "--canonical-artifact",
            str(fetched_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert compare_match.returncode == 0, compare_match.stderr

    compare_unavailable = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "compare",
            "--artifact",
            "contract",
            "--local-artifact",
            str(CONTRACT_PATH),
            "--canonical-artifact",
            str(tmp_path / "does-not-exist.json"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert compare_unavailable.returncode == 2

    drifted_path = tmp_path / "drifted.json"
    drifted_path.write_bytes(contract_bytes + b"\n")
    compare_drift = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "compare",
            "--artifact",
            "contract",
            "--local-artifact",
            str(drifted_path),
            "--canonical-artifact",
            str(fetched_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert compare_drift.returncode == 3

    kit_ok = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "verify-publication-kit",
            "--repo-root",
            str(REPO_ROOT),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert kit_ok.returncode == 0, kit_ok.stderr

    # Modifying a shared publication file in a temporary copy triggers exit code 3.
    temp_repo = tmp_path / "repo"
    shutil.copytree(REPO_ROOT / "publication", temp_repo / "publication")
    (temp_repo / "contracts").mkdir(parents=True)
    shutil.copy2(
        CONTRACT_PATH, temp_repo / "contracts" / "portfolio-primitives-v3.json"
    )
    (temp_repo / "publication" / "README.md").write_text("tampered\n", encoding="utf-8")

    kit_drift = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "verify-publication-kit",
            "--repo-root",
            str(temp_repo),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert kit_drift.returncode == 3


def test_portfolio_primitives_contract_and_verifier_digests_are_pinned() -> None:
    assert (
        hashlib.sha256(CONTRACT_PATH.read_bytes()).hexdigest()
        == EXPECTED_CONTRACT_SHA256
    )
    assert (
        hashlib.sha256(VERIFIER_PATH.read_bytes()).hexdigest()
        == EXPECTED_VERIFIER_SHA256
    )


def test_fetch_portfolio_primitives_fallback_modes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import fetch_portfolio_primitives

    contract_bytes = CONTRACT_PATH.read_bytes()
    verifier_bytes = VERIFIER_PATH.read_bytes()
    missing_primary = (tmp_path / "missing-primary.json").resolve().as_uri()
    missing_secondary = (tmp_path / "missing-secondary.json").resolve().as_uri()

    # 1. Primary file:// URL succeeds -> 0
    primary_out = tmp_path / "primary.json"
    code = fetch_portfolio_primitives.fetch_with_fallback(
        artifact="contract",
        canonical_output=primary_out,
        canonical_url=CONTRACT_PATH.resolve().as_uri(),
        secondary_url=missing_secondary,
        rounds=1,
        backoff_seconds=0.0,
        attempts=1,
        timeout_seconds=1.0,
    )
    assert code == 0
    assert primary_out.read_bytes() == contract_bytes

    # A reachable primary must expose drift to the release gate, even with a valid pin.
    changed_primary = tmp_path / "changed-primary.json"
    changed_primary.write_bytes(contract_bytes + b"\n")
    code = fetch_portfolio_primitives.fetch_with_fallback(
        artifact="contract",
        canonical_output=primary_out,
        canonical_url=changed_primary.as_uri(),
        secondary_url=CONTRACT_PATH.as_uri(),
        rounds=1,
        attempts=1,
    )
    assert code == 0
    assert primary_out.read_bytes() == changed_primary.read_bytes()
    compare = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "compare",
            "--artifact",
            "contract",
            "--local-artifact",
            str(CONTRACT_PATH),
            "--canonical-artifact",
            str(primary_out),
        ],
        check=False,
    )
    assert compare.returncode == fetch_portfolio_primitives.DRIFT_EXIT_CODE

    # 2. Unavailable primary + valid secondary file:// URL succeeds -> 0
    secondary_out = tmp_path / "secondary.json"
    code = fetch_portfolio_primitives.fetch_with_fallback(
        artifact="contract",
        canonical_output=secondary_out,
        canonical_url=missing_primary,
        secondary_url=CONTRACT_PATH.resolve().as_uri(),
        rounds=1,
        backoff_seconds=0.0,
        attempts=1,
        timeout_seconds=1.0,
    )
    assert code == 0
    assert secondary_out.read_bytes() == contract_bytes

    # 2b. Unavailable primary + stale secondary file:// URL falls through to pinned copy -> 0
    stale_secondary = tmp_path / "stale-secondary.json"
    stale_secondary.write_bytes(contract_bytes + b"\n")
    stale_out = tmp_path / "stale-out.json"
    capsys.readouterr()
    code = fetch_portfolio_primitives.fetch_with_fallback(
        artifact="contract",
        canonical_output=stale_out,
        canonical_url=missing_primary,
        secondary_url=stale_secondary.resolve().as_uri(),
        pinned_artifact=CONTRACT_PATH,
        rounds=1,
        backoff_seconds=0.0,
        attempts=1,
        timeout_seconds=1.0,
    )
    captured = capsys.readouterr()
    assert code == 0
    assert stale_out.read_bytes() == contract_bytes
    assert "::warning" in captured.err
    stale_advisories = [
        line for line in captured.err.splitlines() if line.startswith("{")
    ]
    assert len(stale_advisories) == 1
    assert (
        json.loads(stale_advisories[0])["code"] == "canonical_primitives_fetch_fallback"
    )

    # 3. Unavailable primary & secondary + intact pinned artifact -> writes pinned bytes and returns 0
    capsys.readouterr()
    pinned_out = tmp_path / "pinned-verifier.py"
    code = fetch_portfolio_primitives.fetch_with_fallback(
        artifact="verifier",
        canonical_output=pinned_out,
        canonical_url=missing_primary,
        secondary_url=missing_secondary,
        pinned_artifact=VERIFIER_PATH,
        rounds=1,
        backoff_seconds=0.0,
        attempts=1,
        timeout_seconds=1.0,
    )
    captured = capsys.readouterr()
    assert code == 0
    assert pinned_out.read_bytes() == verifier_bytes
    assert "::warning" in captured.err
    advisory_lines = [
        line for line in captured.err.splitlines() if line.startswith("{")
    ]
    assert len(advisory_lines) == 1
    advisory = json.loads(advisory_lines[0])
    assert advisory["code"] == "canonical_primitives_fetch_fallback"
    assert advisory["artifact"] == "verifier"
    assert advisory["sha256"] == EXPECTED_VERIFIER_SHA256

    # 4. Unavailable primary & secondary + tampered pinned_artifact -> returns 3 (DRIFT_EXIT_CODE)
    tampered_path = tmp_path / "tampered-contract.json"
    tampered_path.write_bytes(contract_bytes + b"\n")
    tampered_out = tmp_path / "tampered-out.json"
    capsys.readouterr()
    code = fetch_portfolio_primitives.fetch_with_fallback(
        artifact="contract",
        canonical_output=tampered_out,
        canonical_url=missing_primary,
        secondary_url=missing_secondary,
        pinned_artifact=tampered_path,
        rounds=1,
        backoff_seconds=0.0,
        attempts=1,
        timeout_seconds=1.0,
    )
    captured = capsys.readouterr()
    assert code == fetch_portfolio_primitives.DRIFT_EXIT_CODE == 3
    assert "::error" in captured.err
    assert not tampered_out.exists()
