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

    articles = [_article(i, url=f"https://tarpit.example/{i}") for i in range(6)] + [
        _article(i, url=f"https://fast.example/{i}") for i in range(6, 18)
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
            if url.endswith("/6"):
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
    # The breaker trips on the 2nd timeout. One waiting item can start between the first
    # two timeouts, so at most 3 of the 6 tarpit items reach the network.
    assert 2 <= tarpit_cancelled <= 3
    assert remaining_tasks == 1

    for stalled in result[:6]:
        assert stalled.content == ""
        assert stalled.content_origin == "feed_item"
        assert stalled.content_truncated is False

    assert result[6].content == "x" * rss_service.PAGE_CONTENT_LIMIT
    assert result[6].content_origin == "publisher_page"
    assert result[6].content_truncated is True

    for fast in result[7:]:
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


def test_enrichment_per_host_bulkhead_prevents_slow_publisher_starvation(monkeypatch):
    monkeypatch.setattr(rss_service, "PAGE_FETCH_TIMEOUT", 1.0)
    monkeypatch.setattr(rss_service, "ENRICHMENT_TIMEOUT", 2.0)
    monkeypatch.setattr(rss_service, "ARTICLE_ENRICH_CONCURRENCY", 6)

    articles = [_article(i, url=f"https://slow.example.com/{i}") for i in range(6)] + [
        _article(i, url=f"https://healthy.example.com/{i}") for i in range(6, 8)
    ]

    slow_in_flight = 0
    slow_peak = 0
    healthy_completed = 0
    release_slow = asyncio.Event()
    two_slow_started = asyncio.Event()

    async def fake_fetch(url: str, *, max_bytes: int, timeout: float) -> tuple[str, bool]:
        nonlocal slow_in_flight, slow_peak, healthy_completed
        if "slow.example.com" in url:
            slow_in_flight += 1
            slow_peak = max(slow_peak, slow_in_flight)
            if slow_in_flight == 2:
                two_slow_started.set()
            try:
                await release_slow.wait()
                return f"Slow body {url}", False
            finally:
                slow_in_flight -= 1
        await two_slow_started.wait()
        healthy_completed += 1
        if healthy_completed == 2:
            release_slow.set()
        return f"Healthy body {url}", False

    monkeypatch.setattr(rss_service, "fetch_public_text", fake_fetch)
    result = asyncio.run(rss_service.RSSService().enrich_articles(articles))

    assert slow_peak == 2
    assert healthy_completed == 2
    assert all(item.content_origin == "publisher_page" for item in result[6:])


@pytest.mark.parametrize("fault_kind", ["http_429", "http_503"])
def test_enrichment_per_host_circuit_breaker_short_circuits_failing_host(monkeypatch, fault_kind):
    from services.public_fetch import PublicFetchError

    monkeypatch.setattr(rss_service, "PAGE_FETCH_TIMEOUT", 1.0)
    monkeypatch.setattr(rss_service, "ENRICHMENT_TIMEOUT", 2.0)

    articles = [_article(i, url=f"https://slow.example.com/{i}") for i in range(6)] + [
        _article(i, url=f"https://healthy.example.com/{i}") for i in range(6, 8)
    ]
    slow_calls = 0

    async def fake_fetch(url: str, *, max_bytes: int, timeout: float) -> tuple[str, bool]:
        nonlocal slow_calls
        if "slow.example.com" in url:
            slow_calls += 1
            await asyncio.sleep(0.005)
            raise PublicFetchError("rate limited or unavailable", reason=fault_kind)
        return f"Healthy body {url}", False

    monkeypatch.setattr(rss_service, "fetch_public_text", fake_fetch)
    result = asyncio.run(rss_service.RSSService().enrich_articles(articles))

    assert slow_calls <= 3
    assert all(item.content == "" and item.content_origin == "feed_item" for item in result[:6])
    assert all(item.content_origin == "publisher_page" for item in result[6:])


def test_pre_model_deadline_propagation_skips_expired_and_caps_tight_fetches(monkeypatch):
    from core import workflow
    from models.api import GRCAnalysisConfig

    outbound_timeouts: list[float] = []

    async def fake_fetch(url: str, *, max_bytes: int, timeout: float) -> tuple[str, bool]:
        outbound_timeouts.append(timeout)
        return "body", False

    monkeypatch.setattr(rss_service, "fetch_public_text", fake_fetch)
    now = [500.0]
    service = rss_service.RSSService(clock=lambda: now[0])

    # Expired deadline skips publisher enrichment, signals fetch, and feed fetch with 0 calls.
    articles = [_article(0, url="https://publisher.example/a")]
    enriched = asyncio.run(service.enrich_articles(articles, deadline=now[0] - 1.0))
    assert enriched[0].content == ""
    signals = asyncio.run(
        service.fetch_exploitation_signals("https://signals.example/s.json", deadline=now[0] - 1.0)
    )
    assert signals is None
    feed_result = asyncio.run(
        service.fetch_feed("https://feed.example/rss.xml", deadline=now[0] - 1.0)
    )
    assert "error" in feed_result
    assert outbound_timeouts == []

    # Tight deadline caps fetch_public_text timeout <= remaining budget.
    tight_budget = 0.25
    asyncio.run(service.enrich_articles(articles, deadline=now[0] + tight_budget))
    asyncio.run(
        service.fetch_exploitation_signals(
            "https://signals.example/s.json", deadline=now[0] + tight_budget
        )
    )
    assert len(outbound_timeouts) == 2
    assert all(0 < timeout <= tight_budget for timeout in outbound_timeouts)

    # Workflow forwards model_deadline to fetch_feed, enrich_articles, and fetch_exploitation_signals.
    forwarded: dict[str, float | None] = {}

    async def capture_feed(_url: str, *, deadline: float | None = None):
        forwarded["fetch_feed"] = deadline
        return {
            "title": "SentryDigest",
            "link": "https://digest.example/",
            "last_updated": "Thu, 20 Mar 2026 01:00:00 GMT",
            "entries": [
                {
                    "title": "CISA control advisory",
                    "link": "https://publisher.example/advisory",
                    "description": "Control summary",
                    "published": "Thu, 20 Mar 2026 00:00:00 GMT",
                    "content": "",
                }
            ],
        }

    async def capture_enrich(batch, *, deadline: float | None = None):
        forwarded["enrich_articles"] = deadline
        return batch

    async def capture_signals(_url: str, *, deadline: float | None = None):
        forwarded["fetch_exploitation_signals"] = deadline
        return None

    class UnavailableModel:
        def __init__(self, *args, **kwargs):
            raise ValueError("unavailable")

    monkeypatch.setattr(workflow.rss_service, "fetch_feed", capture_feed)
    monkeypatch.setattr(workflow.rss_service, "enrich_articles", capture_enrich)
    monkeypatch.setattr(workflow.rss_service, "fetch_exploitation_signals", capture_signals)
    monkeypatch.setattr(workflow, "GRCModelService", UnavailableModel)

    expected_deadline = time.monotonic() + 12.5
    asyncio.run(
        workflow.run_grc_analysis_endpoint(
            "https://digest.example/feed.xml",
            GRCAnalysisConfig(),
            model_deadline=expected_deadline,
            cve_signals_url="https://signals.example/cve-signals.json",
        )
    )
    assert forwarded == {
        "fetch_feed": expected_deadline,
        "enrich_articles": expected_deadline,
        "fetch_exploitation_signals": expected_deadline,
    }
