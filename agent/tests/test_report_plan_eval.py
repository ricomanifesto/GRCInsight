"""Step-level report-plan evaluation and frozen GRC failure-mode regression tests."""

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

import pytest

from core.report_plan_eval import (
    PREREQUISITE_FAILED_REASON,
    STEP_CHECK_IDS,
    PlanStepCheck,
    ReportPlanEvaluation,
    evaluate_report_plan_candidate,
    run_report_plan_regression_suite,
)

CORPUS_PATH = Path(__file__).parent / "fixtures" / "report_plan_eval" / "golden_traces.json"
CORPUS: dict[str, Any] = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
CASES: list[dict[str, Any]] = CORPUS["cases"]
CASES_BY_ID: dict[str, dict[str, Any]] = {case["case_id"]: case for case in CASES}


def _candidate_text(case: dict[str, Any]) -> str:
    if "candidate_text" in case and case["candidate_text"] is not None:
        return str(case["candidate_text"])
    return json.dumps(case["candidate_plan"], ensure_ascii=False)


def test_golden_trace_regression_suite_matches_all_expected_outcomes():
    assert len(CASES) >= 11
    summary = run_report_plan_regression_suite(CASES)
    assert summary["total_cases"] == len(CASES)
    assert summary["matched_cases"] == len(CASES)
    assert summary["mismatched_cases"] == 0
    assert summary["all_matched"] is True


@pytest.mark.parametrize("case", CASES, ids=[case["case_id"] for case in CASES])
def test_each_golden_trace_case_produces_expected_step_outcomes(case):
    evaluation = evaluate_report_plan_candidate(_candidate_text(case), case["sources"])
    assert isinstance(evaluation, ReportPlanEvaluation)
    assert tuple(evaluation.checks.keys()) == STEP_CHECK_IDS
    assert all(isinstance(check, PlanStepCheck) for check in evaluation.checks.values())
    assert (
        evaluation.passed_count + evaluation.failed_count + evaluation.not_evaluated_count
        == len(STEP_CHECK_IDS)
    )
    assert evaluation.passed is case["expected_passed"]
    assert evaluation.failed_check_ids == tuple(case["expected_failed_check_ids"])
    actual_not_evaluated = [
        check_id for check_id, check in evaluation.checks.items() if check.state == "not_evaluated"
    ]
    assert actual_not_evaluated == case["expected_not_evaluated_check_ids"]


def test_malformed_json_marks_all_dependent_checks_not_evaluated_without_inventing_failures():
    case = CASES_BY_ID["malformed_fenced_json"]
    evaluation = evaluate_report_plan_candidate(_candidate_text(case), case["sources"])
    assert evaluation.passed is False
    assert evaluation.passed_count == 0
    assert evaluation.failed_count == 1
    assert evaluation.not_evaluated_count == len(STEP_CHECK_IDS) - 1
    assert evaluation.checks["json_object_valid"].state == "fail"
    for check_id in STEP_CHECK_IDS[1:]:
        check = evaluation.checks[check_id]
        assert check.state == "not_evaluated"
        assert check.reason == PREREQUISITE_FAILED_REASON


@pytest.mark.parametrize(
    "broken_text",
    [
        "",
        "not json at all",
        '["list", "not", "object"]',
        (
            '{"regulatory_changes": [], "regulatory_changes": [], '
            '"control_implications": [], "industry_impacts": [], '
            '"executive_brief": {"paragraphs": []}}'
        ),
        '{"regulatory_changes": [], "control_implications": [], "industry_impacts": []}',
        (
            '{"regulatory_changes": "bad", "control_implications": [], '
            '"industry_impacts": [], "executive_brief": {"paragraphs": []}}'
        ),
    ],
)
def test_structural_json_failures_short_circuit_downstream_checks(broken_text):
    sources = CASES_BY_ID["valid_control_implication"]["sources"]
    evaluation = evaluate_report_plan_candidate(broken_text, sources)
    assert evaluation.passed is False
    assert evaluation.failed_check_ids == ("json_object_valid",)
    assert evaluation.not_evaluated_count == len(STEP_CHECK_IDS) - 1


def test_focus_equal_to_full_excerpt_fails_focus_and_headline_contract():
    base = CASES_BY_ID["valid_control_implication"]
    plan = deepcopy(base["candidate_plan"])
    short_excerpt = "Northgate Networks disclosed Northgate Edge Gateway remote access."
    source = deepcopy(base["sources"][0])
    source["snippet"] = f"{source['title']} {short_excerpt}"
    source["article_evidence"][0]["raw_text"] = short_excerpt
    source["article_evidence"][0]["text"] = short_excerpt
    plan["control_implications"][0]["evidence_excerpt"] = short_excerpt
    plan["control_implications"][0]["focus"] = short_excerpt
    plan["control_implications"][0]["headline"] = f"{short_excerpt} widens remote access"
    evaluation = evaluate_report_plan_candidate(json.dumps(plan), [source])
    assert evaluation.passed is False
    assert evaluation.failed_check_ids == ("focus_and_headline_contract",)
    assert evaluation.checks["control_excerpt_verbatim_segment"].state == "pass"


def test_headline_terminal_punctuation_fails_focus_and_headline_contract():
    base = CASES_BY_ID["valid_control_implication"]
    plan = deepcopy(base["candidate_plan"])
    plan["control_implications"][0]["headline"] += "."
    evaluation = evaluate_report_plan_candidate(json.dumps(plan), base["sources"])
    assert evaluation.passed is False
    assert evaluation.failed_check_ids == ("focus_and_headline_contract",)


def test_narrative_cvss_and_excerpt_copying_fail_narrative_grounding():
    base = CASES_BY_ID["valid_control_implication"]

    cvss_plan = deepcopy(base["candidate_plan"])
    cvss_plan["control_implications"][0]["significance"] = (
        "A high CVSS rating highlights weak administrative boundaries for deployed appliances. "
        "Accountable owners should confirm whether Northgate Edge Gateway interfaces remain exposed."
    )
    cvss_eval = evaluate_report_plan_candidate(json.dumps(cvss_plan), base["sources"])
    assert cvss_eval.passed is False
    assert cvss_eval.failed_check_ids == ("narrative_grounding_and_boundaries",)

    copied_plan = deepcopy(base["candidate_plan"])
    copied_plan["control_implications"][0]["significance"] = (
        "Northgate Networks disclosed an authentication bypass in Northgate Edge Gateway "
        "appliances that lets remote operators reach administrative consoles. "
        "Accountable owners should verify access boundaries."
    )
    copied_eval = evaluate_report_plan_candidate(json.dumps(copied_plan), base["sources"])
    assert copied_eval.passed is False
    assert copied_eval.failed_check_ids == ("narrative_grounding_and_boundaries",)


def test_failure_reasons_never_echo_raw_untrusted_candidate_prose():
    sentinel = "UNTRUSTED_CANDIDATE_SENTINEL_TOKEN"
    base = CASES_BY_ID["valid_control_implication"]

    broken = evaluate_report_plan_candidate(f"{{{sentinel}}}", base["sources"])
    assert broken.passed is False
    for check in broken.checks.values():
        assert sentinel not in (check.reason or "")

    bad_excerpt = deepcopy(base["candidate_plan"])
    bad_excerpt["control_implications"][0][
        "evidence_excerpt"
    ] = f"{sentinel} fabricated passage over forty characters long without source match."
    bad_excerpt["control_implications"][0]["focus"] = sentinel
    bad_excerpt["control_implications"][0]["headline"] = f"{sentinel} widens remote access"
    bad_excerpt["executive_brief"]["paragraphs"][0]["text"] = (
        f"This period reviews {sentinel} exposure affecting deployed perimeter equipment. "
        "Accountable identity and access owners should confirm whether affected appliances are "
        "deployed and verify that administrative access boundaries remain restricted."
    )
    evaluation = evaluate_report_plan_candidate(json.dumps(bad_excerpt), base["sources"])
    assert evaluation.passed is False
    for check in evaluation.checks.values():
        assert sentinel not in (check.reason or "")


def test_invalid_sources_length_raises_value_error():
    with pytest.raises(ValueError, match="1 to 12"):
        evaluate_report_plan_candidate("{}", [])
