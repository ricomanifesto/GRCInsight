"""Canonical source provenance and integer schema/contract versions."""

from __future__ import annotations

from collections.abc import Mapping
import os
import re

from core.article_evidence import EXTRACTION_VERSION
from core.report_evidence import REPORT_CONTRACT_VERSION

REPORT_DATA_SCHEMA_VERSION: int = 1
EVIDENCE_MANIFEST_SCHEMA_VERSION: int = 3
SOURCE_REVISION_ENV_VARS: tuple[str, ...] = (
    "GRCINSIGHT_SOURCE_REVISION",
    "VERCEL_GIT_COMMIT_SHA",
    "GITHUB_SHA",
)
UNKNOWN_SOURCE_REVISION: str = "unknown"
_SOURCE_REVISION_RE = re.compile(r"\A[0-9a-f]{7,40}\Z")

__all__ = [
    "EVIDENCE_MANIFEST_SCHEMA_VERSION",
    "EXTRACTION_VERSION",
    "REPORT_CONTRACT_VERSION",
    "REPORT_DATA_SCHEMA_VERSION",
    "SOURCE_REVISION_ENV_VARS",
    "UNKNOWN_SOURCE_REVISION",
    "resolve_source_revision",
]


def resolve_source_revision(env: Mapping[str, str] | None = None) -> str:
    """Resolve a validated lowercase Git SHA from deployment environment variables."""
    source_env = os.environ if env is None else env
    for env_var in SOURCE_REVISION_ENV_VARS:
        raw = source_env.get(env_var)
        if raw is None:
            continue
        candidate = raw.strip().lower()
        if _SOURCE_REVISION_RE.fullmatch(candidate):
            return candidate
    return UNKNOWN_SOURCE_REVISION
