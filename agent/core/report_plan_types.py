"""Immutable report plan records and their lossless stored representation.

Only the plan validator should construct these records from untyped data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any


@dataclass(frozen=True)
class RegulatoryRow:
    source_id: int
    change: str
    jurisdiction: str
    evidence_excerpt: str


@dataclass(frozen=True)
class Finding:
    """One control finding.

    Versions before 4 carry only the catalog selection, and headline and
    significance arrive in version 6. A field is empty before the contract that
    introduced it; validation guarantees it is nonempty from then on.
    """

    control_id: str
    priority: str
    source_ids: tuple[int, ...]
    focus: str = ""
    evidence_excerpt: str = ""
    evidence_origin: str = ""
    headline: str = ""
    significance: str = ""


@dataclass(frozen=True)
class IndustryImpact:
    sector_id: str
    source_ids: tuple[int, ...]


@dataclass(frozen=True)
class Paragraph:
    text: str
    source_ids: tuple[int, ...]


@dataclass(frozen=True)
class ExecutiveBrief:
    """Version 5 names a decision frame and lead sources; version 6 has paragraphs."""

    decision_frame: str = ""
    source_ids: tuple[int, ...] = ()
    paragraphs: tuple[Paragraph, ...] = ()


@dataclass(frozen=True)
class ReportPlan:
    """A report plan validated against its sources.

    Build one only with ``parse_report_plan`` (model output) or ``load_report_plan``
    (a stored plan). Rendering and verification accept this type and never
    revalidate it. ``as_json`` returns the stored form unchanged, key order included.
    """

    contract_version: int
    regulatory_changes: tuple[RegulatoryRow, ...]
    control_implications: tuple[Finding, ...]
    industry_impacts: tuple[IndustryImpact, ...]
    executive_brief: ExecutiveBrief | None
    stored: str = field(repr=False, compare=False)

    def as_json(self) -> dict[str, Any]:
        return json.loads(self.stored)


def from_validated_plan(plan: dict[str, Any], contract_version: int) -> ReportPlan:
    """Freeze validated selections and preserve the original key order for publication."""
    brief = plan.get("executive_brief")
    return ReportPlan(
        contract_version=contract_version,
        regulatory_changes=tuple(
            RegulatoryRow(
                source_id=row["source_id"],
                change=row["change"],
                jurisdiction=row["jurisdiction"],
                evidence_excerpt=row["evidence_excerpt"],
            )
            for row in plan["regulatory_changes"]
        ),
        control_implications=tuple(
            Finding(
                control_id=row["control_id"],
                priority=row["priority"],
                source_ids=tuple(row["source_ids"]),
                focus=row.get("focus", ""),
                evidence_excerpt=row.get("evidence_excerpt", ""),
                evidence_origin=row.get("evidence_origin", ""),
                headline=row.get("headline", ""),
                significance=row.get("significance", ""),
            )
            for row in plan["control_implications"]
        ),
        industry_impacts=tuple(
            IndustryImpact(sector_id=row["sector_id"], source_ids=tuple(row["source_ids"]))
            for row in plan["industry_impacts"]
        ),
        executive_brief=(
            None
            if brief is None
            else ExecutiveBrief(
                decision_frame=brief.get("decision_frame", ""),
                source_ids=tuple(brief.get("source_ids", ())),
                paragraphs=tuple(
                    Paragraph(text=row["text"], source_ids=tuple(row["source_ids"]))
                    for row in brief.get("paragraphs", ())
                ),
            )
        ),
        stored=json.dumps(plan, ensure_ascii=False),
    )
