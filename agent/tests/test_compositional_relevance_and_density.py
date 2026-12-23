"""Tests for compositional co-mention relevance rescue and executive claim-density diagnostics."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest

from config.settings import settings
from core.report_plan import parse_report_plan
from core.report_plan_eval import (
    DEFAULT_MAX_WORDS_PER_FINDING,
    ExecutiveConcisenessDiagnostic,
    evaluate_executive_conciseness,
    evaluate_report_plan_candidate,
    run_report_plan_regression_suite,
)
from models.api import ArticleInput
from services.model_service import GRCModelService
from services.relevance_decisions import ArticleDecision, RelevanceResult
from services.relevance_selection import (
    ACCEPTED_IRRELEVANT,
    ACCEPTED_RELEVANT,
    CO_MENTION_RESCUED,
    DECISION_ROUTE,
    INSUFFICIENT_EVIDENCE_KEPT,
    LEGACY_FULL,
    UNCERTAIN_KEPT,
    extract_co_mention_anchors,
    is_promotional_article,
    keep_violations,
    plan_selection,
    rescue_co_mentioned_selections,
    selection_records,
    selection_summary,
)

GOLDEN_CORPUS_PATH = Path(__file__).parent / "fixtures" / "report_plan_eval" / "golden_traces.json"
GOLDEN_CORPUS: dict[str, Any] = json.loads(GOLDEN_CORPUS_PATH.read_text(encoding="utf-8"))
GOLDEN_CASES: dict[str, dict[str, Any]] = {case["case_id"]: case for case in GOLDEN_CORPUS["cases"]}


def _article(
    index: int,
    *,
    title: str,
    summary: str = "",
    content: str = "",
    source: str = "Feed",
) -> ArticleInput:
    return ArticleInput(
        title=title,
        url=f"https://example.test/articles/{index}",
        summary=summary,
        content=content,
        source=source,
        published=datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc),
    )


def _decision(index: int, label: str, probability: float = 0.98) -> ArticleDecision:
    other = (1.0 - probability) / 2.0
    probabilities = {
        key: probability if key == label else other
        for key in ("relevant", "irrelevant", "insufficient_evidence")
    }
    return ArticleDecision(index=index, label=label, probabilities=probabilities, confidence=0.95)


def _result(*decisions: ArticleDecision) -> RelevanceResult:
    return RelevanceResult(
        decisions=decisions,
        models=("typesafe/jev-1.13",),
        input_tokens=120,
        output_tokens=0,
        cost=0.0000042,
        elapsed_seconds=0.02,
    )


def test_anchor_extraction_normalizes_cves_entities_and_excludes_generic_stopwords():
    article = _article(
        0,
        title="Enforcement notice cites cve-2026-138442 and Northgate Edge Gateway",
        summary=(
            "Guidance references BOD 26-04, NIST SP 800-53, ISO/IEC 27001, "
            "GDPR Article 32, and Docket No. 2026-142 alongside cve-2026-12345678."
        ),
        content=(
            "Cloud Security, Federal Agency, Data Breach, Risk Governance, "
            "Audit Policy, System Update, and Security Compliance remain generic. "
            "Invalid 3-digit IDs like CVE-2026-123 are ignored."
        ),
    )
    anchors = extract_co_mention_anchors(article)

    assert "CVE-2026-138442" in anchors
    assert "CVE-2026-12345678" in anchors
    assert "northgate edge gateway" in anchors
    assert "bod 26-04" in anchors
    assert "nist sp 800-53" in anchors
    assert "iso/iec 27001" in anchors
    assert "gdpr article 32" in anchors
    assert "docket no. 2026-142" in anchors

    for excluded in (
        "CVE-2026-123",
        "cve-2026-12345678",
        "cloud security",
        "federal agency",
        "data breach",
        "risk governance",
        "audit policy",
        "system update",
        "security compliance",
    ):
        assert excluded not in anchors


def test_structured_anchors_reject_ordinary_english_bigrams():
    kept = _article(
        0,
        title="Patch guidance",
        content=(
            "Operators patch appliances in order to prevent takeover, "
            "review release notes, act in case of failure, and check SEC rule on reporting."
        ),
    )
    dropped = _article(
        1,
        title="Gardening tips",
        content=(
            "Gardeners prune roses in order to encourage blooms, "
            "read release notes, water in case of drought, and quote SEC rule on perennials."
        ),
    )
    for article in (kept, dropped):
        anchors = extract_co_mention_anchors(article)
        for prose_bigram in ("order to", "case of", "release notes", "sec rule on"):
            assert prose_bigram not in anchors

    plan = plan_selection(
        _result(_decision(0, "relevant", 0.99), _decision(1, "irrelevant", 0.99)),
        None,
        2,
        0.95,
        articles=[kept, dropped],
    )
    assert plan.rescued_co_mention_count == 0
    assert plan.model_selected == (True, False)


def test_disjoint_cve_scope_isolation_and_non_transitivity():
    # Disjoint explicit CVEs must never cross-rescue via shared vendor/product anchor.
    kept_cve_a = _article(
        0,
        title="Advisory for Microsoft Entra CVE-2026-1111",
        content="Microsoft Entra token validation flaw tracked as CVE-2026-1111.",
    )
    dropped_cve_b = _article(
        1,
        title="Minor Microsoft Entra CVE-2026-2222 tooltip defect",
        content="Cosmetic Microsoft Entra UI issue tracked as CVE-2026-2222.",
    )
    dropped_timeline = _article(
        2,
        title="Timeline of Microsoft Entra tenant investigation",
        content="Operational sequence affecting Microsoft Entra partner tenants.",
    )
    batch = [kept_cve_a, dropped_cve_b, dropped_timeline]
    plan = plan_selection(
        _result(
            _decision(0, "relevant", 0.99),
            _decision(1, "irrelevant", 0.99),
            _decision(2, "irrelevant", 0.99),
        ),
        None,
        len(batch),
        0.95,
        articles=batch,
    )
    assert plan.dispositions == (ACCEPTED_RELEVANT, ACCEPTED_IRRELEVANT, CO_MENTION_RESCUED)
    assert plan.model_selected == (True, False, True)
    assert plan.rescued_co_mention_indices == (2,)
    assert plan.rescued_co_mention_count == 1

    # Non-transitivity: keep_1(X), drop_A(X, Y), drop_B(Y) -> drop_A rescued, drop_B stays dropped.
    keep_1 = _article(10, title="Primary X", content="Northgate Edge Gateway disclosure.")
    drop_a = _article(
        11,
        title="Bridge X and Y",
        content="Northgate Edge Gateway shares components with Solaris Bridge Console.",
    )
    drop_b = _article(
        12,
        title="Secondary Y",
        content="Solaris Bridge Console changelog notes.",
    )
    for ordered_articles, decisions_spec, expected_selected in (
        (
            [keep_1, drop_a, drop_b],
            (
                _decision(0, "relevant", 0.99),
                _decision(1, "irrelevant", 0.99),
                _decision(2, "irrelevant", 0.99),
            ),
            (True, True, False),
        ),
        (
            [drop_b, drop_a, keep_1],
            (
                _decision(0, "irrelevant", 0.99),
                _decision(1, "irrelevant", 0.99),
                _decision(2, "relevant", 0.99),
            ),
            (False, True, True),
        ),
    ):
        chain_plan = plan_selection(
            _result(*decisions_spec),
            None,
            len(ordered_articles),
            0.95,
            articles=ordered_articles,
        )
        assert chain_plan.model_selected == expected_selected
        assert chain_plan.rescued_co_mention_count == 1


def test_model_service_wires_compositional_rescue_and_summary_count(monkeypatch):
    monkeypatch.setattr(settings, "openrouter_api_key", "test-key")
    monkeypatch.setattr(settings, "grc_relevance_mode", "enabled")
    model = GRCModelService()
    monkeypatch.setattr(
        model, "_analyze_articles_with_model", AsyncMock(return_value={"legacy": True})
    )
    inputs = [
        _article(
            0,
            title="Primary enforcement notice for Northgate Edge Gateway",
            content="Regulator cites Northgate Edge Gateway administrative exposure.",
        ),
        _article(
            1,
            title="Operational timeline for Northgate Edge Gateway partners",
            content="Distributor timeline mentions Northgate Edge Gateway rollout window.",
        ),
        _article(
            2,
            title="Local gardening newsletter",
            content="Community tomato harvest schedule.",
        ),
    ]
    assert model.relevance_client is not None
    monkeypatch.setattr(
        model.relevance_client,
        "classify",
        AsyncMock(
            return_value=_result(
                _decision(0, "relevant", 0.99),
                _decision(1, "irrelevant", 0.98),
                _decision(2, "irrelevant", 0.99),
            )
        ),
    )
    analysis = asyncio.run(model.analyze_articles_for_grc(inputs))
    assert analysis["grc_article_indices"] == [0, 1]
    assert model.last_selection_records is not None
    assert [record.disposition for record in model.last_selection_records] == [
        ACCEPTED_RELEVANT,
        CO_MENTION_RESCUED,
        ACCEPTED_IRRELEVANT,
    ]
    summary = model.relevance_summary()
    assert summary is not None
    assert summary["rescued_co_mention_count"] == 1
    assert summary["selected_positions"] == 2
    assert summary["dropped_positions"] == 1
    serialized = json.dumps(summary)
    for secret_text in ("Northgate", "tomato", "example.test"):
        assert secret_text not in serialized


@pytest.mark.parametrize(
    ("anchor_a", "anchor_b"),
    [
        (
            "Enforcement order tracks CVE-2026-145459 remediation across customer gateways.",
            "Technical timeline documents initial cve-2026-145459 lab reproduction details.",
        ),
        (
            "Regulator reviews Northgate Edge Gateway control failures at clearing partners.",
            "Third-party distributor timeline mentions Northgate Edge Gateway maintenance window.",
        ),
        (
            "Agency issued BOD 26-04 filing milestones for registered operators.",
            "Operational rollout notes reference BOD 26-04 inventory tracking steps.",
        ),
    ],
)
def test_compositional_rescue_is_order_independent_for_both_input_orders(anchor_a, anchor_b):
    keep_item = _article(1, title="Primary control impact", content=anchor_a)
    drop_item = _article(2, title="Secondary scope timeline", content=anchor_b)

    # Order 1: [drop_A, keep_B]
    order_drop_first = [drop_item, keep_item]
    res_drop_first = _result(_decision(0, "irrelevant", 0.98), _decision(1, "relevant", 0.98))
    plan_drop_first = plan_selection(
        res_drop_first, None, len(order_drop_first), 0.95, articles=order_drop_first
    )

    assert plan_drop_first.route == DECISION_ROUTE
    assert plan_drop_first.dispositions == (CO_MENTION_RESCUED, ACCEPTED_RELEVANT)
    assert plan_drop_first.model_selected == (True, True)
    assert plan_drop_first.rescued_co_mention_indices == (0,)
    assert plan_drop_first.rescued_co_mention_count == 1
    assert plan_drop_first.fallback_indices == ()

    records_drop_first = selection_records(order_drop_first, plan_drop_first)
    assert keep_violations(records_drop_first, 0.95) == ()

    # Order 2: [keep_B, drop_A]
    order_keep_first = [keep_item, drop_item]
    res_keep_first = _result(_decision(0, "relevant", 0.98), _decision(1, "irrelevant", 0.98))
    plan_keep_first = plan_selection(
        res_keep_first, None, len(order_keep_first), 0.95, articles=order_keep_first
    )

    assert plan_keep_first.route == DECISION_ROUTE
    assert plan_keep_first.dispositions == (ACCEPTED_RELEVANT, CO_MENTION_RESCUED)
    assert plan_keep_first.model_selected == (True, True)
    assert plan_keep_first.rescued_co_mention_indices == (1,)
    assert plan_keep_first.rescued_co_mention_count == 1
    assert plan_keep_first.fallback_indices == ()

    records_keep_first = selection_records(order_keep_first, plan_keep_first)
    assert keep_violations(records_keep_first, 0.95) == ()

    # Content-free diagnostic summary carries rescued_co_mention_count and zero article text.
    summary = selection_summary(plan_keep_first, records_keep_first)
    assert summary["rescued_co_mention_count"] == 1
    assert summary["positions"] == 2
    assert summary["selected_positions"] == 2
    assert summary["dropped_positions"] == 0
    serialized = json.dumps(summary)
    for leaked in ("Northgate", "CVE-2026", "BOD 26-04", "Primary control", "example.test"):
        assert leaked not in serialized


def test_compositional_rescue_never_rescues_promotional_virtual_events():
    kept = _article(
        0,
        title="Enforcement finding on Northgate Edge Gateway CVE-2026-55112",
        content="Primary incident tracking Northgate Edge Gateway and CVE-2026-55112.",
    )
    promo_drop = _article(
        1,
        title="[Virtual Event] Register for Northgate Edge Gateway CVE-2026-55112 webinar",
        summary="Join our live panel on CVE-2026-55112.",
    )
    escaped_promo_drop = _article(
        2,
        title=r"\[Virtual Event\] Northgate Edge Gateway vendor showcase",
        content="Discuss CVE-2026-55112 with product marketing.",
    )
    assert is_promotional_article(promo_drop) is True
    assert is_promotional_article(escaped_promo_drop) is True
    assert is_promotional_article(kept) is False

    batch = [kept, promo_drop, escaped_promo_drop]
    res = _result(
        _decision(0, "relevant", 0.99),
        _decision(1, "irrelevant", 0.99),
        _decision(2, "irrelevant", 0.99),
    )
    plan = plan_selection(res, None, len(batch), 0.95, articles=batch)
    assert plan.dispositions == (ACCEPTED_RELEVANT, ACCEPTED_IRRELEVANT, ACCEPTED_IRRELEVANT)
    assert plan.model_selected == (True, False, False)
    assert plan.rescued_co_mention_count == 0

    # A promotional item classified relevant must also not seed rescue for dropped items.
    promo_seed_batch = [promo_drop, _article(3, title="Unrelated CVE-2026-55112 note")]
    promo_seed_res = _result(_decision(0, "relevant", 0.99), _decision(1, "irrelevant", 0.99))
    promo_seed_plan = plan_selection(
        promo_seed_res, None, len(promo_seed_batch), 0.95, articles=promo_seed_batch
    )
    assert promo_seed_plan.rescued_co_mention_count == 0
    assert promo_seed_plan.model_selected == (True, False)


def test_compositional_rescue_caps_anchor_frequency_at_four_per_batch():
    # Exactly 4 articles sharing anchor -> frequency 4 <= 4 -> rescues all 3 drops.
    four_batch = [
        _article(i, title=f"Update {i}", content="Details on Sompo Japan Insurance notice.")
        for i in range(4)
    ]
    four_res = _result(
        _decision(0, "relevant", 0.99),
        *(_decision(i, "irrelevant", 0.98) for i in range(1, 4)),
    )
    four_plan = plan_selection(four_res, None, len(four_batch), 0.95, articles=four_batch)
    assert four_plan.rescued_co_mention_count == 3
    assert four_plan.model_selected == (True, True, True, True)

    # 5 articles sharing anchor -> frequency 5 > 4 -> anchor excluded -> rescues 0.
    five_batch = [
        _article(i, title=f"Update {i}", content="Details on Sompo Japan Insurance notice.")
        for i in range(5)
    ]
    five_res = _result(
        _decision(0, "relevant", 0.99),
        *(_decision(i, "irrelevant", 0.98) for i in range(1, 5)),
    )
    five_plan = plan_selection(five_res, None, len(five_batch), 0.95, articles=five_batch)
    assert five_plan.rescued_co_mention_count == 0
    assert five_plan.model_selected == (True, False, False, False, False)


def test_generic_stopword_overlap_never_triggers_rescue():
    batch = [
        _article(
            0,
            title="Cloud Security and Federal Agency Data Breach Report",
            content="Audit Policy and Risk Governance System Update review.",
        ),
        _article(
            1,
            title="Federal Agency Cloud Security Compliance Policy Update",
            content="General Data Breach and Risk Governance notes.",
        ),
    ]
    res = _result(_decision(0, "relevant", 0.99), _decision(1, "irrelevant", 0.98))
    plan = plan_selection(res, None, len(batch), 0.95, articles=batch)
    assert plan.rescued_co_mention_count == 0
    assert plan.model_selected == (True, False)


def test_keep_uncertain_v2_all_uncertain_batch_and_noise_only_fail_closed():
    batch = [
        _article(
            0, title="Garden club notes", content="Bluebell Botanical Society spring meeting."
        ),
        _article(
            1, title="Local weather brief", content="Bluebell Botanical Society outdoor schedule."
        ),
    ]

    # All-uncertain batch stays on decision route with all positions kept and enriched.
    uncertain_res = _result(
        _decision(0, "irrelevant", 0.60),
        _decision(1, "insufficient_evidence", 0.99),
    )
    uncertain_plan = plan_selection(uncertain_res, None, len(batch), 0.95, articles=batch)
    assert uncertain_plan.route == DECISION_ROUTE
    assert uncertain_plan.dispositions == (UNCERTAIN_KEPT, INSUFFICIENT_EVIDENCE_KEPT)
    assert uncertain_plan.model_selected == (True, True)
    assert uncertain_plan.fallback_indices == (0, 1)
    assert uncertain_plan.rescued_co_mention_count == 0

    # Noise-only batch (zero kept items) rescues zero items and fails closed to zero selection.
    noise_res = _result(_decision(0, "irrelevant", 0.99), _decision(1, "irrelevant", 0.98))
    noise_plan = plan_selection(noise_res, None, len(batch), 0.95, articles=batch)
    assert noise_plan.route == DECISION_ROUTE
    assert noise_plan.dispositions == (ACCEPTED_IRRELEVANT, ACCEPTED_IRRELEVANT)
    assert noise_plan.model_selected == (False, False)
    assert noise_plan.rescued_co_mention_count == 0
    noise_records = selection_records(batch, noise_plan)
    noise_summary = selection_summary(noise_plan, noise_records)
    assert noise_summary["selected_positions"] == 0
    assert noise_summary["dropped_positions"] == 2
    assert noise_summary["rescued_co_mention_count"] == 0

    # Even shared CVEs across an all-irrelevant batch trigger zero model rescues.
    cve_noise = [
        _article(0, title="Unrelated mention A", content="Reference to CVE-2026-138442."),
        _article(1, title="Unrelated mention B", content="Reference to CVE-2026-138442."),
    ]
    cve_noise_plan = plan_selection(noise_res, None, len(cve_noise), 0.95, articles=cve_noise)
    assert cve_noise_plan.model_selected == (False, False)
    assert cve_noise_plan.rescued_co_mention_count == 0


def test_rescue_handles_legacy_plans_and_mismatched_article_counts():
    legacy = plan_selection(None, "timeout", 2, 0.95)
    assert legacy.route == LEGACY_FULL
    assert legacy.rescued_co_mention_count == 0
    batch = [_article(0, title="One"), _article(1, title="Two")]
    assert rescue_co_mentioned_selections(legacy, batch) is legacy

    decision_plan = plan_selection(
        _result(_decision(0, "relevant", 0.99), _decision(1, "irrelevant", 0.99)),
        None,
        2,
        0.95,
    )
    with pytest.raises(ValueError, match="selection plan length"):
        rescue_co_mentioned_selections(decision_plan, batch[:1])


def test_executive_conciseness_passes_clean_golden_traces_and_report_plan_objects():
    for case_id in ("valid_control_implication", "valid_regulatory_and_control_plan"):
        case = GOLDEN_CASES[case_id]
        plan_dict = case["candidate_plan"]
        diagnostic = evaluate_executive_conciseness(plan_dict)
        assert isinstance(diagnostic, ExecutiveConcisenessDiagnostic)
        assert diagnostic.passed is True
        assert diagnostic.word_count > 0
        assert diagnostic.words_per_finding is not None
        assert diagnostic.executive_words_per_finding == diagnostic.words_per_finding
        assert diagnostic.words_per_finding <= DEFAULT_MAX_WORDS_PER_FINDING
        assert diagnostic.filler_matches == ()
        assert diagnostic.reasons == ()

        parsed_plan = parse_report_plan(json.dumps(plan_dict), case["sources"])
        assert evaluate_executive_conciseness(parsed_plan) == diagnostic

        evaluation = evaluate_report_plan_candidate(json.dumps(plan_dict), case["sources"])
        assert evaluation.passed is True
        assert evaluation.executive_conciseness == diagnostic
        assert evaluation.executive_words_per_finding == diagnostic.words_per_finding

    suite = run_report_plan_regression_suite(list(GOLDEN_CASES.values()))
    assert suite["all_matched"] is True
    by_id = {row["case_id"]: row for row in suite["results"]}
    assert by_id["valid_control_implication"]["executive_conciseness_passed"] is True
    assert by_id["valid_control_implication"]["executive_words_per_finding"] == 53.0
    assert by_id["malformed_fenced_json"]["executive_conciseness_passed"] is None
    assert by_id["malformed_fenced_json"]["executive_words_per_finding"] is None


def test_executive_conciseness_detects_verbosity_creep_and_filler_phrases():
    base = deepcopy(GOLDEN_CASES["valid_control_implication"]["candidate_plan"])

    verbose_plan = deepcopy(base)
    verbose_plan["executive_brief"]["paragraphs"][0]["text"] = " ".join(["evidence"] * 95) + "."
    verbose_diag = evaluate_executive_conciseness(verbose_plan)
    assert verbose_diag.passed is False
    assert verbose_diag.word_count == 95
    assert verbose_diag.words_per_finding == 95.0
    assert verbose_diag.filler_matches == ()
    assert any("words-per-finding" in reason for reason in verbose_diag.reasons)

    # Custom tighter threshold triggers deterministically.
    tight_diag = evaluate_executive_conciseness(base, max_words_per_finding=40.0)
    assert tight_diag.passed is False
    assert tight_diag.words_per_finding == 53.0

    # Conversational / meta-commentary filler detection without echoing untrusted text.
    filler_plan = deepcopy(base)
    sentinel = "PRIVATE_UNTRUSTED_TOKEN_99"
    filler_plan["executive_brief"]["paragraphs"][0]["text"] = (
        f"In today's rapidly evolving threat landscape, {sentinel} shows why it is important "
        "to note that this report provides a comprehensive overview of gateway exposure."
    )
    filler_diag = evaluate_executive_conciseness(filler_plan)
    assert filler_diag.passed is False
    assert "in today's rapidly evolving landscape" in filler_diag.filler_matches
    assert "it is important to note that" in filler_diag.filler_matches
    assert "this report provides a comprehensive overview" in filler_diag.filler_matches
    assert sentinel not in " ".join(filler_diag.filler_matches)
    assert sentinel not in " ".join(filler_diag.reasons)


def test_executive_conciseness_preserves_none_unmeasured_semantics_for_zero_findings():
    empty_plan = GOLDEN_CASES["empty_selections_fail_closed"]["candidate_plan"]
    diag = evaluate_executive_conciseness(empty_plan)
    assert diag.passed is False
    assert diag.word_count == 0
    assert diag.finding_count == 0
    assert diag.words_per_finding is None
    assert diag.executive_words_per_finding is None

    malformed = evaluate_report_plan_candidate(
        "{not-json}", GOLDEN_CASES["valid_control_implication"]["sources"]
    )
    assert malformed.executive_conciseness is None
    assert malformed.executive_words_per_finding is None

    with pytest.raises(ValueError, match="finite positive number"):
        evaluate_executive_conciseness(empty_plan, max_words_per_finding=0)


@pytest.mark.parametrize(
    "bad_plan",
    [
        None,
        [],
        42,
        "raw-string",
        {
            "control_implications": "string-not-list",
            "regulatory_changes": b"bytes-not-list",
            "executive_brief": {"paragraphs": "also-a-string"},
        },
        {
            "control_implications": ["not-a-mapping", 123],
            "regulatory_changes": [None],
            "executive_brief": {"paragraphs": [{"text": "Concise executive summary text."}]},
        },
    ],
)
def test_executive_conciseness_handles_malformed_shapes_and_string_sequences(bad_plan):
    diag = evaluate_executive_conciseness(bad_plan)
    assert diag.passed is False
    assert diag.finding_count == 0
    assert diag.words_per_finding is None


@pytest.mark.parametrize(
    "bad_threshold",
    [True, False, 0, -5, -0.1, float("nan"), float("inf"), float("-inf"), "80"],
)
def test_executive_conciseness_rejects_invalid_thresholds(bad_threshold):
    plan = GOLDEN_CASES["valid_control_implication"]["candidate_plan"]
    with pytest.raises(ValueError, match="finite positive number"):
        evaluate_executive_conciseness(plan, max_words_per_finding=bad_threshold)
