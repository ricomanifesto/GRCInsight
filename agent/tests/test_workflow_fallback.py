import asyncio
from contextlib import asynccontextmanager
import socket

import httpx
import pytest

from config.settings import settings
from core import workflow as workflow_mod
from models.api import GRCAnalysisConfig
from services.model_service import GRCReportGeneration
from services.rss_service import RSSService


@pytest.fixture
def public_feed_dns(monkeypatch):
    async def resolve(_loop, _host, port, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(asyncio.BaseEventLoop, "getaddrinfo", resolve)


class StaticFeedAsyncClient:
    response_text = ""

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return None

    @asynccontextmanager
    async def stream(self, *args, **kwargs):
        yield httpx.Response(200, text=type(self).response_text)


def test_run_grc_analysis_endpoint_falls_back_when_model_is_unavailable(monkeypatch):
    async def fake_fetch_feed(_feed_url):
        return {
            "title": "Test Feed",
            "link": "https://digest.example/",
            "last_updated": "Thu, 20 Mar 2026 01:00:00 GMT",
            "entries": [
                {
                    "title": "CISA orders vendors to strengthen compliance controls",
                    "link": "https://example.com/article",
                    "description": "Regulatory compliance and risk management update",
                    "published": "Thu, 20 Mar 2026 00:00:00 GMT",
                    "content": "CISA issued new guidance for vendors covering compliance obligations and risk monitoring.",
                }
            ],
        }

    async def fake_enrich_articles(articles):
        return articles

    class FakeGRCModelService:
        def __init__(self, model_name=None, max_tokens=None, model_deadline=None):
            pass

        async def analyze_articles_for_grc(self, articles):
            return {
                "error": "Error code: 429 - insufficient_quota",
                "grc_articles": [],
                "summary": {
                    "total_articles": len(articles),
                    "grc_relevant_count": 0,
                },
                "analysis": {
                    "regulations_mentioned": [],
                    "frameworks_referenced": [],
                    "industries_affected": [],
                    "risk_categories": [],
                },
            }

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich_articles)
    monkeypatch.setattr(workflow_mod, "GRCModelService", FakeGRCModelService)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://example.com/feed.xml",
            GRCAnalysisConfig(),
        )
    )

    assert response.status == "completed"
    assert response.report is not None
    # Publication refuses every non-model report, so a refused run stores only
    # a short notice; the reason stays in metadata, never in the report body.
    content = response.report.content
    assert "no publishable report" in content
    assert "https://example.com/article" not in content
    assert "insufficient_quota" not in content
    assert "## " not in content
    assert content.startswith(f"# {response.report.title} - Unavailable\n")
    assert response.metadata is not None
    assert response.metadata.article_count == 1
    assert response.metadata.grc_article_count >= 1
    assert response.metadata.analysis_mode == "fallback"
    assert response.metadata.fallback_reason == "Model analysis unavailable"
    assert response.metadata.report_plan is None
    assert response.metadata.relevance_diagnostics is None


def test_run_grc_analysis_endpoint_marks_model_backed_reports(monkeypatch):
    async def fake_fetch_feed(_feed_url):
        return {
            "title": "",
            "link": "https://digest.example/",
            "last_updated": "Thu, 20 Mar 2026 01:00:00 GMT",
            "entries": [
                {
                    "title": "NIST publishes new control guidance",
                    "link": "https://example.com/nist",
                    "description": "Framework control update",
                    "published": "Thu, 20 Mar 2026 00:00:00 GMT",
                    "content": "NIST control guidance for regulated teams.",
                }
            ],
        }

    async def fake_enrich_articles(articles):
        return articles

    class FakeGRCModelService:
        def __init__(self, model_name=None, max_tokens=None, model_deadline=None):
            pass

        async def analyze_articles_for_grc(self, articles):
            return {
                "grc_articles": [{"title": articles[0].title, "url": articles[0].url}],
                "summary": {
                    "total_articles": len(articles),
                    "grc_relevant_count": 1,
                },
                "analysis": {
                    "regulations_mentioned": [],
                    "frameworks_referenced": ["NIST"],
                    "industries_affected": [],
                    "regulatory_bodies": ["NIST"],
                    "risk_categories": ["Control governance"],
                },
            }

        async def generate_grc_report(self, _analysis_results, _feed_data):
            return GRCReportGeneration(
                content="# Model-backed GRC Intelligence Report\n\n1) Executive Summary\n- Model output.",
                resolved_model="google/example-model",
            )

        def relevance_summary(self):
            return {"mode": "enabled", "route": "decision", "dropped_positions": 0}

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich_articles)
    monkeypatch.setattr(workflow_mod, "GRCModelService", FakeGRCModelService)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://example.com/feed.xml",
            GRCAnalysisConfig(),
        )
    )

    assert response.status == "completed"
    assert response.metadata is not None
    assert response.metadata.analysis_mode == "model"
    assert response.metadata.fallback_reason is None
    assert response.metadata.source_name == "Unknown Feed"
    assert response.metadata.source_url == "https://example.com/feed.xml"
    assert response.metadata.source_issue_date == "2026-03-20"
    assert response.metadata.source_issue_url == ("https://digest.example/archive/2026-03-20/")
    # Each report carries its own relevance evidence for the run summary.
    assert response.metadata.relevance_diagnostics == {
        "mode": "enabled",
        "route": "decision",
        "dropped_positions": 0,
    }
    assert response.metadata.analysis_period
    assert response.metadata.requested_model == "openrouter/nvidia/nemotron-3.5-lightning:free"
    assert response.metadata.resolved_model == "google/example-model"
    digest_url = workflow_mod._sentrydigest_item_url(
        "https://digest.example/", "2026-03-20", "https://example.com/nist"
    )
    assert response.metadata.source_articles == [
        {
            "title": "NIST publishes new control guidance",
            "url": "https://example.com/nist",
            "digest_url": digest_url,
            "cves": [],
            "snippet": "NIST publishes new control guidance Framework control update NIST control guidance for regulated teams.",
            "article_evidence": [
                {
                    "origin": "summary",
                    "text": "Framework control update",
                    "extraction_version": 1,
                    "raw_text": "Framework control update",
                },
                {
                    "origin": "content",
                    "text": "NIST control guidance for regulated teams.",
                    "extraction_version": 1,
                    "raw_text": "NIST control guidance for regulated teams.",
                },
            ],
            "effective_date_evidence": None,
        }
    ]


def test_run_grc_analysis_endpoint_rejects_router_alias_as_authorship(monkeypatch):
    async def fake_fetch_feed(_feed_url):
        return {
            "title": "Test Feed",
            "link": "https://digest.example/",
            "last_updated": "Thu, 20 Mar 2026 01:00:00 GMT",
            "entries": [
                {
                    "title": "NIST publishes new control guidance",
                    "link": "https://example.com/nist",
                    "description": "Framework control update",
                    "content": "NIST control guidance for regulated teams.",
                }
            ],
        }

    async def fake_enrich_articles(articles):
        return articles

    class FakeGRCModelService:
        def __init__(self, model_name=None, max_tokens=None, model_deadline=None):
            pass

        async def analyze_articles_for_grc(self, articles):
            return {
                "grc_articles": [{"title": articles[0].title, "url": articles[0].url}],
                "summary": {
                    "total_articles": len(articles),
                    "grc_relevant_count": 1,
                },
                "analysis": {},
            }

        async def generate_grc_report(self, _analysis_results, _feed_data):
            return GRCReportGeneration(
                content="## Executive Summary\nModel output.",
                resolved_model="openrouter/free",
            )

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich_articles)
    monkeypatch.setattr(workflow_mod, "GRCModelService", FakeGRCModelService)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://example.com/feed.xml",
            GRCAnalysisConfig(),
        )
    )

    assert response.status == "completed"
    assert response.metadata is not None
    assert response.metadata.analysis_mode == "fallback"
    assert response.metadata.resolved_model == ""
    assert "upstream model identity" in (response.metadata.fallback_reason or "")


def test_run_grc_analysis_endpoint_skips_entries_without_linked_evidence(monkeypatch):
    analyzed_titles = []
    generated_from_sources = []

    async def fake_fetch_feed(_feed_url):
        return {
            "title": "Test Feed",
            "link": "https://digest.example/",
            "last_updated": "Thu, 20 Mar 2026 01:00:00 GMT",
            "entries": [
                {"title": "Linkless item", "link": "", "content": "Cannot cite this."},
                {
                    "title": " Linked\n  item ",
                    "link": "/linked",
                    "content": "Can cite CVE-2026-12345 from this source.",
                },
                {
                    "title": "Unsafe URL",
                    "link": "https://example.com/bad path",
                    "content": "Cannot serialize this evidence URL.",
                },
                {
                    "title": "Duplicate title must not reach the model",
                    "link": "linked",
                    "content": "Duplicate coverage.",
                },
            ],
        }

    async def fake_enrich_articles(articles):
        return articles

    class FakeGRCModelService:
        def __init__(self, model_name=None, max_tokens=None, model_deadline=None):
            pass

        async def analyze_articles_for_grc(self, articles):
            analyzed_titles.extend(article.title for article in articles)
            return {
                "grc_articles": [
                    {"title": article.title, "url": article.url} for article in articles
                ],
                "summary": {
                    "total_articles": len(articles),
                    "grc_relevant_count": len(articles),
                },
                "analysis": {},
            }

        async def generate_grc_report(self, analysis_results, _feed_data):
            generated_from_sources.extend(analysis_results["source_evidence"])
            return GRCReportGeneration(
                content="1) Executive Summary\n- Model output.",
                resolved_model="google/example-model",
            )

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich_articles)
    monkeypatch.setattr(workflow_mod, "GRCModelService", FakeGRCModelService)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://example.com/feed.xml",
            GRCAnalysisConfig(),
        )
    )

    assert response.status == "completed"
    assert analyzed_titles == ["Linked item"]
    assert response.metadata is not None
    assert response.metadata.article_count == 1
    assert response.metadata.source_articles == [
        {
            "title": "Linked item",
            "url": "https://example.com/linked",
            "digest_url": workflow_mod._sentrydigest_item_url(
                "https://digest.example/",
                "2026-03-20",
                "https://example.com/linked",
            ),
            "cves": ["CVE-2026-12345"],
            "snippet": "Linked item Can cite CVE-2026-12345 from this source.",
            "article_evidence": [
                {
                    "origin": "content",
                    "text": "Can cite CVE-2026-12345 from this source.",
                    "extraction_version": 1,
                    "raw_text": "Can cite CVE-2026-12345 from this source.",
                }
            ],
            "effective_date_evidence": None,
        }
    ]
    assert response.metadata.source_articles == [
        {
            "title": source["title"],
            "url": source["url"],
            "digest_url": source["digest_url"],
            "cves": source["cves"],
            "snippet": source["snippet"],
            "article_evidence": source["article_evidence"],
            "effective_date_evidence": source["effective_date_evidence"],
        }
        for source in generated_from_sources
    ]


def test_run_grc_analysis_endpoint_passes_request_model_config(monkeypatch):
    captured_configs = []

    async def fake_fetch_feed(_feed_url):
        return {
            "title": "Test Feed",
            "link": "https://digest.example/",
            "last_updated": "Thu, 20 Mar 2026 01:00:00 GMT",
            "entries": [
                {
                    "title": "SEC updates cyber disclosure expectations",
                    "link": "https://example.com/sec",
                    "description": "Disclosure and risk governance update",
                    "published": "Thu, 20 Mar 2026 00:00:00 GMT",
                    "content": "SEC disclosure guidance for cyber governance and risk oversight.",
                }
            ],
        }

    async def fake_enrich_articles(articles):
        return articles

    class FakeGRCModelService:
        def __init__(self, model_name=None, max_tokens=None, model_deadline=None):
            captured_configs.append((model_name, max_tokens, model_deadline))

        async def analyze_articles_for_grc(self, articles):
            return {
                "grc_articles": [{"title": articles[0].title, "url": articles[0].url}],
                "summary": {
                    "total_articles": len(articles),
                    "grc_relevant_count": 1,
                },
                "analysis": {
                    "regulations_mentioned": ["SEC"],
                    "frameworks_referenced": [],
                    "industries_affected": ["Financial services"],
                    "regulatory_bodies": ["SEC"],
                    "risk_categories": ["Disclosure"],
                },
            }

        async def generate_grc_report(self, _analysis_results, _feed_data):
            return GRCReportGeneration(
                content="# Model-backed GRC Intelligence Report\n\n1) Executive Summary\n- Model output.",
                resolved_model="nvidia/nemotron-3-ultra-550b-a55b:free",
            )

    monkeypatch.setattr(workflow_mod.rss_service, "fetch_feed", fake_fetch_feed)
    monkeypatch.setattr(workflow_mod.rss_service, "enrich_articles", fake_enrich_articles)
    monkeypatch.setattr(workflow_mod, "GRCModelService", FakeGRCModelService)

    # Admit the request under its configured route, then verify the workflow
    # uses that validated input even when the server default differs.
    requested = "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free"
    with monkeypatch.context() as configured:
        configured.setattr(settings, "llm_model", requested)
        config = GRCAnalysisConfig(model=requested, max_tokens=4096)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://example.com/feed.xml",
            config,
            model_deadline=750.0,
        )
    )

    assert response.status == "completed"
    assert captured_configs == [(requested, 4096, 750.0)]


def test_rss_service_fetch_feed_survives_multiple_event_loops(monkeypatch, public_feed_dns):
    class LoopBoundAsyncClient:
        def __init__(self, *args, **kwargs):
            self.bound_loop = None

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_val, exc_tb):
            return None

        @asynccontextmanager
        async def stream(self, *args, **kwargs):
            current_loop = asyncio.get_running_loop()
            if self.bound_loop is None:
                self.bound_loop = current_loop
            elif self.bound_loop is not current_loop:
                raise RuntimeError("Event loop is closed")

            yield httpx.Response(
                200,
                text="""<?xml version="1.0" encoding="UTF-8"?>
                <rss version="2.0">
                    <channel>
                        <title>Test Feed</title>
                        <item>
                            <title>Test Article</title>
                            <link>https://example.com/article</link>
                            <description>Test summary</description>
                        </item>
                    </channel>
                </rss>""",
            )

    monkeypatch.setattr("services.public_fetch.httpx.AsyncClient", LoopBoundAsyncClient)

    service = RSSService()

    first_result = asyncio.run(service.fetch_feed("https://example.com/feed.xml"))
    second_result = asyncio.run(service.fetch_feed("https://example.com/feed.xml"))

    assert first_result["entry_count"] == 1
    assert second_result["entry_count"] == 1


def test_unrecoverable_malformed_feed_maps_to_rss_fetch_failure(monkeypatch, public_feed_dns):
    StaticFeedAsyncClient.response_text = "not xml at all"
    monkeypatch.setattr("services.public_fetch.httpx.AsyncClient", StaticFeedAsyncClient)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://example.com/feed.xml",
            GRCAnalysisConfig(),
        )
    )

    assert response.status == "failed"
    assert response.error is not None
    assert response.error.code == "RSS_FETCH_FAILED"
    assert response.error.message == "Failed to fetch RSS feed"
    assert response.error.details is None


def test_blank_feed_body_maps_to_rss_fetch_failure(monkeypatch, public_feed_dns):
    StaticFeedAsyncClient.response_text = "   \n\t"
    monkeypatch.setattr("services.public_fetch.httpx.AsyncClient", StaticFeedAsyncClient)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://example.com/feed.xml",
            GRCAnalysisConfig(),
        )
    )

    assert response.status == "failed"
    assert response.error is not None
    assert response.error.code == "RSS_FETCH_FAILED"
    assert response.error.message == "Failed to fetch RSS feed"
    assert response.error.details is None


def test_non_feed_payload_maps_to_rss_fetch_failure(monkeypatch, public_feed_dns):
    StaticFeedAsyncClient.response_text = "<html><body>service unavailable</body></html>"
    monkeypatch.setattr("services.public_fetch.httpx.AsyncClient", StaticFeedAsyncClient)

    response = asyncio.run(
        workflow_mod.run_grc_analysis_endpoint(
            "https://example.com/feed.xml",
            GRCAnalysisConfig(),
        )
    )

    assert response.status == "failed"
    assert response.error is not None
    assert response.error.code == "RSS_FETCH_FAILED"
    assert response.error.message == "Failed to fetch RSS feed"
    assert response.error.details is None


def test_valid_empty_feed_remains_usable(monkeypatch, public_feed_dns):
    StaticFeedAsyncClient.response_text = (
        "<rss><channel><title>Quiet Feed</title>"
        "<link>https://example.com/</link>"
        "<description>No current entries</description></channel></rss>"
    )
    monkeypatch.setattr("services.public_fetch.httpx.AsyncClient", StaticFeedAsyncClient)

    result = asyncio.run(RSSService().fetch_feed("https://example.com/feed.xml"))

    assert "error" not in result
    assert result["title"] == "Quiet Feed"
    assert result["entry_count"] == 0
    assert result["entries"] == []


def test_malformed_feed_with_recoverable_entries_remains_usable(monkeypatch, public_feed_dns):
    StaticFeedAsyncClient.response_text = (
        "<rss><channel><title>Recovered</title><item><title>One</title>"
        "<link>https://example.com/one</link>"
    )
    monkeypatch.setattr("services.public_fetch.httpx.AsyncClient", StaticFeedAsyncClient)

    result = asyncio.run(RSSService().fetch_feed("https://example.com/feed.xml"))

    assert "error" not in result
    assert result["title"] == "Recovered"
    assert result["entry_count"] == 1
    assert result["entries"][0]["title"] == "One"


def test_a_failing_relevance_summary_never_affects_the_report(monkeypatch):
    class Broken:
        def relevance_summary(self):
            raise RuntimeError("diagnostics bug")

    assert workflow_mod._relevance_diagnostics(Broken()) is None
    assert workflow_mod._relevance_diagnostics(None) is None
    assert workflow_mod._relevance_diagnostics(object()) is None
