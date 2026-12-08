"""Contract conformance and unit tests for 30-day reporting connections."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

import pytest

from core.reporting_connections import (
    ALLOWED_BASES,
    BASIS_PRIORITY,
    CONTRACT_NAME,
    CONTRACT_VERSION,
    EPISTEMIC_DISCLOSURE,
    EPISTEMIC_LABELS,
    EXCLUDE_SAME_SOURCE_URL,
    GENERIC_SECURITY_TERMS,
    MAX_ANCHOR_DOC_COUNT,
    MAX_ANCHOR_DOC_RATIO,
    MAX_CONNECTIONS_PER_ITEM,
    MIN_CORPUS_SIZE_FOR_RATIO,
    MIN_CORROBORATING_TERMS_FOR_SINGLE_TITLE_ANCHOR,
    MIN_DAYS_APART,
    MIN_DISTINCTIVE_ANCHORS_WITHOUT_TITLE_BOTH,
    SCHEMA_VERSION,
    STOPWORDS,
    WINDOW_DAYS,
    ConnectionItem,
    evaluate_connection,
    extract_profile,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPO_ROOT / "contracts" / "reporting-connections-v1.json"
VERIFIER_PATH = REPO_ROOT / "contracts" / "reporting-connections-verifier-v1.py"
CONTRACT = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


def _item_from_vector(payload: dict) -> ConnectionItem:
    return ConnectionItem(
        url=payload["url"],
        title=payload["title"],
        summary=payload.get("summary", ""),
        published_at=payload.get("published_at"),
        issue_date=payload.get("issue_date"),
        cves=tuple(payload.get("cves", ())),
        referenced_urls=tuple(payload.get("referenced_urls", ())),
    )


def test_contract_parameters_and_lexicons_match_reporting_connections_v1() -> None:
    assert SCHEMA_VERSION == CONTRACT["schema_version"]
    assert CONTRACT_NAME == CONTRACT["contract"]
    assert CONTRACT_VERSION == CONTRACT["version"]

    params = CONTRACT["parameters"]
    assert WINDOW_DAYS == params["window_days"]
    assert MIN_DAYS_APART == params["min_days_apart"]
    assert EXCLUDE_SAME_SOURCE_URL is params["exclude_same_source_url"]
    assert MAX_CONNECTIONS_PER_ITEM == params["max_connections_per_item"]
    assert MAX_ANCHOR_DOC_COUNT == params["max_anchor_doc_count"]
    assert MAX_ANCHOR_DOC_RATIO == params["max_anchor_doc_ratio"]
    assert MIN_CORPUS_SIZE_FOR_RATIO == params["min_corpus_size_for_ratio"]
    assert (
        MIN_CORROBORATING_TERMS_FOR_SINGLE_TITLE_ANCHOR
        == params["min_corroborating_terms_for_single_title_anchor"]
    )
    assert (
        MIN_DISTINCTIVE_ANCHORS_WITHOUT_TITLE_BOTH
        == params["min_distinctive_anchors_without_title_both"]
    )
    assert list(ALLOWED_BASES) == params["allowed_bases"]
    assert list(BASIS_PRIORITY) == params["basis_priority"]
    assert dict(EPISTEMIC_LABELS) == params["epistemic_labels"]
    assert EPISTEMIC_DISCLOSURE == params["epistemic_disclosure"]

    norm = CONTRACT["normalization_and_tokenization"]
    assert STOPWORDS == frozenset(norm["stopwords"])
    assert GENERIC_SECURITY_TERMS == frozenset(norm["generic_security_terms"])


@pytest.mark.parametrize(
    "vector",
    CONTRACT["test_vectors"]["connected"],
    ids=lambda item: item["name"],
)
def test_contract_connected_vectors(vector: dict) -> None:
    source = _item_from_vector(vector["source"])
    target = _item_from_vector(vector["target"])
    stats = vector.get("corpus_stats") or {}

    result = evaluate_connection(
        source,
        target,
        corpus_size=int(stats.get("corpus_size", 0)),
        anchor_doc_counts=stats.get("anchor_doc_counts"),
    )

    expected = vector["expected"]
    assert result.connected is True, result
    assert result.basis == expected["basis"]
    assert result.epistemic_label == EPISTEMIC_LABELS[expected["basis"]]
    assert result.days_apart == expected["days_apart"]
    assert list(result.shared_terms) == expected["shared_terms"]
    for term in expected.get("required_corroborating_terms", ()):
        assert term in result.corroborating_terms


@pytest.mark.parametrize(
    "vector",
    CONTRACT["test_vectors"]["abstained"],
    ids=lambda item: item["name"],
)
def test_contract_abstained_vectors(vector: dict) -> None:
    source = _item_from_vector(vector["source"])
    target = _item_from_vector(vector["target"])
    stats = vector.get("corpus_stats") or {}

    result = evaluate_connection(
        source,
        target,
        corpus_size=int(stats.get("corpus_size", 0)),
        anchor_doc_counts=stats.get("anchor_doc_counts"),
    )

    expected = vector["expected"]
    assert result.connected is False
    assert result.reason == expected["reason"]


def test_exact_30_day_timestamp_cutoff_excludes_one_second_over_window() -> None:
    source = ConnectionItem(
        url="https://example.com/security/followup",
        title="Follow-up exploitation of CVE-2026-77001",
        summary="Continued exploitation observed.",
        published_at=datetime(2026, 12, 6, 12, 0, 1, tzinfo=timezone.utc),
    )
    target = ConnectionItem(
        url="https://news.example.org/2026/11/initial",
        title="Initial disclosure of CVE-2026-77001",
        summary="Vendor advisory published.",
        published_at=datetime(2026, 11, 6, 12, 0, 0, tzinfo=timezone.utc),
    )
    result = evaluate_connection(source, target)
    assert result.connected is False
    assert result.reason == "outside_30d_window"


def test_dotted_brand_excludes_pure_versions_and_standard_file_suffixes() -> None:
    profile = extract_profile(
        ConnectionItem(
            url="https://example.com/security/release",
            title="GL.iNet patches version 4.6.2 and index.html handler",
            summary="Update 4.6.2 resolves issues in config.json and Idunno.AntiCsrf.",
        )
    )
    assert "glinet" in profile.title_anchors
    assert profile.title_anchors["glinet"] == "GL.iNet"
    assert "4.6.2" not in profile.all_anchors
    assert "462" not in profile.all_anchors
    assert "index.html" not in profile.all_anchors
    assert "indexhtml" not in profile.all_anchors
    assert "config.json" not in profile.all_anchors
    assert "idunnoanticsrf" in profile.all_anchors


def test_basis_priority_prefers_same_cve_over_citation_and_inferred() -> None:
    source = ConnectionItem(
        url="https://example.com/security/followup",
        title="GL.iNet router advisory for CVE-2026-55001",
        summary="GL.iNet confirms reverse shells on routers linked to CVE-2026-55001.",
        published_at=datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc),
        referenced_urls=("https://news.example.org/2026/12/initial",),
    )
    target = ConnectionItem(
        url="https://news.example.org/2026/12/initial",
        title="GL.iNet router flaw tracked as CVE-2026-55001",
        summary="Initial coverage of GL.iNet router flaw.",
        published_at=datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc),
    )
    result = evaluate_connection(source, target)
    assert result.connected is True
    assert result.basis == "same_cve"
    assert result.shared_terms == ("CVE-2026-55001",)


def test_reporting_connections_verifier_accepts_byte_identical_contract(tmp_path: Path) -> None:
    copy_path = tmp_path / "canonical.json"
    copy_path.write_bytes(CONTRACT_PATH.read_bytes())
    result = subprocess.run(
        [
            sys.executable,
            str(VERIFIER_PATH),
            "compare",
            "--artifact",
            "contract",
            "--local-artifact",
            str(CONTRACT_PATH),
            "--canonical-artifact",
            str(copy_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "Contract verified" in result.stdout
