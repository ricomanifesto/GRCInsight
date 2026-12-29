"""Bounded, optional ingestion of publisher-owned regulatory date metadata."""

import asyncio
from datetime import datetime, timezone
import json
import time
from typing import Any

import httpx
from loguru import logger

from core.regulatory_dates import document_effective_date, federal_register_api_url
from core.runtime import earliest_deadline, get_model_deadline
from core.tls import isolated_ssl_context

DOCUMENT_FIELDS = ("document_number", "html_url", "type", "effective_on")
MAX_RESPONSE_BYTES = 256 * 1024


async def enrich_regulatory_sources(
    sources: list[dict[str, Any]], *, model_deadline: float | None = None
) -> list[dict[str, Any]]:
    """Attach fresh provider receipts to the workflow's already bounded source set.

    Ignore incoming date receipts. Only this direct API read can populate them.
    Unsupported sources and failed/null lookups retain Unknown dates. Validation
    and rendering never fetch the network or guess missing dates from prose.
    """
    enriched = [{**source, "effective_date_evidence": None} for source in sources]
    targets: dict[str, list[dict[str, Any]]] = {}
    for source in enriched:
        api_url = federal_register_api_url(str(source.get("url") or ""))
        if api_url:
            targets.setdefault(api_url, []).append(source)
    deadline = earliest_deadline(model_deadline, get_model_deadline())
    budget = min(5.0, deadline - time.monotonic()) if deadline is not None else 5.0
    if not targets or budget <= 0:
        return enriched

    async with httpx.AsyncClient(
        timeout=min(2.0, budget),
        follow_redirects=False,
        trust_env=False,
        verify=isolated_ssl_context(),
        limits=httpx.Limits(max_keepalive_connections=0),
    ) as client:

        async def fetch_records() -> None:
            for api_url, matching_sources in targets.items():
                try:
                    async with client.stream(
                        "GET",
                        api_url,
                        params=[("fields[]", field) for field in DOCUMENT_FIELDS],
                    ) as response:
                        response.raise_for_status()
                        content_length = response.headers.get("content-length")
                        if content_length is not None:
                            try:
                                if int(content_length) > MAX_RESPONSE_BYTES:
                                    raise ValueError("document response exceeds byte limit")
                            except ValueError as err:
                                if "byte limit" in str(err):
                                    raise
                        body = bytearray()
                        async for chunk in response.aiter_bytes(chunk_size=4096):
                            body.extend(chunk)
                            if len(body) > MAX_RESPONSE_BYTES:
                                raise ValueError("document response exceeds byte limit")
                        payload = json.loads(bytes(body).decode("utf-8"))
                    if not isinstance(payload, dict):
                        raise ValueError("document response must be an object")
                    receipt = {
                        "provider": "federal-register-api-v1",
                        "api_url": api_url,
                        "retrieved_at": datetime.now(timezone.utc).isoformat(),
                        "document": {field: payload.get(field) for field in DOCUMENT_FIELDS},
                    }
                    for source in matching_sources:
                        document_effective_date({**source, "effective_date_evidence": receipt})
                    for source in matching_sources:
                        source["effective_date_evidence"] = receipt
                except (httpx.HTTPError, UnicodeDecodeError, ValueError):
                    logger.warning("Regulatory date metadata unavailable; retaining Unknown")

        try:
            await asyncio.wait_for(fetch_records(), timeout=budget)
        except TimeoutError:
            logger.warning("Regulatory metadata budget exhausted; retaining Unknown dates")
    return enriched
