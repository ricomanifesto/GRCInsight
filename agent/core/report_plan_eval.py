"""Deterministic step-level evaluation for candidate GRC report plans.

Decomposes a candidate report plan JSON payload into ordered, named binary step
checks (``pass``, ``fail``, or ``not_evaluated``) using the same grounding and
admission primitives as ``core.report_plan`` and ``core.report_evidence``.
Keep this module dependency-free and offline.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
import re
from typing import Any, Literal, cast

from core.article_evidence import ORIGINS, article_segments, has_non_headline_text
from core.report_evidence import _contains_complete_phrase, is_regulatory_publisher
from core.report_plan import (
    CONTROLS,
    PRIORITIES,
    ReportPlan,
    _bounded_text,
    _narrative_problem,
    _regulatory_row_problem,
    _source_corpus,
    _unique_fields,
    parse_report_plan,
)

StepCheckState = Literal["pass", "fail", "not_evaluated"]

MAX_CANDIDATE_BYTES = 65536
PREREQUISITE_FAILED_REASON = "Prerequisite json_object_valid failed."

TOP_LEVEL_KEYS = frozenset(
    {
        "regulatory_changes",
        "control_implications",
        "industry_impacts",
        "executive_brief",
    }
)
REGULATORY_ROW_KEYS = frozenset({"source_id", "change", "jurisdiction", "evidence_excerpt"})
CONTROL_ROW_KEYS = frozenset(
    {
        "control_id",
        "priority",
        "source_ids",
        "focus",
        "evidence_excerpt",
        "evidence_origin",
        "headline",
        "significance",
    }
)
PARAGRAPH_KEYS = frozenset({"text", "source_ids"})

STEP_CHECK_IDS: tuple[str, ...] = (
    "json_object_valid",
    "industry_impacts_empty",
    "publishable_evidence_present",
    "regulatory_publisher_and_excerpt_grounded",
    "control_excerpt_verbatim_segment",
    "focus_and_headline_contract",
    "executive_citations_consistent",
    "narrative_grounding_and_boundaries",
    "canonical_parse_accepted",
)


@dataclass(frozen=True)
class PlanStepCheck:
    """One deterministic step check result for a candidate report plan."""

    check_id: str
    state: StepCheckState
    reason: str | None = None


@dataclass(frozen=True)
class ReportPlanEvaluation:
    """Ordered step-level evaluation result for a candidate report plan."""

    passed: bool
    checks: dict[str, PlanStepCheck]
    passed_count: int
    failed_count: int
    not_evaluated_count: int
    failed_check_ids: tuple[str, ...]


def _reject_json_constant(_token: str) -> Any:
    raise ValueError("non-standard JSON numeric constant")


def _is_int_list(value: Any) -> bool:
    return isinstance(value, list) and all(type(item) is int for item in value)


def _as_object_with_keys(value: Any, keys: frozenset[str]) -> dict[str, Any] | None:
    if not isinstance(value, dict) or set(value.keys()) != keys:
        return None
    return cast(dict[str, Any], value)


def _parse_json_object(candidate_text: str) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(candidate_text, str) or not candidate_text.strip():
        return None, "Candidate text must be a non-empty JSON object string."
    if len(candidate_text) > MAX_CANDIDATE_BYTES:
        return None, "Candidate text exceeds the maximum report plan size."
    try:
        raw_value = json.loads(
            candidate_text,
            object_pairs_hook=_unique_fields,
            parse_constant=_reject_json_constant,
        )
    except ValueError as error:
        if "duplicate JSON fields" in str(error):
            return None, "Candidate JSON contains duplicate object keys."
        return None, "Candidate is not a strict JSON object."
    value = _as_object_with_keys(raw_value, TOP_LEVEL_KEYS)
    if value is None:
        return None, "Candidate JSON must contain exactly the four report plan top-level keys."

    regulatory = value["regulatory_changes"]
    if not isinstance(regulatory, list) or len(regulatory) > 12:
        return None, "regulatory_changes must be a list of at most 12 entries."
    for index, raw_row in enumerate(regulatory):
        row = _as_object_with_keys(raw_row, REGULATORY_ROW_KEYS)
        if (
            row is None
            or type(row["source_id"]) is not int
            or not all(
                isinstance(row[key], str) for key in ("change", "jurisdiction", "evidence_excerpt")
            )
        ):
            return None, f"regulatory_changes[{index}] has invalid keys or field types."

    controls = value["control_implications"]
    if not isinstance(controls, list) or len(controls) > 6:
        return None, "control_implications must be a list of at most 6 entries."
    for index, raw_row in enumerate(controls):
        row = _as_object_with_keys(raw_row, CONTROL_ROW_KEYS)
        if (
            row is None
            or not _is_int_list(row["source_ids"])
            or not all(
                isinstance(row[key], str)
                for key in (
                    "control_id",
                    "priority",
                    "focus",
                    "evidence_excerpt",
                    "evidence_origin",
                    "headline",
                    "significance",
                )
            )
        ):
            return None, f"control_implications[{index}] has invalid keys or field types."

    industries = value["industry_impacts"]
    if not isinstance(industries, list) or any(not isinstance(row, dict) for row in industries):
        return None, "industry_impacts must be a list of objects."

    brief = _as_object_with_keys(value["executive_brief"], frozenset({"paragraphs"}))
    if brief is None or not isinstance(brief["paragraphs"], list):
        return None, "executive_brief must be an object containing a paragraphs list."
    for index, raw_paragraph in enumerate(brief["paragraphs"]):
        paragraph = _as_object_with_keys(raw_paragraph, PARAGRAPH_KEYS)
        if (
            paragraph is None
            or not isinstance(paragraph["text"], str)
            or not _is_int_list(paragraph["source_ids"])
        ):
            return None, f"executive_brief.paragraphs[{index}] has invalid keys or field types."

    return value, None


def _starts_with_focus(headline: str, focus: str) -> bool:
    return bool(focus) and (
        headline[:1].casefold() == focus[:1].casefold() and headline[1:].startswith(focus[1:] + " ")
    )


def _check_industry_impacts_empty(plan: dict[str, Any]) -> PlanStepCheck:
    if plan["industry_impacts"]:
        return PlanStepCheck(
            "industry_impacts_empty",
            "fail",
            "industry_impacts must be empty under contract version 6.",
        )
    return PlanStepCheck("industry_impacts_empty", "pass")


def _check_publishable_evidence_present(plan: dict[str, Any]) -> PlanStepCheck:
    if not plan["regulatory_changes"] and not plan["control_implications"]:
        return PlanStepCheck(
            "publishable_evidence_present",
            "fail",
            "Report plan must select at least one regulatory change or control implication.",
        )
    return PlanStepCheck("publishable_evidence_present", "pass")


def _check_regulatory_publisher_and_excerpt_grounded(
    plan: dict[str, Any], sources: list[dict[str, Any]]
) -> PlanStepCheck:
    rows = plan["regulatory_changes"]
    if not rows:
        return PlanStepCheck("regulatory_publisher_and_excerpt_grounded", "pass")
    seen_ids: set[int] = set()
    for index, row in enumerate(rows):
        source_id = row["source_id"]
        if not 1 <= source_id <= len(sources):
            return PlanStepCheck(
                "regulatory_publisher_and_excerpt_grounded",
                "fail",
                f"regulatory_changes[{index}] references an unavailable source.",
            )
        if source_id in seen_ids:
            return PlanStepCheck(
                "regulatory_publisher_and_excerpt_grounded",
                "fail",
                f"regulatory_changes[{index}] repeats a regulatory source.",
            )
        seen_ids.add(source_id)
        for field_name, maximum in (
            ("change", 400),
            ("jurisdiction", 120),
            ("evidence_excerpt", 1600),
        ):
            value = row[field_name]
            if (
                not value.strip()
                or value != value.strip()
                or len(value) > maximum
                or any(character in value for character in "\r\n|")
            ):
                return PlanStepCheck(
                    "regulatory_publisher_and_excerpt_grounded",
                    "fail",
                    (
                        f"regulatory_changes[{index}].{field_name} "
                        "must be a bounded single-line table cell."
                    ),
                )
        source = sources[source_id - 1]
        if not is_regulatory_publisher(str(source.get("url", ""))):
            return PlanStepCheck(
                "regulatory_publisher_and_excerpt_grounded",
                "fail",
                (
                    f"regulatory_changes[{index}] source_id={source_id} "
                    "is not a primary regulatory publisher."
                ),
            )
        problem = _regulatory_row_problem(row, sources)
        if problem is not None:
            return PlanStepCheck(
                "regulatory_publisher_and_excerpt_grounded",
                "fail",
                f"regulatory_changes[{index}] source_id={source_id}: {problem}",
            )
    return PlanStepCheck("regulatory_publisher_and_excerpt_grounded", "pass")


def _check_control_excerpt_verbatim_segment(
    plan: dict[str, Any], sources: list[dict[str, Any]]
) -> PlanStepCheck:
    rows = plan["control_implications"]
    if not rows:
        return PlanStepCheck("control_excerpt_verbatim_segment", "pass")
    seen_ids: set[int] = set()
    for index, row in enumerate(rows):
        if row["control_id"] not in CONTROLS:
            return PlanStepCheck(
                "control_excerpt_verbatim_segment",
                "fail",
                f"control_implications[{index}] uses an unsupported control_id.",
            )
        if row["priority"] not in PRIORITIES:
            return PlanStepCheck(
                "control_excerpt_verbatim_segment",
                "fail",
                f"control_implications[{index}] uses an unsupported priority.",
            )
        source_ids = row["source_ids"]
        if len(source_ids) != 1 or not 1 <= source_ids[0] <= len(sources):
            return PlanStepCheck(
                "control_excerpt_verbatim_segment",
                "fail",
                f"control_implications[{index}] must cite exactly one supplied source_id.",
            )
        source_id = source_ids[0]
        if source_id in seen_ids:
            return PlanStepCheck(
                "control_excerpt_verbatim_segment",
                "fail",
                f"control_implications[{index}] repeats a control finding source_id.",
            )
        seen_ids.add(source_id)
        origin = row["evidence_origin"]
        if origin not in ORIGINS:
            return PlanStepCheck(
                "control_excerpt_verbatim_segment",
                "fail",
                (
                    f"control_implications[{index}] source_id={source_id} "
                    "uses an unsupported evidence_origin."
                ),
            )
        source = sources[source_id - 1]
        segments = article_segments(source)
        if origin not in segments:
            return PlanStepCheck(
                "control_excerpt_verbatim_segment",
                "fail",
                (
                    f"control_implications[{index}] source_id={source_id} "
                    f"evidence_origin={origin} is not retained."
                ),
            )
        excerpt = row["evidence_excerpt"]
        if (
            not 40 <= len(excerpt) <= 700
            or excerpt != excerpt.strip()
            or any(character in excerpt for character in "\r\n")
        ):
            return PlanStepCheck(
                "control_excerpt_verbatim_segment",
                "fail",
                (
                    f"control_implications[{index}] source_id={source_id} evidence_excerpt "
                    "must be a single stripped line of 40 to 700 characters."
                ),
            )
        segment = segments[origin]
        if excerpt not in segment or not _contains_complete_phrase(segment, excerpt):
            return PlanStepCheck(
                "control_excerpt_verbatim_segment",
                "fail",
                (
                    f"control_implications[{index}] source_id={source_id} "
                    f"evidence_origin={origin}: evidence_excerpt is not a verbatim "
                    "contiguous segment passage."
                ),
            )
        if not has_non_headline_text(excerpt, str(source.get("title", ""))):
            return PlanStepCheck(
                "control_excerpt_verbatim_segment",
                "fail",
                (
                    f"control_implications[{index}] source_id={source_id} "
                    f"evidence_origin={origin}: evidence_excerpt lacks non-headline detail."
                ),
            )
    return PlanStepCheck("control_excerpt_verbatim_segment", "pass")


def _check_focus_and_headline_contract(plan: dict[str, Any]) -> PlanStepCheck:
    rows = plan["control_implications"]
    if not rows:
        return PlanStepCheck("focus_and_headline_contract", "pass")
    for index, row in enumerate(rows):
        focus = row["focus"]
        excerpt = row["evidence_excerpt"]
        headline = row["headline"]
        if (
            not 3 <= len(focus) <= 80
            or focus != focus.strip()
            or any(character in focus for character in "\r\n")
            or len(focus.split()) > 8
        ):
            return PlanStepCheck(
                "focus_and_headline_contract",
                "fail",
                (
                    f"control_implications[{index}].focus must be a single stripped phrase "
                    "of 3 to 80 characters and at most 8 words."
                ),
            )
        if len(focus) >= len(excerpt):
            return PlanStepCheck(
                "focus_and_headline_contract",
                "fail",
                f"control_implications[{index}].focus must be shorter than evidence_excerpt.",
            )
        if focus not in excerpt or not _contains_complete_phrase(excerpt, focus):
            return PlanStepCheck(
                "focus_and_headline_contract",
                "fail",
                (
                    f"control_implications[{index}].focus must appear as a verbatim "
                    "complete phrase in evidence_excerpt."
                ),
            )
        problem = _bounded_text(headline, (4, 16), 110)
        if problem is not None:
            return PlanStepCheck(
                "focus_and_headline_contract",
                "fail",
                f"control_implications[{index}].headline {problem}.",
            )
        if headline[-1] in ".!?;:,":
            return PlanStepCheck(
                "focus_and_headline_contract",
                "fail",
                f"control_implications[{index}].headline must not end with punctuation.",
            )
        if not _starts_with_focus(headline, focus):
            return PlanStepCheck(
                "focus_and_headline_contract",
                "fail",
                f"control_implications[{index}].headline must begin with focus followed by a space.",
            )
    return PlanStepCheck("focus_and_headline_contract", "pass")


def _check_executive_citations_consistent(
    plan: dict[str, Any], sources: list[dict[str, Any]]
) -> PlanStepCheck:
    paragraphs = plan["executive_brief"]["paragraphs"]
    if not 1 <= len(paragraphs) <= 2:
        return PlanStepCheck(
            "executive_citations_consistent",
            "fail",
            "executive_brief.paragraphs must contain 1 or 2 paragraphs.",
        )
    covered = {
        row["source_ids"][0]
        for row in plan["control_implications"]
        if len(row["source_ids"]) == 1 and 1 <= row["source_ids"][0] <= len(sources)
    }
    covered.update(
        row["source_id"]
        for row in plan["regulatory_changes"]
        if 1 <= row["source_id"] <= len(sources)
    )
    seen_texts: set[str] = set()
    for index, paragraph in enumerate(paragraphs):
        source_ids = paragraph["source_ids"]
        if (
            not 1 <= len(source_ids) <= 6
            or len(source_ids) != len(set(source_ids))
            or any(not 1 <= item <= len(sources) for item in source_ids)
        ):
            return PlanStepCheck(
                "executive_citations_consistent",
                "fail",
                (
                    f"executive_brief.paragraphs[{index}].source_ids must be "
                    "1 to 6 unique supplied source IDs."
                ),
            )
        if not set(source_ids) <= covered:
            return PlanStepCheck(
                "executive_citations_consistent",
                "fail",
                (
                    f"executive_brief.paragraphs[{index}] cites a source without "
                    "a selected finding or regulatory change."
                ),
            )
        text = paragraph["text"]
        problem = _bounded_text(text, (25, 120), 900)
        if problem is not None:
            return PlanStepCheck(
                "executive_citations_consistent",
                "fail",
                f"executive_brief.paragraphs[{index}].text {problem}.",
            )
        if not text.endswith("."):
            return PlanStepCheck(
                "executive_citations_consistent",
                "fail",
                f"executive_brief.paragraphs[{index}].text must end with a period.",
            )
        if text in seen_texts:
            return PlanStepCheck(
                "executive_citations_consistent",
                "fail",
                f"executive_brief.paragraphs[{index}].text duplicates an earlier paragraph.",
            )
        seen_texts.add(text)
    return PlanStepCheck("executive_citations_consistent", "pass")


def _check_narrative_grounding_and_boundaries(
    plan: dict[str, Any], sources: list[dict[str, Any]]
) -> PlanStepCheck:
    excerpts = [row["evidence_excerpt"] for row in plan["control_implications"]]
    excerpts += [row["evidence_excerpt"] for row in plan["regulatory_changes"]]
    for index, paragraph in enumerate(plan["executive_brief"]["paragraphs"]):
        valid_ids = [item for item in paragraph["source_ids"] if 1 <= item <= len(sources)]
        corpus = _source_corpus(sources, valid_ids)
        problem = _narrative_problem(paragraph["text"], corpus, excerpts)
        if problem is not None:
            return PlanStepCheck(
                "narrative_grounding_and_boundaries",
                "fail",
                f"executive_brief.paragraphs[{index}]: {problem}.",
            )
    for index, row in enumerate(plan["control_implications"]):
        valid_ids = [item for item in row["source_ids"] if 1 <= item <= len(sources)]
        corpus = _source_corpus(sources, valid_ids)
        focus = row["focus"]
        excerpt = row["evidence_excerpt"]
        headline = row["headline"]
        focus_verified = (
            3 <= len(focus) <= 80
            and len(focus) < len(excerpt)
            and focus in excerpt
            and _contains_complete_phrase(excerpt, focus)
            and _contains_complete_phrase(corpus, focus)
            and _starts_with_focus(headline, focus)
        )
        if focus_verified:
            problem = _narrative_problem(headline[len(focus) :], corpus, [], verified_prefix=focus)
        else:
            problem = _narrative_problem(headline, corpus, [])
        if problem is not None:
            return PlanStepCheck(
                "narrative_grounding_and_boundaries",
                "fail",
                f"control_implications[{index}].headline: {problem}.",
            )
        significance = row["significance"]
        problem = _narrative_problem(significance, corpus, excerpts)
        if problem is not None:
            return PlanStepCheck(
                "narrative_grounding_and_boundaries",
                "fail",
                f"control_implications[{index}].significance: {problem}.",
            )
        bounds_problem = _bounded_text(significance, (15, 70), 480)
        if bounds_problem is not None:
            return PlanStepCheck(
                "narrative_grounding_and_boundaries",
                "fail",
                f"control_implications[{index}].significance {bounds_problem}.",
            )
        if not significance.endswith(".") or len(re.split(r"(?<=[.!?])\s+", significance)) > 3:
            return PlanStepCheck(
                "narrative_grounding_and_boundaries",
                "fail",
                (
                    f"control_implications[{index}].significance "
                    "must be one to three complete sentences."
                ),
            )
    return PlanStepCheck("narrative_grounding_and_boundaries", "pass")


def _check_canonical_parse_accepted(
    candidate_text: str, sources: list[dict[str, Any]]
) -> PlanStepCheck:
    try:
        plan = parse_report_plan(candidate_text, sources)
    except ValueError as error:
        return PlanStepCheck(
            "canonical_parse_accepted",
            "fail",
            f"parse_report_plan rejected candidate: {str(error)[:240]}",
        )
    except Exception:
        return PlanStepCheck(
            "canonical_parse_accepted",
            "fail",
            "parse_report_plan raised an unexpected error.",
        )
    if not isinstance(plan, ReportPlan):
        return PlanStepCheck(
            "canonical_parse_accepted",
            "fail",
            "parse_report_plan did not return a ReportPlan.",
        )
    return PlanStepCheck("canonical_parse_accepted", "pass")


def _build_evaluation(checks: dict[str, PlanStepCheck]) -> ReportPlanEvaluation:
    ordered = {check_id: checks[check_id] for check_id in STEP_CHECK_IDS}
    passed_count = sum(1 for check in ordered.values() if check.state == "pass")
    failed_check_ids = tuple(
        check_id for check_id, check in ordered.items() if check.state == "fail"
    )
    not_evaluated_count = sum(1 for check in ordered.values() if check.state == "not_evaluated")
    return ReportPlanEvaluation(
        passed=not failed_check_ids and not_evaluated_count == 0,
        checks=ordered,
        passed_count=passed_count,
        failed_count=len(failed_check_ids),
        not_evaluated_count=not_evaluated_count,
        failed_check_ids=failed_check_ids,
    )


def evaluate_report_plan_candidate(
    candidate_text: str, sources: list[dict[str, Any]]
) -> ReportPlanEvaluation:
    """Evaluate a candidate report plan across ordered binary step checks."""
    if not isinstance(sources, list) or not 1 <= len(sources) <= 12:
        raise ValueError("sources must contain 1 to 12 retained source records")

    parsed, parse_error = _parse_json_object(candidate_text)
    if parsed is None:
        checks: dict[str, PlanStepCheck] = {
            "json_object_valid": PlanStepCheck("json_object_valid", "fail", parse_error),
        }
        for check_id in STEP_CHECK_IDS[1:]:
            checks[check_id] = PlanStepCheck(check_id, "not_evaluated", PREREQUISITE_FAILED_REASON)
        return _build_evaluation(checks)

    step_results = (
        PlanStepCheck("json_object_valid", "pass"),
        _check_industry_impacts_empty(parsed),
        _check_publishable_evidence_present(parsed),
        _check_regulatory_publisher_and_excerpt_grounded(parsed, sources),
        _check_control_excerpt_verbatim_segment(parsed, sources),
        _check_focus_and_headline_contract(parsed),
        _check_executive_citations_consistent(parsed, sources),
        _check_narrative_grounding_and_boundaries(parsed, sources),
        _check_canonical_parse_accepted(candidate_text, sources),
    )
    return _build_evaluation({check.check_id: check for check in step_results})


def run_report_plan_regression_suite(cases: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Run step-level evaluation over a frozen regression corpus of candidate plans."""
    results: list[dict[str, Any]] = []
    matched_cases = 0
    for case in cases:
        case_id = str(case["case_id"])
        sources = list(case["sources"])
        if "candidate_text" in case and case["candidate_text"] is not None:
            candidate_text = str(case["candidate_text"])
        elif "candidate_plan" in case:
            candidate_text = json.dumps(case["candidate_plan"], ensure_ascii=False)
        else:
            raise ValueError(
                f"Regression case {case_id!r} must supply candidate_text or candidate_plan"
            )

        evaluation = evaluate_report_plan_candidate(candidate_text, sources)
        expected_passed = bool(case["expected_passed"])
        expected_failed = tuple(str(item) for item in case["expected_failed_check_ids"])
        actual_not_evaluated = tuple(
            check_id
            for check_id, check in evaluation.checks.items()
            if check.state == "not_evaluated"
        )
        expected_not_evaluated = (
            tuple(str(item) for item in case["expected_not_evaluated_check_ids"])
            if "expected_not_evaluated_check_ids" in case
            else None
        )
        not_evaluated_ok = (
            expected_not_evaluated is None or actual_not_evaluated == expected_not_evaluated
        )
        matched = (
            evaluation.passed is expected_passed
            and evaluation.failed_check_ids == expected_failed
            and not_evaluated_ok
        )
        if matched:
            matched_cases += 1
        results.append(
            {
                "case_id": case_id,
                "matched": matched,
                "expected_passed": expected_passed,
                "actual_passed": evaluation.passed,
                "expected_failed_check_ids": list(expected_failed),
                "actual_failed_check_ids": list(evaluation.failed_check_ids),
                "expected_not_evaluated_check_ids": (
                    list(expected_not_evaluated) if expected_not_evaluated is not None else None
                ),
                "actual_not_evaluated_check_ids": list(actual_not_evaluated),
                "passed_count": evaluation.passed_count,
                "failed_count": evaluation.failed_count,
                "not_evaluated_count": evaluation.not_evaluated_count,
                "checks": {
                    check_id: {"state": check.state, "reason": check.reason}
                    for check_id, check in evaluation.checks.items()
                },
            }
        )

    total_cases = len(cases)
    return {
        "total_cases": total_cases,
        "matched_cases": matched_cases,
        "mismatched_cases": total_cases - matched_cases,
        "all_matched": matched_cases == total_cases,
        "results": results,
    }
