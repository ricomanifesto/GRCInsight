"""Cryptographic governance, CNSA 2.0, and PKI root-store signal detection."""

from datetime import datetime, timezone

import pytest

from core.article_selection import local_overrides, workflow_selected
from core.entities import (
    detect_risk_categories,
    extract_frameworks,
    extract_regulatory_bodies,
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


def test_hot_path_entity_analysis_uses_precompiled_patterns_without_recompiling(monkeypatch):
    import core.entities as entities_mod

    compile_calls = 0
    escape_calls = 0
    real_compile = entities_mod.re.compile
    real_escape = entities_mod.re.escape

    def counting_compile(*args, **kwargs):
        nonlocal compile_calls
        compile_calls += 1
        return real_compile(*args, **kwargs)

    def counting_escape(*args, **kwargs):
        nonlocal escape_calls
        escape_calls += 1
        return real_escape(*args, **kwargs)

    monkeypatch.setattr(entities_mod.re, "compile", counting_compile)
    monkeypatch.setattr(entities_mod.re, "escape", counting_escape)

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
    ] * 5  # 25 diverse articles

    results = [entities_mod.analyze_article_grc_content(item) for item in articles]

    assert compile_calls == 0
    assert escape_calls == 0
    assert len(results) == 25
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
