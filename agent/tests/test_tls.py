"""Clients that ignore the environment must not write TLS session keys."""

import asyncio
import ssl

import httpx
import pytest

from core.tls import isolated_ssl_context
from services import jev_gateway, public_fetch, regulatory_sources

# A throwaway public certificate that is not in the bundled CA list.
UNTRUSTED_CA = """\
-----BEGIN CERTIFICATE-----
MIIBcjCCARigAwIBAgIUdrMGn+OE2ZeMUA8HGsctEQOkkk4wCgYIKoZIzj0EAwIw
HzEdMBsGA1UEAwwUVW50cnVzdGVkIEV4YW1wbGUgQ0EwHhcNMjYxMjI5MTc1NjUy
WhcNMzYxMjI2MTc1NjUyWjAfMR0wGwYDVQQDDBRVbnRydXN0ZWQgRXhhbXBsZSBD
QTBZMBMGByqGSM49AgEGCCqGSM49AwEHA0IABHS1/Qrh3NajhStyvdGwgHr0Peeo
h7StAGK6hPmLZgWBN70qBZCndI6DqnXQrkMhn9qFf0yZS1kxdlaZonEEm5mjMjAw
MB0GA1UdDgQWBBR3V580nk2AeJ2CLJa7s6s2YFnYUDAPBgNVHRMBAf8EBTADAQH/
MAoGCCqGSM49BAMCA0gAMEUCIQCPtLe9mDYMgWbdr1hB/g/ITIVHBXKAnDRnl3Jc
keqx+gIgddpf5mqNWytlas0qHoQWi7aAAR2Ba5CYfl8vkoYtTC8=
-----END CERTIFICATE-----
"""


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
    assert context.hostname_checks_common_name is False
    assert context.minimum_version >= ssl.TLSVersion.TLSv1_2
    assert context.get_ca_certs()


def test_isolated_context_ignores_ca_settings_from_the_environment(monkeypatch, tmp_path):
    ca_file = tmp_path / "ca.pem"
    ca_file.write_text(UNTRUSTED_CA)
    monkeypatch.setenv("SSL_CERT_FILE", str(ca_file))

    def names(context):
        return [value for ca in context.get_ca_certs() for ((_, value),) in ca["subject"]]

    # The variable works for a default context, so the next check means something.
    assert "Untrusted Example CA" in names(ssl.create_default_context())
    assert "Untrusted Example CA" not in names(isolated_ssl_context())
