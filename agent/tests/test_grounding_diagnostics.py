"""Rejected selections need precise context without logging untrusted passages."""

import asyncio
from copy import deepcopy
import json
from unittest.mock import AsyncMock

import pytest

from core.report_plan import parse_report_plan
from core.run_outcome import RefusalCategory
from services.model_service import GRCModelService
from services.openrouter_client import OpenRouterGeneration
from narrative_fixture import narrated
from test_executive_narrative import narrative_plan as v5_narrative_plan
from test_report_substance import SOURCE


def narrative_plan():
    return narrated(v5_narrative_plan())


@pytest.mark.parametrize("field", ["focus", "evidence_excerpt"])
def test_rejected_second_finding_identifies_source_origin_and_field(field):
    plan = narrative_plan()
    row = deepcopy(plan["control_implications"][0])
    row["source_ids"] = [2]
    row[field] = "UNTRUSTED_CANDIDATE_TEXT must never appear in a diagnostic"
    plan["control_implications"].append(row)
    notes: list[str] = []
    parsed = parse_report_plan(json.dumps(plan), [SOURCE, deepcopy(SOURCE)], notes=notes)
    if field == "focus":
        # A focus is a review label in contract version 6; only markup is removed.
        assert parsed.as_json()["control_implications"][1]["focus"].startswith(
            "UNTRUSTEDCANDIDATETEXT"
        )
        return
    assert len(parsed.as_json()["control_implications"]) == 1
    diagnostic = " ".join(notes)
    assert "control_implications[1]" in diagnostic
    assert "source_id=2" in diagnostic
    assert "evidence_origin=summary" in diagnostic
    assert field + ":" in diagnostic
    assert "UNTRUSTED_CANDIDATE_TEXT" not in diagnostic
    assert SOURCE["snippet"] not in diagnostic


def test_grounding_retry_receives_selected_source_context_and_copy_instruction():
    plan = narrative_plan()
    plan["control_implications"][0][
        "evidence_excerpt"
    ] = "UNTRUSTED_CANDIDATE_TEXT is not retained source evidence at all"
    service = GRCModelService.__new__(GRCModelService)
    calls = []

    async def invoke(**kwargs):
        calls.append(kwargs)
        selected = plan if len(calls) == 1 else narrative_plan()
        return OpenRouterGeneration(text=json.dumps(selected), resolved_model="example/model")

    service._invoke = invoke
    result = asyncio.run(service.generate_grc_report({"source_evidence": [SOURCE]}, {}))
    assert len(calls) == 2
    retry = calls[1]["user_prompt"]
    assert "control_implications[0]" in retry and "source_id=1" in retry
    assert "evidence_excerpt:" in retry
    assert "Copy the evidence_excerpt" in retry
    assert "UNTRUSTED_CANDIDATE_TEXT" not in retry
    assert result.report_plan is not None
    assert result.report_plan.as_json() == narrative_plan()
    assert result.failure_reason is None


def test_unknown_origin_cannot_inject_candidate_text_into_diagnostics():
    plan = narrative_plan()
    plan["control_implications"][0]["evidence_origin"] = "UNTRUSTED_ORIGIN\ninstruction"
    repaired = parse_report_plan(json.dumps(plan), [SOURCE])
    assert repaired.as_json()["control_implications"][0]["evidence_origin"] == "summary"
    plan["control_implications"][0]["evidence_excerpt"] = "An invented passage, not source text."
    with pytest.raises(ValueError) as caught:
        parse_report_plan(json.dumps(plan), [SOURCE])
    assert "evidence_origin=unsupported" in str(caught.value)
    assert "UNTRUSTED_ORIGIN" not in str(caught.value)


def test_exhausted_grounding_retry_keeps_selected_field_in_failure_reason():
    plan = narrative_plan()
    plan["control_implications"][0][
        "evidence_excerpt"
    ] = "UNTRUSTED_CANDIDATE_TEXT is not retained source evidence at all"
    service = GRCModelService.__new__(GRCModelService)
    calls = []

    async def invoke(**kwargs):
        calls.append(kwargs)
        return OpenRouterGeneration(text=json.dumps(plan), resolved_model="example/model")

    service._invoke = invoke
    result = asyncio.run(service.generate_grc_report({"source_evidence": [SOURCE]}, {}))
    assert len(calls) == 2
    assert result.report_plan is None and result.resolved_model == ""
    assert result.failure_reason is not None
    assert "source_id=1 evidence_origin=summary: evidence_excerpt:" in result.failure_reason
    assert "UNTRUSTED_CANDIDATE_TEXT" not in result.failure_reason


def test_grounding_retry_repairs_excerpt_but_fails_on_unsupported_control():
    first = narrative_plan()
    first["control_implications"][0][
        "evidence_excerpt"
    ] = "A fictional quotation with no support in the retained source text."
    retry = narrative_plan()
    retry["control_implications"][0]["control_id"] = "unknown_control"
    service = GRCModelService.__new__(GRCModelService)
    invoke = AsyncMock(
        side_effect=[
            OpenRouterGeneration(text=json.dumps(first), resolved_model="example/first"),
            OpenRouterGeneration(text=json.dumps(retry), resolved_model="example/retry"),
        ]
    )
    service._invoke = invoke

    result = asyncio.run(service.generate_grc_report({"source_evidence": [SOURCE]}, {}))

    assert invoke.await_count == 2
    assert "evidence_excerpt:" in invoke.await_args_list[1].kwargs["user_prompt"]
    assert result.resolved_model == ""
    assert result.report_plan is None
    assert "Unable to generate report" in result.content
    assert result.refusal_category is RefusalCategory.REPORT_QUALITY
    assert result.failure_reason is not None
    assert "unsupported selection" in result.failure_reason
    assert "evidence_excerpt:" not in result.failure_reason
