"""RSS feed processing service."""

import asyncio
from collections import defaultdict
from collections.abc import Callable
import json
from pathlib import Path
import socket
import sys
import time
from typing import Dict, Any, List
from urllib.parse import urlsplit
import httpx
from loguru import logger

from models.api import ArticleInput, MAX_ARTICLES, validate_article_batch
from config.settings import settings
from core.exploitation_signals import (
    ExploitationSignalsError,
    ExploitationSignalsSnapshot,
    parse_exploitation_signals,
)
from core.runtime import earliest_deadline
from services.public_fetch import PUBLIC_FETCH_REASONS, PublicFetchError, fetch_public_text

# Publisher pages fetched for empty feed items are kept up to this length.
PAGE_CONTENT_LIMIT = 5000
PAGE_BYTE_LIMIT = 65536
PAGE_FETCH_TIMEOUT = 10.0
FEED_BYTE_LIMIT = 2 * 1024 * 1024
FEED_FETCH_MAX_ATTEMPTS = 2
FEED_RETRY_BACKOFF_SECONDS = 0.5
FEED_RETRY_MIN_ATTEMPT_BUDGET_SECONDS = 1.0
SIGNALS_BYTE_LIMIT = 1 * 1024 * 1024
SIGNALS_FETCH_TIMEOUT = 10.0
ENRICHMENT_TIMEOUT = 30.0
ARTICLE_ENRICH_CONCURRENCY = 6
PER_HOST_ENRICH_CONCURRENCY = 2
HOST_CIRCUIT_BREAKER_THRESHOLD = 2

_PARSE_EXIT_REASONS = {
    10: "invalid_feed",
    11: "missing_feed_metadata",
    12: "parsed_feed_oversize",
}
_RETRYABLE_DNS_ERRNOS = frozenset(
    code
    for name in ("EAI_AGAIN", "EAI_FAIL")
    if isinstance(code := getattr(socket, name, None), int)
)
_RSS_FEED_REASONS = frozenset(
    {
        "feed_oversize",
        "empty_feed",
        "invalid_feed",
        "missing_feed_metadata",
        "parsed_feed_oversize",
        "parse_failed",
        "parse_invalid_json",
    }
)
_RETRYABLE_PUBLIC_FETCH_REASONS = frozenset(
    {
        "http_408",
        "http_429",
        "http_500",
        "http_502",
        "http_503",
        "http_504",
        "http_5xx",
    }
)


class RSSFeedError(ValueError):
    """Typed RSS validation or parsing failure with a fixed diagnostic reason."""

    def __init__(self, message: str, *, reason: str) -> None:
        super().__init__(message)
        self.reason = reason if reason in _RSS_FEED_REASONS else "unclassified"


def classify_rss_fetch_error(error: Exception) -> tuple[str, bool]:
    """Map an RSS fetch exception to a fixed safe reason and retryability flag."""
    if isinstance(error, PublicFetchError):
        reason = error.reason if error.reason in PUBLIC_FETCH_REASONS else "unclassified"
        return reason, reason in _RETRYABLE_PUBLIC_FETCH_REASONS
    if isinstance(error, RSSFeedError):
        reason = error.reason if error.reason in _RSS_FEED_REASONS else "unclassified"
        return reason, False
    if isinstance(error, (TimeoutError, httpx.TimeoutException)):
        return "timeout", True
    if isinstance(error, socket.gaierror):
        return "dns_error", error.errno in _RETRYABLE_DNS_ERRNOS
    if isinstance(error, httpx.ConnectError):
        return "connect_error", True
    if isinstance(error, httpx.RemoteProtocolError):
        return "remote_protocol_error", True
    if isinstance(error, httpx.ReadError):
        return "read_error", True
    if isinstance(error, httpx.NetworkError):
        return "network_error", True
    if isinstance(error, httpx.TransportError):
        return "transport_error", False
    if isinstance(error, httpx.HTTPError):
        return "http_client_error", False
    if isinstance(error, ConnectionError):
        return "connection_error", True
    return "unclassified", False


def _classify_rss_failure_reason(error: Exception, *, stage: str) -> str:
    if stage == "parse" and isinstance(error, TimeoutError):
        return "parse_timeout"
    reason, _ = classify_rss_fetch_error(error)
    return reason


def _normalized_host(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


class RSSService:
    """Service for handling RSS feed operations."""

    def __init__(self, *, clock: Callable[[], float] | None = None):
        self.timeout = float(settings.rss_timeout)
        self._clock = clock

    def _now(self) -> float:
        return time.monotonic() if self._clock is None else self._clock()

    async def fetch_feed(self, feed_url: str, *, deadline: float | None = None) -> Dict[str, Any]:
        """Fetch and parse an RSS feed."""
        logger.info("Fetching RSS feed")
        now = self._now()
        effective_deadline = earliest_deadline(now + self.timeout, deadline)
        assert effective_deadline is not None
        initial_budget = effective_deadline - now
        max_attempts = max(1, int(FEED_FETCH_MAX_ATTEMPTS))
        backoff = max(0.0, float(FEED_RETRY_BACKOFF_SECONDS))
        min_retry_budget = max(0.0, float(FEED_RETRY_MIN_ATTEMPT_BUDGET_SECONDS))
        attempt = 0
        stage = "fetch"
        try:
            if initial_budget <= 0:
                raise TimeoutError("RSS feed fetch budget exhausted")
            async with asyncio.timeout(initial_budget):
                while True:
                    attempt += 1
                    remaining = effective_deadline - self._now()
                    if remaining <= 0:
                        raise TimeoutError("RSS feed fetch budget exhausted")
                    try:
                        response_text, truncated = await fetch_public_text(
                            feed_url, max_bytes=FEED_BYTE_LIMIT, timeout=remaining
                        )
                        break
                    except Exception as error:
                        reason, retryable = classify_rss_fetch_error(error)
                        retry_after = (
                            error.retry_after_seconds
                            if isinstance(error, PublicFetchError)
                            else None
                        )
                        wait_seconds = max(backoff, retry_after or 0.0)
                        remaining_after = effective_deadline - self._now()
                        if (
                            retryable
                            and attempt < max_attempts
                            and remaining_after >= wait_seconds + min_retry_budget
                        ):
                            logger.warning(
                                "Transient RSS feed fetch failure on attempt {}/{}: {} (reason={}); retrying",
                                attempt,
                                max_attempts,
                                type(error).__name__,
                                reason,
                            )
                            await asyncio.sleep(wait_seconds)
                            continue
                        raise

                if truncated:
                    raise RSSFeedError("Feed exceeds byte limit", reason="feed_oversize")
                if not response_text.strip():
                    raise RSSFeedError("Feed body is empty", reason="empty_feed")
                stage = "parse"
                return await self._parse_feed(response_text)
        except Exception as error:
            reason = _classify_rss_failure_reason(error, stage=stage)
            logger.error(
                "Error fetching RSS feed: {} (reason={}, attempts={})",
                type(error).__name__,
                reason,
                max(attempt, 1),
            )
            return {"error": "RSS feed fetch failed", "entries": []}

    @staticmethod
    async def _parse_feed(text: str) -> Dict[str, Any]:
        """A slow parser can be terminated without blocking the server event loop."""
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            str(Path(__file__).with_name("parse_feed.py")),
            str(MAX_ARTICLES),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env={},
        )
        try:
            data, _ = await process.communicate(text.encode())
            if process.returncode != 0:
                reason = _PARSE_EXIT_REASONS.get(process.returncode or 1, "parse_failed")
                raise RSSFeedError("Feed parsing failed", reason=reason)
            try:
                return json.loads(data)
            except json.JSONDecodeError as error:
                raise RSSFeedError(
                    "Feed parser returned invalid JSON", reason="parse_invalid_json"
                ) from error
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()

    async def fetch_exploitation_signals(
        self, signals_url: str, *, deadline: float | None = None
    ) -> ExploitationSignalsSnapshot | None:
        """Fetch and validate an optional exploitation-signals-v1 sidecar snapshot.

        Unavailable or malformed sidecar payloads degrade safely to ``None`` so a
        sidecar outage never blocks report generation, while the parser itself
        remains strictly fail-closed.
        """
        target = str(signals_url or "").strip()
        if not target:
            return None
        now = self._now()
        step_timeout = min(self.timeout, SIGNALS_FETCH_TIMEOUT)
        effective_deadline = earliest_deadline(now + step_timeout, deadline)
        assert effective_deadline is not None
        remaining = effective_deadline - now
        if remaining <= 0:
            logger.warning("Exploitation signals sidecar skipped: caller deadline exhausted")
            return None
        try:
            response_text, truncated = await fetch_public_text(
                target,
                max_bytes=SIGNALS_BYTE_LIMIT,
                timeout=remaining,
            )
            if truncated:
                logger.warning("Exploitation signals sidecar exceeded response byte limit")
                return None
            return parse_exploitation_signals(response_text)
        except ExploitationSignalsError as error:
            logger.warning("Exploitation signals sidecar failed validation: {}", error)
            return None
        except Exception as error:
            logger.warning("Exploitation signals sidecar unavailable: {}", type(error).__name__)
            return None

    async def enrich_articles(
        self, articles: List[ArticleInput], *, deadline: float | None = None
    ) -> List[ArticleInput]:
        """Enrich articles with additional content."""
        validate_article_batch(articles)
        eligible = [article for article in articles if not article.content and article.url]
        if not eligible:
            return articles

        now = self._now()
        effective_deadline = earliest_deadline(now + ENRICHMENT_TIMEOUT, deadline)
        assert effective_deadline is not None
        outer_budget = effective_deadline - now
        if outer_budget <= 0:
            logger.warning("Publisher enrichment skipped: caller deadline exhausted")
            return articles

        semaphore = asyncio.Semaphore(ARTICLE_ENRICH_CONCURRENCY)
        host_semaphores: defaultdict[str, asyncio.Semaphore] = defaultdict(
            lambda: asyncio.Semaphore(PER_HOST_ENRICH_CONCURRENCY)
        )
        host_failures: defaultdict[str, int] = defaultdict(int)
        tripped_hosts: set[str] = set()

        async def _enrich_one(article: ArticleInput) -> None:
            host = _normalized_host(article.url)
            if host and host in tripped_hosts:
                return
            host_semaphore = host_semaphores[host]
            async with host_semaphore:
                if host and host in tripped_hosts:
                    return
                async with semaphore:
                    if host and host in tripped_hosts:
                        return
                    remaining = effective_deadline - self._now()
                    if remaining <= 0:
                        return
                    per_page_timeout = min(PAGE_FETCH_TIMEOUT, remaining)
                    try:
                        async with asyncio.timeout(per_page_timeout):
                            content, truncated = await fetch_public_text(
                                article.url,
                                max_bytes=PAGE_BYTE_LIMIT,
                                timeout=per_page_timeout,
                            )
                    except Exception as error:
                        if host:
                            if isinstance(error, PublicFetchError) and error.reason == "http_429":
                                tripped_hosts.add(host)
                            else:
                                _reason, retryable = classify_rss_fetch_error(error)
                                if retryable:
                                    host_failures[host] += 1
                                    if host_failures[host] >= HOST_CIRCUIT_BREAKER_THRESHOLD:
                                        tripped_hosts.add(host)
                        # Enrichment is optional; retain the item on policy/network failure.
                        logger.warning("Publisher enrichment unavailable: {}", type(error).__name__)
                        return
                    if host:
                        host_failures[host] = 0
                    article.content = content[:PAGE_CONTENT_LIMIT]
                    article.content_origin = "publisher_page"
                    article.content_truncated = truncated or len(content) > PAGE_CONTENT_LIMIT

        tasks = [asyncio.create_task(_enrich_one(article)) for article in eligible]
        try:
            async with asyncio.timeout(outer_budget):
                await asyncio.gather(*tasks)
        except TimeoutError:
            logger.warning("Publisher enrichment budget exhausted")
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        return articles

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        return None
