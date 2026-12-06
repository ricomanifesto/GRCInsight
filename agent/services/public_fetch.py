"""Bounded text reads, restricted to public HTTP(S) destinations."""

from __future__ import annotations

import asyncio
import ipaddress
import socket

import httpx

MAX_REDIRECTS = 3
DEFAULT_PORTS = {"http": 80, "https": 443}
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
        raise ValueError("Destination address is not public unicast")
    address = ipaddress.ip_address(value)
    if (
        not address.is_global
        or address.is_multicast
        or address.is_reserved
        or address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_unspecified
    ):
        raise ValueError("Destination address is not public unicast")
    if isinstance(address, ipaddress.IPv4Address):
        if any(address in network for network in _IPV4_NON_GLOBAL_NETWORKS):
            raise ValueError("Destination address is not public unicast")
    else:
        if (
            address not in _IPV6_UNICAST
            or address.sixtofour is not None
            or address.teredo is not None
            or address.ipv4_mapped is not None
            or address.scope_id is not None
            or any(address in network for network in _IPV6_NON_GLOBAL_NETWORKS)
        ):
            raise ValueError("Destination address is not public unicast")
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
        raise ValueError("Unsupported public destination") from error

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
        raise ValueError("Unsupported public destination")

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
            raise ValueError("Destination has no public address")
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
                        if not location or hop == MAX_REDIRECTS:
                            raise ValueError("Redirect limit or missing destination")
                        # Resolve relative locations against the original hostname, not the IP.
                        current = current.join(location)
                        continue
                    if response.status_code != 200:
                        raise ValueError("Destination did not return content")
                    if response.headers.get("content-encoding", "identity").lower() != "identity":
                        raise ValueError("Compressed content is unsupported")

                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=4096):
                        body.extend(chunk[: max_bytes + 1 - len(body)])
                        if len(body) > max_bytes:
                            break
                    text = bytes(body[:max_bytes]).decode(
                        response.encoding or "utf-8", errors="replace"
                    )
                    return text, len(body) > max_bytes
    raise ValueError("Redirect limit exceeded")
