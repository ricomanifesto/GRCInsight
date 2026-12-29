"""Bounded text reads, restricted to public HTTP(S) destinations."""

from __future__ import annotations

import asyncio
import ipaddress
import socket

import httpx

from core.runtime import parse_retry_after
from core.tls import isolated_ssl_context

MAX_REDIRECTS = 3
DEFAULT_PORTS = {"http": 80, "https": 443}
PUBLIC_FETCH_REASONS = frozenset(
    {
        "unsupported_destination",
        "non_public_address",
        "no_public_address",
        "redirect_missing_location",
        "redirect_limit_exceeded",
        "compressed_response",
        "http_204",
        "http_2xx_non_200",
        "http_3xx_unhandled",
        "http_400",
        "http_401",
        "http_403",
        "http_404",
        "http_408",
        "http_429",
        "http_4xx",
        "http_500",
        "http_501",
        "http_502",
        "http_503",
        "http_504",
        "http_505",
        "http_5xx",
        "http_unexpected_status",
    }
)
_HTTP_STATUS_REASONS = {
    204: "http_204",
    400: "http_400",
    401: "http_401",
    403: "http_403",
    404: "http_404",
    408: "http_408",
    429: "http_429",
    500: "http_500",
    501: "http_501",
    502: "http_502",
    503: "http_503",
    504: "http_504",
    505: "http_505",
}


class PublicFetchError(ValueError):
    """Typed public-fetch policy or HTTP status failure with a fixed reason."""

    def __init__(
        self, message: str, *, reason: str, retry_after_seconds: float | None = None
    ) -> None:
        super().__init__(message)
        self.reason = reason if reason in PUBLIC_FETCH_REASONS else "unclassified"
        self.retry_after_seconds = retry_after_seconds


def _http_status_reason(status_code: int) -> str:
    if status_code in _HTTP_STATUS_REASONS:
        return _HTTP_STATUS_REASONS[status_code]
    if 200 <= status_code < 300:
        return "http_2xx_non_200"
    if 300 <= status_code < 400:
        return "http_3xx_unhandled"
    if 400 <= status_code < 500:
        return "http_4xx"
    if 500 <= status_code < 600:
        return "http_5xx"
    return "http_unexpected_status"


_IPV6_UNICAST = ipaddress.IPv6Network("2000::/3")
_IPV4_NON_GLOBAL_NETWORKS = (
    ipaddress.IPv4Network("0.0.0.0/8"),
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("100.64.0.0/10"),
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("169.254.0.0/16"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.0.0.0/24"),
    ipaddress.IPv4Network("192.0.2.0/24"),
    ipaddress.IPv4Network("192.88.99.0/24"),
    ipaddress.IPv4Network("192.168.0.0/16"),
    ipaddress.IPv4Network("198.18.0.0/15"),
    ipaddress.IPv4Network("198.51.100.0/24"),
    ipaddress.IPv4Network("203.0.113.0/24"),
    ipaddress.IPv4Network("224.0.0.0/4"),
    ipaddress.IPv4Network("240.0.0.0/4"),
)
_IPV6_NON_GLOBAL_NETWORKS = (
    ipaddress.IPv6Network("2001:db8::/32"),
    ipaddress.IPv6Network("2001::/32"),
    ipaddress.IPv6Network("2002::/16"),
    ipaddress.IPv6Network("2001:2::/48"),
    ipaddress.IPv6Network("2001:10::/28"),
    ipaddress.IPv6Network("2001:20::/28"),
    ipaddress.IPv6Network("::ffff:0:0/96"),
)


def _public_address(value: str) -> str:
    if not isinstance(value, str) or "%" in value:
        raise PublicFetchError(
            "Destination address is not public unicast", reason="non_public_address"
        )
    try:
        address = ipaddress.ip_address(value)
    except ValueError as error:
        raise PublicFetchError(
            "Destination address is not public unicast", reason="non_public_address"
        ) from error
    if (
        not address.is_global
        or address.is_multicast
        or address.is_reserved
        or address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_unspecified
    ):
        raise PublicFetchError(
            "Destination address is not public unicast", reason="non_public_address"
        )
    if isinstance(address, ipaddress.IPv4Address):
        if any(address in network for network in _IPV4_NON_GLOBAL_NETWORKS):
            raise PublicFetchError(
                "Destination address is not public unicast", reason="non_public_address"
            )
    else:
        if (
            address not in _IPV6_UNICAST
            or address.sixtofour is not None
            or address.teredo is not None
            or address.ipv4_mapped is not None
            or address.scope_id is not None
            or any(address in network for network in _IPV6_NON_GLOBAL_NETWORKS)
        ):
            raise PublicFetchError(
                "Destination address is not public unicast", reason="non_public_address"
            )
    return str(address)


def is_public_unicast_ip(value: str) -> bool:
    """Return True if value parses as a globally routable unicast IPv4 or IPv6 address."""
    try:
        _public_address(value)
    except ValueError:
        return False
    return True


def validate_public_url(url: str | httpx.URL) -> httpx.URL:
    """Validate that a destination URL satisfies public HTTP(S) policy shape."""
    try:
        parsed = url if isinstance(url, httpx.URL) else httpx.URL(url)
    except (httpx.InvalidURL, ValueError) as error:
        raise PublicFetchError(
            "Unsupported public destination", reason="unsupported_destination"
        ) from error

    default_port = DEFAULT_PORTS.get(parsed.scheme)
    raw_host = parsed.raw_host.decode("ascii", errors="replace") if parsed.raw_host else ""
    if (
        default_port is None
        or not parsed.is_absolute_url
        or not parsed.host
        or not raw_host
        or parsed.userinfo
        or parsed.port not in (None, default_port)
        or "%" in parsed.host
        or "%" in raw_host
    ):
        raise PublicFetchError("Unsupported public destination", reason="unsupported_destination")

    try:
        ipaddress.ip_address(raw_host)
    except ValueError:
        return parsed
    _public_address(raw_host)
    return parsed


async def _destination(url: httpx.URL) -> str:
    validated = validate_public_url(url)
    default_port = DEFAULT_PORTS[validated.scheme]
    host = validated.raw_host.decode("ascii")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        results = await asyncio.get_running_loop().getaddrinfo(
            host, default_port, type=socket.SOCK_STREAM
        )
        # Reject mixed public/private answers rather than selecting a convenient answer.
        addresses = [_public_address(str(result[4][0])) for result in results]
        if not addresses:
            raise PublicFetchError("Destination has no public address", reason="no_public_address")
        # Prefer IPv4 for dual-stack publishers.
        addresses.sort(key=lambda address: ":" in address)
        return addresses[0]
    return _public_address(host)


async def fetch_public_text(url: str, *, max_bytes: int, timeout: float) -> tuple[str, bool]:
    """Return bounded text and a truncation flag after checking every destination."""
    current = validate_public_url(url)
    # Includes DNS, all redirects, headers and reading, not just each socket operation.
    async with asyncio.timeout(timeout):
        for hop in range(MAX_REDIRECTS + 1):
            # A fresh client per hop prevents cookie and TLS connection reuse between hosts.
            async with httpx.AsyncClient(
                follow_redirects=False,
                trust_env=False,
                verify=isolated_ssl_context(),
                timeout=timeout,
                limits=httpx.Limits(max_keepalive_connections=0),
            ) as client:
                address = await _destination(current)
                async with client.stream(
                    "GET",
                    current.copy_with(host=address, fragment=None),
                    headers={"Host": current.netloc.decode("ascii"), "Accept-Encoding": "identity"},
                    extensions={"sni_hostname": current.raw_host.decode("ascii")},
                ) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        location = response.headers.get("location")
                        if not location:
                            raise PublicFetchError(
                                "Redirect missing destination",
                                reason="redirect_missing_location",
                            )
                        if hop == MAX_REDIRECTS:
                            raise PublicFetchError(
                                "Redirect limit exceeded",
                                reason="redirect_limit_exceeded",
                            )
                        # Resolve relative locations against the original hostname, not the IP.
                        try:
                            current = current.join(location)
                        except (httpx.InvalidURL, ValueError) as error:
                            raise PublicFetchError(
                                "Unsupported public destination",
                                reason="unsupported_destination",
                            ) from error
                        continue
                    if response.status_code != 200:
                        retry_after = (
                            parse_retry_after(response.headers.get("retry-after"))
                            if response.status_code in (429, 503)
                            else None
                        )
                        raise PublicFetchError(
                            "Destination did not return content",
                            reason=_http_status_reason(response.status_code),
                            retry_after_seconds=retry_after,
                        )
                    if response.headers.get("content-encoding", "identity").lower() != "identity":
                        raise PublicFetchError(
                            "Compressed content is unsupported",
                            reason="compressed_response",
                        )

                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=4096):
                        body.extend(chunk[: max_bytes + 1 - len(body)])
                        if len(body) > max_bytes:
                            break
                    text = bytes(body[:max_bytes]).decode(
                        response.encoding or "utf-8", errors="replace"
                    )
                    return text, len(body) > max_bytes
    raise PublicFetchError("Redirect limit exceeded", reason="redirect_limit_exceeded")
