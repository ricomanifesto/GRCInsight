"""Clients that ignore the environment must not write TLS session keys."""

import asyncio
import ssl

import httpx
import pytest

from core.tls import isolated_ssl_context
from services import jev_gateway, public_fetch, regulatory_sources


class ClientBuiltError(Exception):
    """Stop a call once its client exists, before any network use."""


async def fetch_public_page():
    await public_fetch.fetch_public_text(
        "https://publisher.example/article", max_bytes=1024, timeout=5.0
    )


async def fetch_regulatory_dates():
    url = "https://www.federalregister.gov/documents/2026/10/05/2026-20374/example-rule"
    await regulatory_sources.enrich_regulatory_sources([{"url": url}])


async def run_decisions():
    await jev_gateway.execute_decision_batches(
        [(b"{}", (0,))], api_key="test-key", labels=["relevant"]
    )


@pytest.mark.parametrize("call", [fetch_public_page, fetch_regulatory_dates, run_decisions])
def test_isolated_clients_ignore_ssl_key_log_file(monkeypatch, tmp_path, call):
    keylog = tmp_path / "tls-keys.log"
    monkeypatch.setenv("SSLKEYLOGFILE", str(keylog))
    real_client = httpx.AsyncClient

    def build(**kwargs):
        real_client(**kwargs)
        raise ClientBuiltError

    monkeypatch.setattr(httpx, "AsyncClient", build)

    with pytest.raises(ClientBuiltError):
        asyncio.run(call())

    assert not keylog.exists()


def test_isolated_context_still_verifies_servers():
    context = isolated_ssl_context()

    assert context.verify_mode is ssl.CERT_REQUIRED
    assert context.check_hostname is True
    assert context.minimum_version >= ssl.TLSVersion.TLSv1_2
    assert context.get_ca_certs()
