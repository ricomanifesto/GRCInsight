"""Cryptographic governance, CNSA 2.0, and PKI root-store signal detection."""

from datetime import datetime, timezone

import pytest

from core.article_selection import local_overrides, workflow_selected
from core.entities import (
    analyze_article_grc_content,
    detect_risk_categories,
    extract_compliance_requirements,
    extract_frameworks,
    extract_industries,
    extract_regulations,
    extract_regulatory_bodies,
    extract_risk_levels,
)
from models.api import ArticleInput


def _article(title: str, content: str) -> ArticleInput:
    return ArticleInput(
        title=title,
        url="https://example.com/advisory",
        published=datetime(2026, 12, 5, tzinfo=timezone.utc),
        summary="",
        content=content,
    )


@pytest.mark.parametrize(
    (
        "title",
        "content",
        "expected_frameworks",
        "expected_bodies",
        "expected_categories",
        "expected_overrides",
    ),
    [
        (
            "CNSA 2.0 transition milestones",
            (
                "Systems adopting CNSA 2.0 move to FIPS 203 (ML-KEM), FIPS 204 (ML-DSA), "
                "FIPS 205 (SLH-DSA), and NIST SP 800-208."
            ),
            {
                "CNSA 2.0",
                "FIPS 203",
                "ML-KEM",
                "FIPS 204",
                "ML-DSA",
                "FIPS 205",
                "SLH-DSA",
                "NIST SP 800-208",
            },
            {"NIST"},
            {"Cryptography and PKI governance"},
            (True, True),
        ),
        (
            "NSA advisory PP-26-4956 on CNSA Suite 2.0",
            "NSA outlines stateful LMS/XMSS signature selection aligned with SP 800-208.",
            {"CNSA Suite 2.0", "SP 800-208"},
            {"NSA"},
            {"Cryptography and PKI governance", "Regulatory and enforcement activity"},
            (True, True),
        ),
        (
            "NSA PP-26-4956 guidance on stateful signatures",
            "NSA published cryptographic operational guidance for stateful LMS/XMSS keys.",
            set(),
            {"NSA"},
            {"Cryptography and PKI governance", "Regulatory and enforcement activity"},
            (True, True),
        ),
        (
            "Browser root store distrusts legacy keys",
            (
                "CA/Browser Forum timeline updates certificate authority root store trust "
                "for ECDSA P-256 certificates."
            ),
            set(),
            {"CA/Browser Forum"},
            {"Cryptography and PKI governance"},
            (True, True),
        ),
        (
            "Post-quantum root store migration schedule",
            "Major browsers retire a legacy certificate authority during post-quantum rollouts.",
            set(),
            set(),
            {"Cryptography and PKI governance"},
            (False, True),
        ),
    ],
)
def test_cryptographic_standards_and_pki_signals_trigger_local_overrides(
    title,
    content,
    expected_frameworks,
    expected_bodies,
    expected_categories,
    expected_overrides,
):
    article = _article(title, content)
    text = f"{title}\n{content}"
    assert expected_frameworks <= set(extract_frameworks(text))
    assert expected_bodies <= set(extract_regulatory_bodies(text))
    assert expected_categories <= set(detect_risk_categories(text))
    entity, risk = local_overrides(article)
    assert (entity, risk) == expected_overrides
    assert workflow_selected(entity=entity, risk=risk, model=False) is True


@pytest.mark.parametrize(
    ("title", "content"),
    [
        (
            "Kansas bank transaction update",
            "A routine bank transaction in Kansas caused no sensation after compensation checks.",
        ),
        (
            "Seasonal allergy label notes",
            "Pharmacists compared common NSAID packaging labels ahead of spring demand.",
        ),
        (
            "Template identifier catalog",
            "Inventory lists FIPS 2030 and ASP 800-2080 alongside XML-KEM and HTML-DSA templates.",
        ),
        (
            "Local market opening",
            "A neighborhood beetroot store opened beside a solar energy source.",
        ),
    ],
)
def test_cryptographic_and_agency_signals_avoid_substring_false_positives(title, content):
    article = _article(title, content)
    text = f"{title}\n{content}"
    assert extract_frameworks(text) == []
    assert extract_regulatory_bodies(text) == []
    assert detect_risk_categories(text) == []
    assert local_overrides(article) == (False, False)


def test_hot_path_entity_analysis_extracts_grc_content():
    import core.entities as entities_mod

    articles = [
        {
            "title": "SEC enforces SOX Section 404 internal controls",
            "summary": "High risk disclosure for banking under ISO 27001:2022.",
            "content": "SEC and PCAOB noted mandatory disclosure and audit requirement gaps.",
        },
        {
            "title": "GDPR Article 33 breach notification update",
            "summary": "ICO and CNIL review privacy policy and data protection controls.",
            "content": "Healthcare and financial services face critical risk under NIST CSF.",
        },
        {
            "title": "PCI DSS v4.0 assessment for retail",
            "summary": "SOC 2 Type II monitoring controls and access controls reviewed.",
            "content": "Risk level: medium with significant impact on retail operations.",
        },
        {
            "title": "CISA and NIST publish SP 800-208 post-quantum update",
            "summary": "CNSA 2.0 adoption of FIPS 203 ML-KEM and ML-DSA.",
            "content": "Government and telecommunications plan incident response.",
        },
        {
            "title": "Routine garden show schedule",
            "summary": "Local growers shared seasonal planting notes.",
            "content": "Rain is expected over the weekend near the river trail.",
        },
    ]

    results = [entities_mod.analyze_article_grc_content(item) for item in articles]

    assert results[0]["has_grc_content"] is True
    assert "SOX Section 404" in results[0]["regulations"]
    assert "ISO 27001:2022" in results[0]["frameworks"]
    assert "SEC" in results[0]["regulatory_bodies"]
    assert "PCAOB" in results[0]["regulatory_bodies"]
    assert "Banking" in results[0]["industries"]
    assert "Audit Requirement" in results[0]["compliance_requirements"]
    assert any(r["level"] == "High" for r in results[0]["risk_levels"])
    assert results[1]["has_grc_content"] is True
    assert "GDPR Article 33" in results[1]["regulations"]
    assert "ICO" in results[1]["regulatory_bodies"]
    assert results[4]["has_grc_content"] is False
    assert results[4]["regulations"] == []
    assert results[4]["frameworks"] == []
    assert results[4]["regulatory_bodies"] == []


def _has_grc_content(text: str) -> bool:
    return analyze_article_grc_content({"title": text, "summary": ""})["has_grc_content"]


@pytest.mark.parametrize(
    "text",
    [
        "Clicky mechanical keyboard on sale",
        "Blackboard paint for the kitchen",
        "Shared clipboard and dashboard themes",
        "Browse the photo directory",
        "Two houses isolated by snow",
        "Museum exhibit gets a new episode",
        "Mark notes with an asterisk",
        "Opera auditions fill the auditorium",
        "New episode on garrisons in Afghanistan",
        "PCIe slot layout for gamers",
        "Weekend trip to Lucerne in spring",
        "Museum night in the city of Basel",
        "Theatre group earns plaudits",
        "Brisk trade at the frisky puppy stall",
        "Surfboarding season opens",
        "Bioethanol pump opens",
    ],
)
def test_words_that_only_contain_a_grc_term_are_not_grc_content(text):
    assert _has_grc_content(text) is False


@pytest.mark.parametrize(
    "text",
    [
        "Risks grow",
        "Boardroom dispute",
        "Subcommittee report",
        "Policymakers meet",
        "Deregulatory agenda for AI announced",
        "Auditees refuse",
        "Hiring a vCISO for small firms",
        "NISTCSF mapping",
        "#third_party_risk survey",
        "Joint security advisory",
        # These hold a term only by accident, but they are often enforcement news.
        "Federal Aviation Administration fines Boeing",
        "Communications ministry fines search firm",
        "Administrative law judge upholds fine on broker",
        "EU supervisors designate critical ICT providers",
        "Proxy advisors sue Texas over new law",
        "Market admin gets nine years in prison",
        "Airline adopts poison pill to fend off takeover",
        "Benchmark administrators face new EU regime",
        "Exchange fined for disorderly trading",
        "Investors oppose over-boarded chairs",
        "21CFR Section 11 deadline nears",
        "Investors vote against overboarded chairs",
        "Banks rebuild client onboarding after fines",
        "MiFID III: what brokers should expect",
        "Brokers fined for MiFID infringements",
        "UK delays Basel implementation by a year",
        "Lenders push back on Basel\nIndustry groups object",
        "US scales back Basel | Banking news",
        "Which SOC 2 type is right for a startup",
        "SOC 2 Type III explained",
        "Starboard wins three seats at drug maker",
        "Colorado passes neurodata protection law",
        # An unrelated word does not hide a term beside it.
        "Keyboard maker's board resigns",
        "Directory audit published",
    ],
)
def test_a_term_inside_any_other_word_is_still_grc_content(text):
    assert _has_grc_content(text) is True


def test_a_word_containing_a_grc_term_does_not_override_a_model_rejection():
    article = _article("Clicky keyboard on sale", "An asterisk marks isolated directory listings.")
    entity, risk = local_overrides(article)
    assert workflow_selected(entity=entity, risk=risk, model=False) is False


@pytest.mark.parametrize(
    "title",
    [
        "EU policymakers agree AI liability law",
        "Insurer tells policyholders of record exposure",
        "Unaudited AI models used in lending",
        "Bank fined for misreporting trades",
        "Supervisory authorities fine retailer",
        "Agencies publish deregulatory agenda for AI rules",
        "Small firms hire a vCISO",
        "Remote administration advisory",
    ],
)
def test_a_governance_compound_keeps_an_article_the_model_rejects(title):
    entity, risk = local_overrides(_article(title, ""))
    assert (entity, risk) == (True, False)
    assert workflow_selected(entity=entity, risk=risk, model=False) is True


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Basel III and MiFID II rules", ["BASEL III", "MIFID II"]),
        ("A SOC 2 Type II report", ["SOC 2 TYPE II"]),
        ("A SOC 2 Type I report", ["SOC 2 TYPE I"]),
        ("Offices in Basel include a museum", []),
    ],
)
def test_framework_levels_are_read_as_whole_numerals(text, expected):
    assert [item.upper() for item in extract_frameworks(text)] == expected


def test_retail_is_not_read_from_inside_another_word():
    assert extract_industries("Firetail nesting season") == []
    assert extract_industries("A retailer closed") == ["Retail"]


def test_regulation_type_is_read_as_a_whole_numeral():
    (found,) = extract_regulations("SOC 2 Type II report")
    assert found.split()[-1] == "II"
    assert extract_regulations("SOC 2 Type Investigation") == []


def test_risk_levels_and_requirements_are_not_read_from_inside_other_words():
    assert extract_risk_levels("An insignificant risk and a flow risk") == []
    assert [item["level"] for item in extract_risk_levels("Significant risks remain")] == [
        "Significant"
    ]
    assert extract_compliance_requirements("Annual risk assessments") == ["Risk Assessment"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Phone accessories", []),
        ("Convicted as an accessory to fraud", ["Identity and access security"]),
        ("Flawless finish", []),
        ("Accessing accounts", ["Identity and access security"]),
        ("Patches released", ["Vulnerability and patch management"]),
        ("Patchwork of state AI laws grows", ["Vulnerability and patch management"]),
        ("Patchwork hackers target ministries", ["Vulnerability and patch management"]),
        ("Flaws found", ["Vulnerability and patch management"]),
    ],
)
def test_risk_categories_skip_other_words_with_the_same_opening(text, expected):
    assert detect_risk_categories(text) == expected
