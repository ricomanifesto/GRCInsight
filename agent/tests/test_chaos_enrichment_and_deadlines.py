"""Chaos and boundary tests for concurrent RSS enrichment and Jev deadline guards."""

import asyncio
from datetime import datetime, timezone
import json
import time

import httpx
import pytest

from config.settings import settings
from models.api import ArticleInput
from services import rss_service
from services.model_service import GRCModelService
from services.relevance_decisions import MAX_RESPONSE_BYTES, RelevanceClient
from services.relevance_selection import keep_violations


def _article(index: int, *, url: str | None = None, content: str = "") -> ArticleInput:
    return ArticleInput(
        title=f"Article {index}",
        url=url or f"https://publisher.example/article-{index}",
        content=content,
        published=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )


def test_tarpit_hosts_do_not_starve_fast_publishers_within_budget(monkeypatch):
    monkeypatch.setattr(rss_service, "PAGE_FETCH_TIMEOUT", 0.08)
    monkeypatch.setattr(rss_service, "ENRICHMENT_TIMEOUT", 0.4)
    monkeypatch.setattr(rss_service, "ARTICLE_ENRICH_CONCURRENCY", 6)

    articles = [_article(i, url=f"https://tarpit.example/{i}") for i in range(3)] + [
        _article(i, url=f"https://fast.example/{i}") for i in range(3, 18)
    ]
    expected_urls = [item.url for item in articles]

    in_flight = 0
    peak_concurrency = 0
    tarpit_cancelled = 0

    async def fake_fetch(url: str, *, max_bytes: int, timeout: float) -> tuple[str, bool]:
        nonlocal in_flight, peak_concurrency, tarpit_cancelled
        assert max_bytes == rss_service.PAGE_BYTE_LIMIT
        assert 0 < timeout <= rss_service.PAGE_FETCH_TIMEOUT
        in_flight += 1
        peak_concurrency = max(peak_concurrency, in_flight)
        try:
            if "tarpit.example" in url:
                try:
                    await asyncio.sleep(5.0)
                except asyncio.CancelledError:
                    tarpit_cancelled += 1
                    raise
            await asyncio.sleep(0.005)
            if url.endswith("/3"):
                return "x" * (rss_service.PAGE_CONTENT_LIMIT + 250), False
            return f"Body for {url}", False
        finally:
            in_flight -= 1

    monkeypatch.setattr(rss_service, "fetch_public_text", fake_fetch)

    async def run() -> tuple[list[ArticleInput], int]:
        enriched = await rss_service.RSSService().enrich_articles(articles)
        return enriched, len(asyncio.all_tasks())

    result, remaining_tasks = asyncio.run(run())

    assert [item.url for item in result] == expected_urls
    assert 1 < peak_concurrency <= rss_service.ARTICLE_ENRICH_CONCURRENCY
    assert in_flight == 0
    assert tarpit_cancelled == 3
    assert remaining_tasks == 1

    for stalled in result[:3]:
        assert stalled.content == ""
        assert stalled.content_origin == "feed_item"
        assert stalled.content_truncated is False

    assert result[3].content == "x" * rss_service.PAGE_CONTENT_LIMIT
    assert result[3].content_origin == "publisher_page"
    assert result[3].content_truncated is True

    for fast in result[4:]:
        assert fast.content == f"Body for {fast.url}"
        assert fast.content_origin == "publisher_page"
        assert fast.content_truncated is False


def test_outer_enrichment_timeout_preserves_completed_items_and_cancels_in_flight(monkeypatch):
    monkeypatch.setattr(rss_service, "PAGE_FETCH_TIMEOUT", 2.0)
    monkeypatch.setattr(rss_service, "ENRICHMENT_TIMEOUT", 0.06)
    monkeypatch.setattr(rss_service, "ARTICLE_ENRICH_CONCURRENCY", 6)

    articles = [_article(i, url=f"https://fast.example/{i}") for i in range(3)] + [
        _article(i, url=f"https://stalled.example/{i}") for i in range(3, 10)
    ]

    in_flight = 0
    cancelled = 0

    async def fake_fetch(url: str, *, max_bytes: int, timeout: float) -> tuple[str, bool]:
        nonlocal in_flight, cancelled
        in_flight += 1
        try:
            if "fast.example" in url:
                await asyncio.sleep(0.005)
                return f"Completed {url}", False
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled += 1
                raise
        finally:
            in_flight -= 1
        raise AssertionError("unreachable")

    monkeypatch.setattr(rss_service, "fetch_public_text", fake_fetch)

    async def run() -> tuple[list[ArticleInput], int]:
        enriched = await rss_service.RSSService().enrich_articles(articles)
        return enriched, len(asyncio.all_tasks())

    result, remaining_tasks = asyncio.run(run())

    assert in_flight == 0
    assert cancelled >= 2
    assert remaining_tasks == 1
    for item in result[:3]:
        assert item.content == f"Completed {item.url}"
        assert item.content_origin == "publisher_page"
    for item in result[3:]:
        assert item.content == ""
        assert item.content_origin == "feed_item"


class _OverflowStream(httpx.AsyncByteStream):
    def __init__(self, total_bytes: int, chunk_size: int = 16384) -> None:
        self._remaining = total_bytes
        self._chunk_size = chunk_size

    async def __aiter__(self):
        while self._remaining > 0:
            size = min(self._chunk_size, self._remaining)
            self._remaining -= size
            yield b"x" * size
            await asyncio.sleep(0)


@pytest.mark.parametrize(
    ("fault", "expected_reason"),
    [
        ("response_overflow", "jev_response_limit"),
        ("batch2_http_503", "jev_http_error"),
    ],
)
def test_multibatch_jev_fault_cancels_siblings_and_falls_back_cleanly(
    monkeypatch, fault, expected_reason
):
    monkeypatch.setattr(settings, "openrouter_api_key", "test-key")
    monkeypatch.setattr(settings, "grc_relevance_mode", "enabled")
    model = GRCModelService()

    inputs = [
        _article(i, content="Local community update without compliance terms.") for i in range(26)
    ]
    in_flight = 0
    started = 0
    cancelled_siblings = 0
    all_three_entered = asyncio.Event()

    async def handle_jev(request: httpx.Request) -> httpx.Response:
        nonlocal in_flight, started, cancelled_siblings
        body = json.loads(request.content)
        in_flight += 1
        started += 1
        if started == 3:
            all_three_entered.set()
        try:
            await all_three_entered.wait()
            if "article_12" in body["state"]:
                if fault == "response_overflow":
                    return httpx.Response(200, stream=_OverflowStream(MAX_RESPONSE_BYTES + 1))
                return httpx.Response(503, text="upstream provider failure")
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled_siblings += 1
                raise
        finally:
            in_flight -= 1
        raise AssertionError("unreachable")

    model.relevance_client = RelevanceClient(
        api_key="test-key",
        timeout=2.0,
        transport=httpx.MockTransport(handle_jev),
    )

    async def fake_legacy(batch: list[ArticleInput]) -> dict:
        assert len(batch) == len(inputs)
        # Sibling decision tasks must already be cancelled before fallback starts.
        assert in_flight == 0
        assert cancelled_siblings == 2
        return {
            "grc_article_indices": [0, 13, 25],
            "grc_articles": [{"title": batch[i].title, "url": batch[i].url} for i in (0, 13, 25)],
            "summary": {"total_articles": len(batch), "grc_relevant_count": 3},
            "analysis": {},
        }

    monkeypatch.setattr(model, "_analyze_articles_with_model", fake_legacy)

    async def run():
        analysis = await model.analyze_articles_for_grc(inputs)
        await asyncio.sleep(0)
        return analysis, len(asyncio.all_tasks())

    analysis, remaining_tasks = asyncio.run(run())

    assert started == 3
    assert in_flight == 0
    assert cancelled_siblings == 2
    assert remaining_tasks == 1
    assert analysis["grc_article_indices"] == [0, 13, 25]
    assert model.last_relevance_diagnostics is not None
    assert model.last_relevance_diagnostics["route"] == "legacy_full"
    assert model.last_relevance_diagnostics["reason"] == expected_reason
    assert model.last_relevance_diagnostics["keep_violations"] == 0
    assert model.last_selection_records is not None
    assert len(model.last_selection_records) == 26
    assert keep_violations(model.last_selection_records, model.relevance_min_probability) == ()


@pytest.mark.parametrize(
    ("remaining_to_deadline", "expected_reason", "expect_jev_request"),
    [
        (0.95, "jev_deadline", False),
        (1.05, "jev_timeout", True),
    ],
)
def test_model_deadline_reserve_and_fallback_failure_never_record_false_drops(
    monkeypatch, remaining_to_deadline, expected_reason, expect_jev_request
):
    monkeypatch.setattr(settings, "openrouter_api_key", "test-key")
    monkeypatch.setattr(settings, "grc_relevance_mode", "enabled")
    monkeypatch.setattr(settings, "grc_relevance_timeout_seconds", 4.0)

    deadline = time.monotonic() + remaining_to_deadline
    model = GRCModelService(model_deadline=deadline)

    jev_requests = 0

    async def handle_jev(_request: httpx.Request) -> httpx.Response:
        nonlocal jev_requests
        jev_requests += 1
        await asyncio.sleep(1.0)
        raise AssertionError("Jev request should have timed out inside reserve window")

    fallback_requests = 0

    async def handle_fallback(_request: httpx.Request) -> httpx.Response:
        nonlocal fallback_requests
        fallback_requests += 1
        return httpx.Response(503, text="fallback unavailable")

    model.relevance_client = RelevanceClient(
        api_key="test-key",
        timeout=settings.grc_relevance_timeout_seconds,
        deadline=deadline,
        transport=httpx.MockTransport(handle_jev),
    )
    model.client.transport = httpx.MockTransport(handle_fallback)
    model.client.max_attempts = 1

    inputs = [_article(i, content="A story about a local garden.") for i in range(3)]

    async def run():
        analysis = await model.analyze_articles_for_grc(inputs)
        return analysis, len(asyncio.all_tasks())

    analysis, remaining_tasks = asyncio.run(run())

    assert remaining_tasks == 1
    assert (jev_requests > 0) is expect_jev_request
    assert fallback_requests == 1
    assert "error" in analysis
    assert model.last_relevance_diagnostics is not None
    assert model.last_relevance_diagnostics["route"] == "legacy_full"
    assert model.last_relevance_diagnostics["reason"] == expected_reason
    assert model.last_relevance_diagnostics["fallback_status"] == "error"
    assert model.last_relevance_diagnostics["keep_violations"] == 0
    assert model.last_selection_records is not None
    assert [record.model_selected for record in model.last_selection_records] == [None, None, None]
    assert [record.workflow_selected for record in model.last_selection_records] == [
        None,
        None,
        None,
    ]
    assert keep_violations(model.last_selection_records, model.relevance_min_probability) == ()
