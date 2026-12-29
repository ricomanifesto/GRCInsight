"""TLS settings for clients that must ignore the process environment."""

from __future__ import annotations

import ssl

import certifi


def isolated_ssl_context() -> ssl.SSLContext:
    """Verify servers against the bundled CA list, whatever the environment says.

    ``ssl.create_default_context`` writes session keys to ``SSLKEYLOGFILE`` when it
    is set, and httpx calls it even with ``trust_env=False``. Building the context
    directly keeps certificate and hostname checks on without reading that variable.
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    # Match host names against subjectAltName only, never the older common name.
    context.hostname_checks_common_name = False
    context.load_verify_locations(cafile=certifi.where())
    return context
