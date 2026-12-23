"""Report narrative is model-written analysis held to application-owned grounding rules."""

from copy import deepcopy
import json
from pathlib import Path
import re
import runpy
from typing import Any

import pytest

from core.report_plan import (
    REFERENCE_CONTROLS,
    ReportQualityError,
    narrative_warnings,
    validate_narrative_grounding,
    parse_report_plan,
    render_report_plan,
    report_finding_groups,
    report_plan_response_format,
    validate_rendered_report,
)
from core.report_plan import load_report_plan

FIXTURES = Path(__file__).parent / "fixtures"
V5 = json.loads((FIXTURES / "report-v5-2026-10-29/evidence-manifest.json").read_text())
SOURCES = V5["sources"]
EXCERPTS = {row["source_ids"][0]: row for row in V5["report_plan"]["control_implications"]}


def finding(source_id, control_id, priority, headline, significance):
    row = EXCERPTS[source_id]
    return {
        "control_id": control_id,
        "priority": priority,
        "source_ids": [source_id],
        "focus": row["focus"],
        "evidence_origin": row["evidence_origin"],
        "evidence_excerpt": row["evidence_excerpt"],
        "headline": headline,
        "significance": significance,
    }


PLAN: dict[str, Any] = {
    "regulatory_changes": [],
    "industry_impacts": [],
    "executive_brief": {
        "paragraphs": [
            {
                "text": (
                    "Two intrusions this period aimed at the records and keys that assurance "
                    "depends on. Attackers used a Broadcom VMware ESX flaw to reduce audit trail "
                    "visibility, and a Cisco Catalyst SD-WAN campaign planted malware built to copy "
                    "the keys that encrypt traffic between sites. Both weaken evidence that control "
                    "owners rely on, so logging integrity and key management deserve review ahead "
                    "of routine patch tracking."
                ),
                "source_ids": [3, 10],
            },
            {
                "text": (
                    "Exposed administrative surfaces are the second theme. Palo Alto Networks "
                    "reports active exploitation of management interfaces exposed to the internet, "
                    "and Cisco says a Secure Firewall Adaptive Security Appliance (ASA) Software "
                    "flaw has been exploited in the wild. Where these products are deployed, the "
                    "review question is whether management access is restricted and whether patch "
                    "exceptions have accountable owners."
                ),
                "source_ids": [12, 1],
            },
        ]
    },
    "control_implications": [
        finding(
            3,
            "monitoring",
            "high",
            "Broadcom VMware ESX flaw lets attackers reduce audit trail visibility",
            "Exploitation that reduces audit trail visibility weakens the logging evidence that "
            "control testing and incident reconstruction depend on. Owners of virtualization "
            "platforms should confirm whether ESX hosts are in scope and whether their audit "
            "records are protected from tampering.",
        ),
        finding(
            10,
            "data_protection",
            "high",
            "Cisco Catalyst SD-WAN intrusions target the keys that encrypt traffic between sites",
            "Malware that copies encryption keys undermines the assumption that encrypted links "
            "protect data in transit. Data protection and network owners should confirm whether "
            "Catalyst SD-WAN controllers are in scope and when keys were last rotated.",
        ),
        finding(
            12,
            "access_management",
            "medium",
            "Palo Alto Networks management interface faces active exploitation when exposed online",
            "Management interfaces reachable from the internet widen the privileged access surface "
            "that access reviews are meant to limit. Identity and access owners should confirm "
            "whether any Palo Alto Networks management interface is internet-facing and whether "
            "administrative access is restricted.",
        ),
        finding(
            1,
            "vulnerability_management",
            "medium",
            "Secure Firewall Adaptive Security Appliance (ASA) Software flaw is exploited in the wild",
            "An exploited flaw in perimeter firewalls tests whether patch timelines and exception "
            "approvals hold for internet-facing infrastructure. Owners of Cisco ASA and FTD "
            "deployments should confirm patch status and record any accepted exception.",
        ),
    ],
}


def section(body, title):
    return body.split(f"## {title}\n\n", 1)[1].split("\n\n## ", 1)[0]


def finding_blocks(body):
    return [block.strip() for block in section(body, "Evidence and Decisions").split("### ")[1:]]


def rendered(plan=PLAN):
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    return parsed, render_report_plan(parsed, SOURCES)


def test_executive_summary_carries_the_model_analysis_with_application_citations():
    plan, body = rendered()
    summary = section(body, "Executive Summary")
    paragraphs = summary.split("\n\n")
    assert len(paragraphs) == 3
    assert paragraphs[0].startswith("Two intrusions this period aimed at the records")
    assert "logging integrity and key management" in paragraphs[0]
    assert SOURCES[2]["url"] in paragraphs[0] and SOURCES[9]["url"] in paragraphs[0]
    assert SOURCES[11]["url"] in paragraphs[1] and SOURCES[0]["url"] in paragraphs[1]
    assert paragraphs[2].startswith("Scope: 4 findings and 0 sourced regulatory changes from 12")
    assert "whether" in paragraphs[2]
    assert not re.search(r"(?m)^\s*(?:[-*]|\d+[.)])\s", summary)
    for retired in ("First, establish", "Make confirmed exposure the basis", "Use that assessment"):
        assert retired not in body
    assert re.findall(r"(?m)^## (.+)$", body) == [
        "Executive Summary",
        "Sourced Regulatory Changes",
        "Evidence and Decisions",
        "Source Highlights",
    ]
    validate_rendered_report(body, load_report_plan(plan, SOURCES), SOURCES)


def test_every_finding_leads_with_its_subject_and_shares_one_structure():
    _plan, body = rendered()
    blocks = finding_blocks(body)
    assert len(blocks) == 4
    labels = []
    for block, row in zip(blocks, PLAN["control_implications"]):
        heading, rest = block.split("\n\n", 1)
        assert heading == row["headline"].replace("(", "&#40;").replace(")", "&#41;")
        lines = rest.split("\n\n")
        labels.append(re.findall(r"(?m)^\*\*([^*]+?):\*\* ", rest))
        assert len(labels[-1]) == len(lines)
        assert row["significance"].split(".")[0] in block
        assert block.count("“") == 1
    assert len({tuple(item) for item in labels}) == 1
    assert labels[0] == [
        "Review priority",
        "Why it matters",
        "Source evidence",
        "Evidence to request",
        "Decision trigger",
        "Reference controls",
    ]
    priorities = [block.split("**Review priority:** ", 1)[1].split(" ", 1)[0] for block in blocks]
    assert priorities == ["High", "High", "Medium", "Medium"]


@pytest.mark.parametrize(
    "tamper",
    [
        lambda body: body.replace("**Why it matters:** ", "Why it matters: ", 1),
        lambda body: body.replace("\n\n**Reference controls:** ", "\n\nReference: ", 1),
    ],
)
def test_tampered_finding_structure_is_refused_as_an_editorial_failure(tamper):
    plan, body = rendered()
    with pytest.raises(ReportQualityError, match="same fields in the same order"):
        validate_rendered_report(tamper(body), load_report_plan(plan, SOURCES), SOURCES)


def test_findings_drop_repeated_inference_labels_for_one_scope_note():
    _plan, body = rendered()
    evidence = section(body, "Evidence and Decisions")
    assert evidence.count("(inference)") == 0
    assert evidence.count("Inferred review priority") == 0
    assert "Control decision" not in evidence
    note = evidence.split("\n\n", 1)[0]
    assert not note.startswith("### ")
    assert "analysis of the quoted evidence" in note


def test_reference_controls_are_application_owned_review_aids():
    assert set(REFERENCE_CONTROLS) == {
        "access_management",
        "vulnerability_management",
        "incident_response",
        "third_party_risk",
        "data_protection",
        "change_management",
        "monitoring",
        "governance",
        "active_exploitation_response",
        "ai_and_agentic_governance",
    }
    assert "ISO/IEC 27001:2022 A.8.8" in REFERENCE_CONTROLS["vulnerability_management"]
    assert "ISO/IEC 27001:2022 A.8.8" in REFERENCE_CONTROLS["active_exploitation_response"]
    assert "NIST CSF 2.0 ID.RA" in REFERENCE_CONTROLS["active_exploitation_response"]
    assert "RS.MI (incident mitigation)" in REFERENCE_CONTROLS["active_exploitation_response"]
    assert "ISO/IEC 42001:2023 A.6" in REFERENCE_CONTROLS["ai_and_agentic_governance"]
    assert "NIST AI RMF 1.0 GOVERN 1" in REFERENCE_CONTROLS["ai_and_agentic_governance"]
    assert (
        "OWASP Top 10 for LLM and Agentic Applications"
        in REFERENCE_CONTROLS["ai_and_agentic_governance"]
    )
    assert "MITRE ATLAS" in REFERENCE_CONTROLS["ai_and_agentic_governance"]
    assert "NIST CSF 2.0 PR.AA" in REFERENCE_CONTROLS["access_management"]
    assert "NIST CSF 2.0 GV.SC" in REFERENCE_CONTROLS["third_party_risk"]
    _plan, body = rendered()
    monitoring = finding_blocks(body)[0]
    assert "**Reference controls:** " + REFERENCE_CONTROLS["monitoring"] in monitoring
    assert "not a compliance determination" in section(body, "Evidence and Decisions")


def test_review_map_follows_narrative_order_then_priority():
    plan, _body = rendered()
    order = [group[0].source_ids[0] for group in report_finding_groups(plan)]
    assert order == [3, 10, 12, 1]


def headline_of(plan, index=0):
    return plan["control_implications"][index]


@pytest.mark.parametrize(
    ("field", "mutate"),
    [
        (
            "executive_brief.paragraphs[0]",
            lambda p: p["executive_brief"]["paragraphs"][0].update(
                text=p["executive_brief"]["paragraphs"][0]["text"]
                + " Owners have 30 days to respond."
            ),
        ),
        (
            "executive_brief.paragraphs[1]",
            lambda p: p["executive_brief"]["paragraphs"][1].update(
                text=p["executive_brief"]["paragraphs"][1]["text"]
                + " The flaw is tracked as CVE-2026-76418."
            ),
        ),
        (
            "executive_brief.paragraphs[1]",
            lambda p: p["executive_brief"]["paragraphs"][1].update(
                text=p["executive_brief"]["paragraphs"][1]["text"]
                + " It carries a high CVSS rating."
            ),
        ),
        (
            "executive_brief.paragraphs[0]",
            lambda p: p["executive_brief"]["paragraphs"][0].update(
                text=p["executive_brief"]["paragraphs"][0]["text"]
                + " Your organization is exposed."
            ),
        ),
        (
            "executive_brief.paragraphs[0]",
            lambda p: p["executive_brief"]["paragraphs"][0].update(
                text=p["executive_brief"]["paragraphs"][0]["text"]
                + " Affected firms must notify regulators."
            ),
        ),
        (
            "executive_brief.paragraphs[0]",
            lambda p: p["executive_brief"]["paragraphs"][0].update(
                text=p["executive_brief"]["paragraphs"][0]["text"]
                + " The campaign also reached Microsoft tenants."
            ),
        ),
        (
            "executive_brief.paragraphs[0]",
            lambda p: p["executive_brief"]["paragraphs"][0].update(
                text="Too short to be analysis."
            ),
        ),
        (
            "control_implications[0].headline",
            lambda p: headline_of(p).update(
                headline="Audit trail visibility is reduced by a Broadcom VMware ESX flaw"
            ),
        ),
        (
            "control_implications[0].headline",
            lambda p: headline_of(p).update(
                headline="Broadcom VMware ESX flaw lets attackers reduce audit trail visibility."
            ),
        ),
        (
            "control_implications[0].headline",
            lambda p: headline_of(p).update(
                headline="Broadcom VMware ESX flaw is exploited by Microsoft partners"
            ),
        ),
        (
            "control_implications[0].headline",
            lambda p: headline_of(p).update(
                headline="Broadcom VMware ESX Microsoft tenants lose audit trail visibility"
            ),
        ),
        (
            "control_implications[0].significance",
            lambda p: headline_of(p).update(
                significance="Exploitation weakens logging evidence. "
                + EXCERPTS[3]["evidence_excerpt"]
            ),
        ),
        (
            "control_implications[0].significance",
            lambda p: headline_of(p).update(
                significance="Audit records matter for the 2025 audit cycle and for control owners reviewing logging evidence."
            ),
        ),
        (
            "control_implications[0].significance",
            lambda p: headline_of(p).update(significance="Short."),
        ),
        (
            "control_implications[3].significance",
            lambda p: headline_of(p, 3).update(
                significance="The firewall update bundles 41 changes, so owners should confirm patch status and record any accepted exception."
            ),
        ),
        (
            "control_implications[3].headline",
            lambda p: headline_of(p, 3).update(
                focus="CVE-2026-76418",
                headline="CVE-2026-76418 exposes perimeter firewall assurance gaps",
            ),
        ),
    ],
)
def test_historical_narrative_remains_readable_with_safe_diagnostics(field, mutate):
    plan = deepcopy(PLAN)
    mutate(plan)
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    validate_rendered_report(render_report_plan(parsed, SOURCES), parsed, SOURCES)
    warnings = narrative_warnings(parsed, SOURCES)
    assert any(warning.startswith(field + ":") for warning in warnings)
    for leaked in ("Microsoft", "CVE-2026", "30 days", "notify regulators", "2025"):
        assert all(leaked not in warning for warning in warnings)


def paragraph(plan, index=0):
    return plan["executive_brief"]["paragraphs"][index]


def test_narrative_markup_and_links_are_stripped_rather_than_refused():
    plan = deepcopy(PLAN)
    paragraph(plan)["text"] += " See the [advisory](https://example.com) **now**."
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    text = paragraph(parsed.as_json())["text"]
    assert not set(text) & set("[]*") and "example.com" not in text
    assert text.endswith("See the advisory now.")


@pytest.mark.parametrize(
    ("cited", "expected"), [([3, 5], [3]), ([], [3, 10, 12]), ([7, 3, 3], [3])]
)
def test_paragraph_citations_keep_only_supported_sources(cited, expected):
    plan = deepcopy(PLAN)
    paragraph(plan)["source_ids"] = cited
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    assert paragraph(parsed.as_json())["source_ids"] == expected


@pytest.mark.parametrize("paragraphs", [[], None, [{"text": ""}]])
def test_missing_summary_falls_back_to_an_application_summary(paragraphs):
    plan = deepcopy(PLAN)
    plan["executive_brief"]["paragraphs"] = paragraphs
    notes: list[str] = []
    parsed = parse_report_plan(json.dumps(plan), SOURCES, notes=notes)
    text = paragraph(parsed.as_json())["text"]
    assert text.startswith("This period's findings for control owners: Broadcom VMware ESX")
    assert any("application summary used" in note for note in notes)
    validate_rendered_report(render_report_plan(parsed, SOURCES), parsed, SOURCES)


def test_extra_paragraphs_and_duplicates_are_trimmed():
    plan = deepcopy(PLAN)
    plan["executive_brief"]["paragraphs"] = plan["executive_brief"]["paragraphs"] * 2
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    assert [row["text"] for row in parsed.as_json()["executive_brief"]["paragraphs"]] == [
        row["text"] for row in PLAN["executive_brief"]["paragraphs"]
    ]


def test_unverifiable_findings_are_dropped_and_the_rest_publish():
    plan = deepcopy(PLAN)
    plan["control_implications"][1][
        "evidence_excerpt"
    ] = "An invented passage that never appeared in the cited article at all."
    plan["control_implications"][2]["control_id"] = "invented_control"
    plan["control_implications"][3]["priority"] = "urgent"
    notes: list[str] = []
    parsed = parse_report_plan(json.dumps(plan), SOURCES, notes=notes)
    assert [row["source_ids"][0] for row in parsed.as_json()["control_implications"]] == [3, 1]
    assert parsed.as_json()["control_implications"][1]["priority"] == "medium"
    assert sum("(dropped)" in note for note in notes) == 2
    assert all("invented passage" not in note for note in notes)
    paragraph_ids = [row["source_ids"] for row in parsed.as_json()["executive_brief"]["paragraphs"]]
    assert paragraph_ids == [[3], [1]]


def test_report_is_refused_only_when_no_evidence_survives():
    plan = deepcopy(PLAN)
    for row in plan["control_implications"]:
        row["evidence_excerpt"] = "An invented passage that never appeared in any cited article."
    with pytest.raises(ReportQualityError) as error:
        parse_report_plan(json.dumps(plan), SOURCES)
    message = str(error.value)
    assert message.startswith("control_implications[0] source_id=3")
    assert "evidence_excerpt:" in message and "invented passage" not in message


def test_missing_narrative_fields_receive_application_fallbacks():
    plan = deepcopy(PLAN)
    del plan["control_implications"][0]["headline"]
    plan["control_implications"][0]["significance"] = ""
    plan["control_implications"][0]["focus"] = ""
    plan["unexpected"] = "ignored"
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    row = parsed.as_json()["control_implications"][0]
    assert row["focus"] == "The U.S. Cybersecurity and Infrastructure Security"
    assert row["headline"] == row["focus"]
    assert row["significance"].startswith("Assess whether monitoring coverage")
    assert "unexpected" not in parsed.as_json()


@pytest.mark.parametrize(
    "duty",
    [
        "Operators must review logging coverage.",
        "Affected organizations are legally required to notify regulators.",
        "Affected organizations are required to notify regulators.",
        "Operators shall notify regulators of the intrusion.",
        "Operators have to notify regulators of the intrusion.",
        "Notification is required by law for affected operators.",
        "Operators are obliged to notify regulators.",
        "Affected firms need to notify regulators within the week.",
        "Reporting to regulators follows for affected operators.",
        "Operators should comply with the updated guidance.",
        "Logging coverage is required for affected operators.",
    ],
)
def test_obligation_language_is_permitted_only_when_its_source_uses_it(duty):
    plan = deepcopy(PLAN)
    sources = deepcopy(SOURCES)
    paragraph(plan)["text"] += " " + duty
    parsed = parse_report_plan(json.dumps(plan), sources)
    assert any("obligation" in warning for warning in narrative_warnings(parsed, sources))
    sources[2]["snippet"] += " " + duty
    parsed = parse_report_plan(json.dumps(plan), sources)
    assert not any("obligation" in warning for warning in narrative_warnings(parsed, sources))


def test_identical_syndicated_findings_still_share_one_entry():
    plan = deepcopy(PLAN)
    sources = deepcopy(SOURCES)
    duplicate = deepcopy(sources[2])
    duplicate["url"] = "https://example.com/syndicated-esx"
    sources[4] = duplicate  # an unselected source slot keeps the list within twelve
    twin = deepcopy(plan["control_implications"][0])
    twin["source_ids"] = [5]
    plan["control_implications"].append(twin)
    body = render_report_plan(parse_report_plan(json.dumps(plan), sources), sources)
    assert len(finding_blocks(body)) == 4
    assert (
        body.count(EXCERPTS[3]["evidence_excerpt"].replace("(", "&#40;").replace(")", "&#41;")) == 1
    )
    assert "https://example.com/syndicated-esx" in finding_blocks(body)[0]


def test_historical_v5_publication_still_validates_exactly():
    fixture = FIXTURES / "report-v5-2026-10-29"
    markdown = (fixture / "report.md").read_text()
    body = markdown[markdown.index("## Executive Summary") :].strip()
    assert (
        render_report_plan(
            load_report_plan(V5["report_plan"], SOURCES, contract_version=5),
            SOURCES,
            include_digest=True,
        )
        == body
    )
    validate_rendered_report(
        body,
        load_report_plan(V5["report_plan"], SOURCES, contract_version=5),
        SOURCES,
        include_digest=True,
    )
    checker = runpy.run_path(
        str(Path(__file__).resolve().parents[2] / "scripts/check_site_report.py")
    )
    builder = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/build_site.py"))
    checker["validate_evidence_manifest"](
        markdown, builder["report_fields"](markdown), json.dumps(V5)
    )
    assert builder["review_map_rows"](markdown, V5)
    upgraded = parse_report_plan(json.dumps(V5["report_plan"]), SOURCES)
    assert set(upgraded.as_json()["executive_brief"]) == {"paragraphs"}
    assert all(row["headline"] for row in upgraded.as_json()["control_implications"])


def test_response_format_requests_bounded_narrative_fields():
    schema = report_plan_response_format()["json_schema"]["schema"]
    finding_schema = schema["properties"]["control_implications"]["items"]
    assert {"headline", "significance"} <= set(finding_schema["required"])
    brief = schema["properties"]["executive_brief"]
    assert brief["required"] == ["paragraphs"]
    paragraph = brief["properties"]["paragraphs"]
    assert paragraph["minItems"] == 1 and paragraph["maxItems"] == 2
    assert paragraph["items"]["additionalProperties"] is False


def test_generator_requests_grounded_narrative_for_control_owners():
    from services.model_service import GRCModelService

    service = GRCModelService.__new__(GRCModelService)
    system = service._get_report_system_prompt()
    assert "compliance, risk, audit and control owners" in system
    assert "not how an exploit works" in system
    prompt = service._create_report_prompt({"source_evidence": SOURCES[:2]}, {})
    for requirement in (
        "executive_brief",
        "paragraphs",
        "one or two",
        "headline",
        "significance",
        "begins with the exact focus text",
        "Do not write CVE identifiers or CVSS scores",
        "Never address the reader as you",
        "Every figure, acronym and capitalized name",
        "industry_impacts must be empty",
        "Do not default every finding to high",
    ):
        assert requirement in prompt
    assert "decision_frame" not in prompt


@pytest.mark.parametrize(
    ("claim", "rule"),
    [
        ("The intrusions exposed 2.0 million customer records.", "figure"),
        ("The intrusions exposed two million customer records.", "figure"),
        ("Losses reached several percent of revenue for affected operators.", "figure"),
        ("January brings a new review cycle for affected owners.", "entity"),
        ("Thursday marked the start of a broader campaign against operators.", "entity"),
    ],
)
def test_application_vocabulary_and_sentence_openings_cannot_authorize_claims(claim, rule):
    plan = deepcopy(PLAN)
    plan["executive_brief"]["paragraphs"][0]["text"] += " " + claim
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    assert any(rule in warning for warning in narrative_warnings(parsed, SOURCES))


def test_month_named_in_a_cited_source_remains_usable_at_a_sentence_start():
    plan = deepcopy(PLAN)
    plan["executive_brief"]["paragraphs"][0]["source_ids"] = [3, 10]
    plan["executive_brief"]["paragraphs"][0][
        "text"
    ] += " February is when the exploited Catalyst SD-WAN flaw was fixed."
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    assert not any("entity" in warning for warning in narrative_warnings(parsed, SOURCES))


def test_focus_differing_only_in_case_or_typography_is_normalized_to_the_excerpt():
    plan = deepcopy(PLAN)
    plan["control_implications"][0]["focus"] = "broadcom vmware esx"
    plan["control_implications"][1].update(
        focus="organization’s SD-WAN  network",
        headline="Organization’s SD-WAN  network keys are copied by KeyDrift malware",
    )
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    assert parsed.as_json()["control_implications"][0]["focus"] == "Broadcom VMware ESX"
    assert parsed.as_json()["control_implications"][1]["focus"] == "organization's SD-WAN network"
    assert (
        parsed.as_json()["control_implications"][1]["headline"]
        == "Organization's SD-WAN network keys are copied by KeyDrift malware"
    )
    body = render_report_plan(parsed, SOURCES)
    validate_rendered_report(body, parsed, SOURCES)


@pytest.mark.parametrize(
    ("focus", "reason"),
    [
        ("Cisco SD-WAN controllers", "absent from the excerpt"),
        ("Cisco SD-WAN", "not as one contiguous phrase"),
    ],
)
def test_focus_mismatch_becomes_a_label_now_and_is_classified_for_history(focus, reason):
    plan = deepcopy(PLAN)
    plan["control_implications"][1].update(focus=focus, headline=focus + " exposes keys")
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    assert parsed.as_json()["control_implications"][1]["focus"] == focus
    historical = deepcopy(V5["report_plan"])
    row = next(row for row in historical["control_implications"] if row["source_ids"] == [10])
    row["focus"] = focus
    with pytest.raises(ReportQualityError) as error:
        parse_report_plan(json.dumps(historical), SOURCES, contract_version=5)
    message = str(error.value)
    assert "focus:" in message and reason in message
    assert "controllers" not in message and "Cisco" not in message


def test_entity_diagnostic_tells_the_retry_how_to_fix_it():
    plan = deepcopy(PLAN)
    plan["executive_brief"]["paragraphs"][1][
        "text"
    ] += " Broadcom VMware ESX hosts face similar review."
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    warnings = narrative_warnings(parsed, SOURCES)
    assert any(
        w.startswith("executive_brief.paragraphs[1]") and "source_ids" in w for w in warnings
    )
    plan["executive_brief"]["paragraphs"][1]["source_ids"].append(3)
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    assert not any(
        w.startswith("executive_brief.paragraphs[1]") for w in narrative_warnings(parsed, SOURCES)
    )


@pytest.mark.parametrize("bad", [[], {}, ["high"], {"level": "high"}, 3])
def test_non_string_priority_and_origin_never_escape_as_type_errors(bad):
    plan = deepcopy(PLAN)
    plan["control_implications"][0].update(priority=bad, evidence_origin=bad)
    plan["control_implications"][1].update(control_id=bad, focus=bad, headline=bad)
    plan["executive_brief"]["paragraphs"][0].update(source_ids=bad)
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    first = parsed.as_json()["control_implications"][0]
    assert first["priority"] == "medium" and first["evidence_origin"] == "summary"
    assert [row["source_ids"][0] for row in parsed.as_json()["control_implications"]] == [3, 12, 1]


def _synthetic_source(excerpt: str) -> list[dict[str, Any]]:
    return [
        {
            "title": "Operational governance notice",
            "url": "https://example.com/notice",
            "snippet": excerpt,
            "digest_url": "https://digest.example/archive/2026-12-05/#notice",
            "cves": [],
            "article_evidence": [
                {
                    "origin": "summary",
                    "text": excerpt,
                    "extraction_version": 1,
                    "raw_text": excerpt,
                }
            ],
        }
    ]


def _synthetic_plan(focus: str, excerpt: str, headline: str) -> dict[str, Any]:
    return {
        "regulatory_changes": [],
        "industry_impacts": [],
        "executive_brief": {
            "paragraphs": [
                {
                    "text": (
                        "Control owners should review the reported operational conditions and "
                        "confirm whether affected configurations exist in their environment before "
                        "adopting a remediation priority or scheduling follow-up assurance work."
                    ),
                    "source_ids": [1],
                }
            ]
        },
        "control_implications": [
            {
                "control_id": "change_management",
                "priority": "medium",
                "source_ids": [1],
                "focus": focus,
                "evidence_origin": "summary",
                "evidence_excerpt": excerpt,
                "headline": headline,
                "significance": (
                    "This development affects operational control assumptions that service owners "
                    "rely on during routine reviews. Accountable owners should confirm whether "
                    "the reported conditions apply locally."
                ),
            }
        ],
    }


@pytest.mark.parametrize(
    ("excerpt", "focus", "raw_headline", "expected_headline", "check_warnings"),
    [
        (
            "Operators reported that authorized changes gone wrong caused major outages across critical sectors.",
            "authorized changes",
            "authorized changes gone wrong cause major outages across sectors",
            "Authorized changes gone wrong cause major outages across sectors",
            True,
        ),
        (
            "Guidance notes that post-quantum cryptography transitions require inventory planning across enterprise services.",
            "post-quantum cryptography",
            "post-quantum cryptography transitions require inventory planning",
            "Post-quantum cryptography transitions require inventory planning",
            True,
        ),
        (
            "Investigators found an organization's gateway configuration lacked post-change validation checks.",
            "organization's gateway configuration",
            "organization's gateway configuration lacks post-change validation",
            "Organization's gateway configuration lacks post-change validation",
            True,
        ),
        (
            "Operators reported that authorized changes gone wrong caused major outages across critical sectors.",
            "authorized changes",
            "",
            "Authorized changes",
            False,
        ),
    ],
)
def test_finding_headlines_capitalize_lowercase_prose_while_keeping_verbatim_focus(
    excerpt, focus, raw_headline, expected_headline, check_warnings
):
    sources = _synthetic_source(excerpt)
    plan = _synthetic_plan(focus, excerpt, raw_headline)
    parsed = parse_report_plan(json.dumps(plan), sources)
    row = parsed.as_json()["control_implications"][0]
    assert row["focus"] == focus
    assert row["headline"] == expected_headline
    body = render_report_plan(parsed, sources)
    validate_rendered_report(body, parsed, sources)
    if check_warnings:
        assert not any(".headline:" in w for w in narrative_warnings(parsed, sources))
        # Existing stored plans with lowercase headlines still validate unchanged on load.
        stored = load_report_plan(plan, sources)
        assert stored.control_implications[0].headline == raw_headline


@pytest.mark.parametrize("token", ["iOS", "macOS", "eBPF", "vSphere", "mTLS", "x509", "k8s"])
def test_finding_headlines_preserve_brand_and_technical_opening_tokens(token):
    excerpt = (
        f"Security teams reported that {token} deployments require configuration validation "
        "after routine updates."
    )
    sources = _synthetic_source(excerpt)
    headline = f"{token} deployments require configuration validation after updates"

    parsed = parse_report_plan(json.dumps(_synthetic_plan(token, excerpt, headline)), sources)
    row = parsed.as_json()["control_implications"][0]
    assert row["focus"] == token
    assert row["headline"] == headline
    assert not any(".headline:" in w for w in narrative_warnings(parsed, sources))

    fallback = parse_report_plan(json.dumps(_synthetic_plan(token, excerpt, "")), sources)
    fallback_row = fallback.as_json()["control_implications"][0]
    assert fallback_row["focus"] == token
    assert fallback_row["headline"] == token

    mangled = token.upper()
    mangled_headline = f"{mangled} deployments require configuration validation after updates"
    normalized = parse_report_plan(
        json.dumps(_synthetic_plan(mangled, excerpt, mangled_headline)), sources
    )
    norm_row = normalized.as_json()["control_implications"][0]
    assert norm_row["focus"] == token
    assert norm_row["headline"] == headline
    assert not any(".headline:" in w for w in narrative_warnings(normalized, sources))


def test_generation_rejects_an_unsupported_figure_after_retry(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from services.model_service import GRCModelService

    plan = deepcopy(PLAN)
    paragraph(plan)["text"] = "The incident affected 987654 accounts"
    service = GRCModelService.__new__(GRCModelService)
    calls = []

    async def generate(**kwargs):
        calls.append(kwargs["title"])
        return SimpleNamespace(text=json.dumps(plan), resolved_model="fixture")

    monkeypatch.setattr(service, "_invoke", generate)
    result = asyncio.run(service.generate_grc_report({"source_evidence": SOURCES}, {}))
    assert len(calls) == 2
    assert result.report_plan is None
    assert "987654" not in result.content
    assert "figure absent" in result.failure_reason


def test_style_advice_does_not_mask_or_block_grounding():
    plan = deepcopy(PLAN)
    paragraph(plan)["text"] = "Review the control evidence"
    parsed = parse_report_plan(json.dumps(plan), SOURCES)
    assert narrative_warnings(parsed, SOURCES)
    validate_narrative_grounding(parsed, SOURCES)
    for field in ("headline", "significance"):
        changed = deepcopy(plan)
        headline_of(changed)[field] = "Review 987654 records"
        with pytest.raises(ReportQualityError, match="figure absent"):
            validate_narrative_grounding(parse_report_plan(json.dumps(changed), SOURCES), SOURCES)
