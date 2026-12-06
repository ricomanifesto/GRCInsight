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
