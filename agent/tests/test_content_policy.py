"""Tagged virtual-event promotions are excluded before analysis; ordinary reporting is kept."""

import asyncio

import pytest

from core import workflow as workflow_mod
from core.content_policy import contains_virtual_event
from models.api import GRCAnalysisConfig

MARKERS = (
    "[Virtual Event]",
    "[vIrTuAl eVeNt]",
    "[ \tVirtual\n Event \n]",
    "&#91;Virtual&#32;Event&#93;",
    "&amp;#91;Virtual&amp;nbsp;Event&amp;#93;",
    r"\[Virtual Event\]",
    r"&#92;[Virtual Event&#92;]",
    "[<strong>Virtual</strong><br>Event]",
    r"\\[Virtual Event\\]",
    "\\[Virtual\\\nEvent\\]",
    "[**Virtual** Event]",
    r"\[**Virtual** Event\]",
)


@pytest.mark.parametrize("marker", MARKERS)
def test_bracketed_promotion_marker_is_recognized_in_every_encoding(marker):
    assert contains_virtual_event(f"{marker} Register for our webinar")
    assert contains_virtual_event({"title": "Webinar", "description": f"Join us {marker}"})


@pytest.mark.parametrize(
    "text",
    [
        "NIST guidance for security teams attending virtual events.",
        "Attackers targeted a Virtual Event platform used by insurers.",
        "[Virtual] Event review",
    ],
)
def test_ordinary_event_related_reporting_is_not_excluded(text):
    assert not contains_virtual_event(text)
    assert not contains_virtual_event(None)


def test_workflow_skips_tagged_promotions_before_analysis(monkeypatch):
    analyzed = []

    async def fake_fetch_feed(_feed_url):
        return {
            "title": "SentryDigest",
            "link": "https://example.com/",
            "last_updated": "Thu, 20 Mar 2026 01:00:00 GMT",
            "entries": [
                {
                    "title": "CISA issues gateway guidance",
                    "link": "https://example.com/guidance",
                    "description": "Compliance controls for gateways.",
                    "published": "Thu, 20 Mar 2026 00:00:00 GMT",
                    "content": "CISA compliance guidance for regulated teams.",
                },
                {
                    "title": "Compliance summit webinar",
                    "link": "https://example.com/webinar",
                    "description": "&#91;Virtual Event&#93; Register now.",
                    "published": "Thu, 20 Mar 2026 00:00:00 GMT",
                    "content": "Join our compliance summit.",
                },
            ],
        }

    async def fake_enrich_articles(articles):
        analyzed.extend(article.url for article in articles)
        return articles

    class Unavailable:
        def __init__(self, *args, **kwargs):
            raise ValueError("model unavailable")

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich_articles)
    monkeypatch.setattr(workflow_mod, "GRCModelService", Unavailable)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint("https://example.com/feed.xml", GRCAnalysisConfig())
    )

    assert analyzed == ["https://example.com/guidance"]
    assert response.metadata is not None and response.metadata.article_count == 1
    assert all(
        source["url"] != "https://example.com/webinar"
        for source in response.metadata.source_articles
    )


def test_contains_virtual_event_skips_html_parser_for_clean_and_html_free_inputs(monkeypatch):
    from core import content_policy

    parser_feeds = 0
    real_feed = content_policy._VisibleText.feed

    def counting_feed(self, data):
        nonlocal parser_feeds
        parser_feeds += 1
        return real_feed(self, data)

    monkeypatch.setattr(content_policy._VisibleText, "feed", counting_feed)

    clean_fixture = {
        "sources": [
            {
                "id": "src-1",
                "title": "CISA Adds Critical Gateway Vulnerability to KEV",
                "url": "https://thehackernews.com/2026/12/critical-gateway-flaw.html",
                "snippet": "Read [ISO 27001](https://example.com/iso) controls for virtual event platforms.",
            },
            {
                "id": "src-2",
                "title": "Short title",
                "url": "https://bleepingcomputer.com/news/security/patch-release/",
                "snippet": "Virtual Event prose without brackets and [CVE-2026-1234] notes.",
            },
        ],
        "control_implications": [
            {
                "control_id": "vulnerability_management",
                "focus": "Edge gateways",
                "priority": "high",
            },
            {
                "control_id": "access_management",
                "focus": "Admin MFA [review]",
                "priority": "medium",
            },
        ],
    }

    assert contains_virtual_event(clean_fixture) is False
    assert parser_feeds == 0

    # HTML-free positive cases also bypass HTMLParser while matching accurately.
    for plain_positive in (
        "[Virtual Event] Register now",
        r"\[Virtual Event\] Webinar",
        "[**Virtual** _Event_] Briefing",
        "[V\u0131rtual Event] Regional briefing",
    ):
        assert contains_virtual_event(plain_positive) is True
    assert parser_feeds == 0

    # Entity-encoded and HTML-tagged positive cases still invoke HTMLParser and match.
    for html_or_entity_positive in (
        "&#91;Virtual Event&#93; Register",
        "&amp;#91;Virtual Event&amp;#93; Register",
        "<span>[Virtual</span> Event] Register",
    ):
        assert contains_virtual_event(html_or_entity_positive) is True
    assert parser_feeds == 3
