"""The application-owned report catalog, read from versioned contract files.

Control labels, review questions, decisions, reference controls, priorities,
sectors, finding labels, risk keywords and regulatory publishers are authored once
in ``core/contracts/report-catalog-v7.json``. The provider response schema for
report plans lives in ``core/contracts/report-v7.schema.json``. Historical v6
contract files remain immutable beside them for archived report verification.
Both sit beside the modules that read them, so publication checks need only
``agent/core``. Tests keep the browser renderer's copies of the labels in step
with the catalog.
"""

import json
from pathlib import Path
from typing import Any

CONTRACTS_DIR = Path(__file__).resolve().parent / "contracts"
CATALOG_PATHS: dict[int, Path] = {
    6: CONTRACTS_DIR / "report-catalog-v6.json",
    7: CONTRACTS_DIR / "report-catalog-v7.json",
}
SCHEMA_PATHS: dict[int, Path] = {
    6: CONTRACTS_DIR / "report-v6.schema.json",
    7: CONTRACTS_DIR / "report-v7.schema.json",
}
CATALOG_PATH = CATALOG_PATHS[7]
SCHEMA_PATH = SCHEMA_PATHS[7]


def load_catalog(contract_version: int = 7) -> dict[str, Any]:
    """Load the immutable catalog for a supported contract version."""
    path = CATALOG_PATHS.get(contract_version)
    if path is None:
        raise ValueError(f"unsupported report catalog contract version: {contract_version}")
    return json.loads(path.read_text(encoding="utf-8"))


CATALOG: dict[str, Any] = load_catalog(7)


def report_plan_schema(contract_version: int = 7) -> dict[str, Any]:
    """A fresh copy of the provider schema for report plans."""
    path = SCHEMA_PATHS.get(contract_version)
    if path is None:
        raise ValueError(f"unsupported report plan schema contract version: {contract_version}")
    return json.loads(path.read_text(encoding="utf-8"))
