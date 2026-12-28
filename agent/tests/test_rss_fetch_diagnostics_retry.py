"""Regression tests for RSS feed fetch diagnostic classification and bounded retry."""

import asyncio
import socket

import httpx
from loguru import logger
import pytest

from services import public_fetch, rss_service

VALID_RSS = (
    "<rss><channel><title>Synthetic Feed</title>"
    "<link>https://publisher.example/</link>"
    "<item><title>Control Update</title>"
    "<link>https://publisher.example/article</link></item>"
    "</channel></rss>"
)


@pytest.fixture
def rss_harness(monkeypatch):
    requests: list[httpx.Request] = []
    resolutions: list[str] = []
    addresses: dict[str, list[str]] = {"publisher.example": ["93.184.216.34"]}
    outcomes: list[object] = []
    sleeps: list[float] = []
    real_client = httpx.AsyncClient

    async def resolve(_loop, host, port, **kwargs):
        resolutions.append(host)
        if outcomes and isinstance(outcomes[0], socket.gaierror):
            error = outcomes.pop(0)
            assert isinstance(error, socket.gaierror)
            raise error
        return [
            (
                socket.AF_INET6 if ":" in address else socket.AF_INET,
                socket.SOCK_STREAM,
                6,
                "",
                (address, port),
            )
            for address in addresses[host]
        ]

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if not outcomes:
            return httpx.Response(200, text=VALID_RSS)
        next_item = outcomes.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        assert isinstance(next_item, httpx.Response)
        return next_item

    def client(**kwargs):
        return real_client(transport=httpx.MockTransport(handle), **kwargs)

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(asyncio.BaseEventLoop, "getaddrinfo", resolve)
    monkeypatch.setattr(public_fetch.httpx, "AsyncClient", client)
    monkeypatch.setattr(rss_service.asyncio, "sleep", fake_sleep)
    return requests, resolutions, addresses, outcomes, sleeps


def _capture_logs():
    messages: list[str] = []
    sink_id = logger.add(messages.append, format="{level}:{message}")
    return messages, sink_id


@pytest.mark.parametrize(
    ("status_code", "expected_reason"),
    [
        (408, "http_408"),
        (429, "http_429"),
        (500, "http_500"),
        (502, "http_502"),
        (503, "http_503"),
        (504, "http_504"),
        (522, "http_5xx"),
    ],
)
def test_transient_http_status_retries_once_and_recovers(
    rss_harness, status_code: int, expected_reason: str
):
    requests, _, _, outcomes, sleeps = rss_harness
    outcomes.extend(
        [
            httpx.Response(status_code, text="temporary upstream error"),
            httpx.Response(200, text=VALID_RSS),
        ]
    )

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(
            rss_service.RSSService().fetch_feed("https://publisher.example/feed.xml")
        )
    finally:
        logger.remove(sink_id)

    assert "error" not in result
    assert result["entry_count"] == 1
    assert len(requests) == 2
    assert sleeps == [rss_service.FEED_RETRY_BACKOFF_SECONDS]
    assert any(
        f"WARNING:Transient RSS feed fetch failure on attempt 1/2: PublicFetchError (reason={expected_reason}); retrying"
        in message
        for message in messages
    )
    assert not any(message.startswith("ERROR:") for message in messages)


def test_transient_http_failure_is_bounded_to_one_retry_and_preserves_safe_error_shape(
    rss_harness,
):
    requests, _, _, outcomes, sleeps = rss_harness
    secret_body = "secret-upstream-response-marker"
    outcomes.extend(
        [
            httpx.Response(
                503,
                text=secret_body,
                headers={"x-debug-token": "secret-header-marker"},
            ),
            httpx.Response(
                503,
                text=secret_body,
                headers={"x-debug-token": "secret-header-marker"},
            ),
            httpx.Response(200, text=VALID_RSS),
        ]
    )

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(
            rss_service.RSSService().fetch_feed(
                "https://publisher.example/feed.xml?token=secret-url-marker"
            )
        )
    finally:
        logger.remove(sink_id)

    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert len(requests) == 2
    assert sleeps == [rss_service.FEED_RETRY_BACKOFF_SECONDS]
    joined = "\n".join(messages)
    assert "ERROR:Error fetching RSS feed: PublicFetchError (reason=http_503, attempts=2)" in joined
    assert secret_body not in joined
    assert "secret-header-marker" not in joined
    assert "secret-url-marker" not in joined


@pytest.mark.parametrize(
    ("failure", "expected_reason"),
    [
        (socket.gaierror(socket.EAI_AGAIN, "temporary dns failure"), "dns_error"),
        (socket.gaierror(socket.EAI_FAIL, "resolver failure"), "dns_error"),
        (httpx.ConnectError("connection failed"), "connect_error"),
        (httpx.ReadError("read failed"), "read_error"),
        (httpx.RemoteProtocolError("incomplete response body"), "remote_protocol_error"),
        (httpx.WriteError("write failed"), "network_error"),
        (httpx.ReadTimeout("timed out"), "timeout"),
        (ConnectionResetError("peer reset"), "connection_error"),
    ],
)
def test_transient_transport_and_dns_errors_retry_once_and_recover(
    rss_harness, failure: Exception, expected_reason: str
):
    requests, _, _, outcomes, sleeps = rss_harness
    outcomes.extend([failure, httpx.Response(200, text=VALID_RSS)])

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(
            rss_service.RSSService().fetch_feed("https://publisher.example/feed.xml")
        )
    finally:
        logger.remove(sink_id)

    assert "error" not in result
    assert result["entry_count"] == 1
    assert sleeps == [rss_service.FEED_RETRY_BACKOFF_SECONDS]
    if isinstance(failure, socket.gaierror):
        assert len(requests) == 1
    else:
        assert len(requests) == 2
    assert any(
        f"Transient RSS feed fetch failure on attempt 1/2: {type(failure).__name__} (reason={expected_reason}); retrying"
        in message
        for message in messages
    )


@pytest.mark.parametrize(
    "dns_error",
    [
        socket.gaierror(socket.EAI_NONAME, "name or service not known"),
        socket.gaierror("missing errno"),
    ],
)
def test_non_transient_dns_errors_do_not_retry(rss_harness, dns_error: socket.gaierror):
    requests, resolutions, _, outcomes, sleeps = rss_harness
    outcomes.extend([dns_error, httpx.Response(200, text=VALID_RSS)])

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(
            rss_service.RSSService().fetch_feed("https://publisher.example/feed.xml")
        )
    finally:
        logger.remove(sink_id)

    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert requests == []
    assert resolutions == ["publisher.example"]
    assert sleeps == []
    assert any(
        "ERROR:Error fetching RSS feed: gaierror (reason=dns_error, attempts=1)" in message
        for message in messages
    )


def test_slow_valid_feed_uses_full_attempt_one_timeout_budget(monkeypatch):
    calls: list[float] = []

    async def slow_valid_fetch(_url: str, *, max_bytes: int, timeout: float) -> tuple[str, bool]:
        assert max_bytes == rss_service.FEED_BYTE_LIMIT
        calls.append(timeout)
        async with asyncio.timeout(timeout):
            await asyncio.sleep(0.25)
        return VALID_RSS, False

    async def fast_parse(_text: str):
        return {
            "title": "Synthetic Feed",
            "description": "",
            "link": "https://publisher.example/",
            "last_updated": "",
            "entry_count": 1,
            "entries": [{"title": "Control Update", "link": "https://publisher.example/article"}],
        }

    monkeypatch.setattr(rss_service, "fetch_public_text", slow_valid_fetch)
    monkeypatch.setattr(rss_service.RSSService, "_parse_feed", staticmethod(fast_parse))
    service = rss_service.RSSService()
    service.timeout = 0.4

    result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))

    assert "error" not in result
    assert result["entry_count"] == 1
    assert len(calls) == 1
    assert calls[0] > 0.35


def test_transient_timeout_error_retries_when_sufficient_budget_remains(monkeypatch):
    calls: list[float] = []
    sleeps: list[float] = []

    async def flaky_fetch(_url: str, *, max_bytes: int, timeout: float) -> tuple[str, bool]:
        assert max_bytes == rss_service.FEED_BYTE_LIMIT
        calls.append(timeout)
        if len(calls) == 1:
            raise TimeoutError("upstream read timed out")
        return VALID_RSS, False

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(rss_service, "fetch_public_text", flaky_fetch)
    monkeypatch.setattr(rss_service.asyncio, "sleep", fake_sleep)
    service = rss_service.RSSService()
    service.timeout = 30.0

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)

    assert "error" not in result
    assert result["entry_count"] == 1
    assert len(calls) == 2
    assert calls[0] > 29.0
    assert sleeps == [rss_service.FEED_RETRY_BACKOFF_SECONDS]
    assert any(
        "Transient RSS feed fetch failure on attempt 1/2: TimeoutError (reason=timeout); retrying"
        in message
        for message in messages
    )


def test_retry_skipped_when_remaining_budget_lacks_minimum_attempt_two_margin(monkeypatch):
    calls = 0
    sleeps: list[float] = []
    now = [100.0]

    def fake_monotonic() -> float:
        return now[0]

    async def near_deadline_503(_url: str, **_kwargs):
        nonlocal calls
        calls += 1
        # Leave slightly more than backoff (0.505s), but less than backoff + min retry budget (1.5s).
        now[0] += 29.495
        raise public_fetch.PublicFetchError("Destination did not return content", reason="http_503")

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        now[0] += delay

    monkeypatch.setattr(rss_service.time, "monotonic", fake_monotonic)
    monkeypatch.setattr(rss_service, "fetch_public_text", near_deadline_503)
    monkeypatch.setattr(rss_service.asyncio, "sleep", fake_sleep)
    service = rss_service.RSSService()
    service.timeout = 30.0

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)

    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert calls == 1
    assert sleeps == []
    joined = "\n".join(messages)
    assert "ERROR:Error fetching RSS feed: PublicFetchError (reason=http_503, attempts=1)" in joined
    assert "reason=timeout" not in joined


def test_retry_is_skipped_when_remaining_budget_cannot_cover_backoff(monkeypatch):
    calls = 0

    async def fail_fast(_url: str, **_kwargs):
        nonlocal calls
        calls += 1
        raise httpx.ConnectError("transient failure")

    monkeypatch.setattr(rss_service, "fetch_public_text", fail_fast)
    monkeypatch.setattr(rss_service, "FEED_RETRY_BACKOFF_SECONDS", 0.5)
    service = rss_service.RSSService()
    service.timeout = 0.05

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)

    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert calls == 1
    assert any(
        "ERROR:Error fetching RSS feed: ConnectError (reason=connect_error, attempts=1)" in message
        for message in messages
    )


@pytest.mark.parametrize(
    ("status_code", "expected_reason"),
    [
        (103, "http_unexpected_status"),
        (201, "http_2xx_non_200"),
        (204, "http_204"),
        (304, "http_3xx_unhandled"),
        (400, "http_400"),
        (401, "http_401"),
        (403, "http_403"),
        (404, "http_404"),
        (410, "http_4xx"),
        (501, "http_501"),
        (505, "http_505"),
    ],
)
def test_permanent_http_statuses_do_not_retry_and_log_fixed_reason(
    rss_harness, status_code: int, expected_reason: str
):
    requests, _, _, outcomes, sleeps = rss_harness
    outcomes.extend(
        [
            httpx.Response(status_code, text="permanent status"),
            httpx.Response(200, text=VALID_RSS),
        ]
    )

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(
            rss_service.RSSService().fetch_feed("https://publisher.example/feed.xml")
        )
    finally:
        logger.remove(sink_id)

    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert len(requests) == 1
    assert sleeps == []
    assert any(
        f"ERROR:Error fetching RSS feed: PublicFetchError (reason={expected_reason}, attempts=1)"
        in message
        for message in messages
    )


def test_security_and_redirect_policy_rejections_do_not_retry(rss_harness):
    requests, _, addresses, outcomes, sleeps = rss_harness
    service = rss_service.RSSService()

    # Non-public resolved address
    addresses["publisher.example"] = ["10.0.0.1"]
    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)
    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert requests == [] and sleeps == []
    assert any("reason=non_public_address, attempts=1" in message for message in messages)

    # Empty DNS result
    addresses["publisher.example"] = []
    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)
    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert requests == [] and sleeps == []
    assert any("reason=no_public_address, attempts=1" in message for message in messages)

    # Unsupported URL shape
    addresses["publisher.example"] = ["93.184.216.34"]
    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example:8443/feed.xml"))
    finally:
        logger.remove(sink_id)
    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert requests == [] and sleeps == []
    assert any("reason=unsupported_destination, attempts=1" in message for message in messages)

    # Redirect missing location
    outcomes.append(httpx.Response(302))
    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)
    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert len(requests) == 1 and sleeps == []
    assert any("reason=redirect_missing_location, attempts=1" in message for message in messages)

    # Redirect limit exceeded
    requests.clear()
    outcomes.extend(httpx.Response(302, headers={"location": "/loop"}) for _ in range(10))
    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)
    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert len(requests) == public_fetch.MAX_REDIRECTS + 1 and sleeps == []
    assert any("reason=redirect_limit_exceeded, attempts=1" in message for message in messages)

    # Malformed redirect location
    requests.clear()
    outcomes.clear()
    outcomes.append(httpx.Response(302, headers={"location": "https://[invalid/feed.xml"}))
    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)
    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert len(requests) == 1 and sleeps == []
    assert any("reason=unsupported_destination, attempts=1" in message for message in messages)

    # Compressed response
    requests.clear()
    outcomes.append(httpx.Response(200, headers={"content-encoding": "gzip"}))
    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)
    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert len(requests) == 1 and sleeps == []
    assert any("reason=compressed_response, attempts=1" in message for message in messages)


@pytest.mark.parametrize(
    ("body", "limit", "expected_reason"),
    [
        ("<rss><channel><title>" + "x" * 100, 32, "feed_oversize"),
        ("   \n\t  ", rss_service.FEED_BYTE_LIMIT, "empty_feed"),
        ("not xml at all", rss_service.FEED_BYTE_LIMIT, "invalid_feed"),
        ("<rss><channel></channel></rss>", rss_service.FEED_BYTE_LIMIT, "missing_feed_metadata"),
    ],
)
def test_feed_size_and_parse_failures_do_not_retry_and_log_fixed_reason(
    rss_harness, monkeypatch, body: str, limit: int, expected_reason: str
):
    requests, _, _, outcomes, sleeps = rss_harness
    monkeypatch.setattr(rss_service, "FEED_BYTE_LIMIT", limit)
    outcomes.extend([httpx.Response(200, text=body), httpx.Response(200, text=VALID_RSS)])

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(
            rss_service.RSSService().fetch_feed("https://publisher.example/feed.xml")
        )
    finally:
        logger.remove(sink_id)

    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert len(requests) == 1
    assert sleeps == []
    assert any(
        f"ERROR:Error fetching RSS feed: RSSFeedError (reason={expected_reason}, attempts=1)"
        in message
        for message in messages
    )


@pytest.mark.parametrize(
    ("returncode", "stdout", "expected_reason"),
    [
        (12, b"", "parsed_feed_oversize"),
        (2, b"", "parse_failed"),
        (1, b"", "parse_failed"),
        (0, b"not-json", "parse_invalid_json"),
    ],
)
def test_parser_subprocess_failure_categories_are_logged_without_retry(
    monkeypatch, returncode: int, stdout: bytes, expected_reason: str
):
    fetch_calls = 0

    async def fake_fetch(_url: str, **_kwargs):
        nonlocal fetch_calls
        fetch_calls += 1
        return VALID_RSS, False

    class FakeParser:
        def __init__(self) -> None:
            self.returncode = returncode

        async def communicate(self, _body: bytes) -> tuple[bytes, None]:
            return stdout, None

    async def fake_exec(*_args, **_kwargs):
        return FakeParser()

    monkeypatch.setattr(rss_service, "fetch_public_text", fake_fetch)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(
            rss_service.RSSService().fetch_feed("https://publisher.example/feed.xml")
        )
    finally:
        logger.remove(sink_id)

    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert fetch_calls == 1
    assert any(
        f"ERROR:Error fetching RSS feed: RSSFeedError (reason={expected_reason}, attempts=1)"
        in message
        for message in messages
    )


def test_parse_timeout_is_not_retried_and_logs_parse_timeout(monkeypatch):
    fetch_calls = 0
    events: list[str] = []

    async def fake_fetch(_url: str, **_kwargs):
        nonlocal fetch_calls
        fetch_calls += 1
        return VALID_RSS, False

    class SlowParser:
        returncode = None

        async def communicate(self, _body: bytes):
            await asyncio.Event().wait()

        def kill(self) -> None:
            events.append("kill")

        async def wait(self) -> None:
            events.append("wait")

    async def fake_exec(*_args, **_kwargs):
        return SlowParser()

    monkeypatch.setattr(rss_service, "fetch_public_text", fake_fetch)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    service = rss_service.RSSService()
    service.timeout = 0.01

    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    finally:
        logger.remove(sink_id)

    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert fetch_calls == 1
    assert events == ["kill", "wait"]
    assert any(
        "ERROR:Error fetching RSS feed: TimeoutError (reason=parse_timeout, attempts=1)" in message
        for message in messages
    )


@pytest.mark.parametrize(
    ("error", "expected_reason"),
    [
        (httpx.UnsupportedProtocol("ftp://secret-host"), "transport_error"),
        (httpx.DecodingError("secret-decoding-detail"), "http_client_error"),
        (ValueError("https://publisher.example/rss?token=secret-value"), "unclassified"),
        (RuntimeError("untrusted-raw-body-secret"), "unclassified"),
        (
            public_fetch.PublicFetchError("secret", reason="injected-untrusted-reason"),
            "unclassified",
        ),
        (
            rss_service.RSSFeedError("secret", reason="injected-untrusted-reason"),
            "unclassified",
        ),
    ],
)
def test_non_retryable_and_unknown_errors_map_safely_without_leaking_messages(
    monkeypatch, error: Exception, expected_reason: str
):
    calls = 0

    async def fail(_url: str, **_kwargs):
        nonlocal calls
        calls += 1
        raise error

    monkeypatch.setattr(rss_service, "fetch_public_text", fail)
    messages, sink_id = _capture_logs()
    try:
        result = asyncio.run(
            rss_service.RSSService().fetch_feed("https://publisher.example/feed.xml")
        )
    finally:
        logger.remove(sink_id)

    assert result == {"error": "RSS feed fetch failed", "entries": []}
    assert calls == 1
    joined = "\n".join(messages)
    assert (
        f"ERROR:Error fetching RSS feed: {type(error).__name__} (reason={expected_reason}, attempts=1)"
        in joined
    )
    assert "secret" not in joined
    assert "injected-untrusted-reason" not in joined


def test_feed_fetch_honors_retry_after_and_fails_fast_when_exceeding_budget(rss_harness):
    requests, _, _, outcomes, sleeps = rss_harness
    service = rss_service.RSSService()
    service.timeout = 10.0

    # Retry-After > remaining budget fails fast after 1 attempt with zero sleep.
    outcomes.extend(
        [
            httpx.Response(429, headers={"Retry-After": "60"}, text="rate limited"),
            httpx.Response(200, text=VALID_RSS),
        ]
    )
    result_fail_fast = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    assert result_fail_fast == {"error": "RSS feed fetch failed", "entries": []}
    assert len(requests) == 1
    assert sleeps == []

    # Retry-After within budget sleeps the requested interval before attempt 2 succeeds.
    requests.clear()
    outcomes.clear()
    outcomes.extend(
        [
            httpx.Response(429, headers={"Retry-After": "2"}, text="rate limited"),
            httpx.Response(200, text=VALID_RSS),
        ]
    )
    result_recovered = asyncio.run(service.fetch_feed("https://publisher.example/feed.xml"))
    assert "error" not in result_recovered
    assert result_recovered["entry_count"] == 1
    assert len(requests) == 2
    assert sleeps == [2.0]
