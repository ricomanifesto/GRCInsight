"""Reusable OpenRouter Decisions (Jev) transport, batching, and response validation."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
import json
import math
import re
import time
from typing import Any

import httpx

from core.tls import isolated_ssl_context

MODEL = "typesafe/jev-1.13"
MODEL_PATTERN = re.compile(r"^typesafe/jev-1\.13(?:[-.][A-Za-z0-9._-]{1,80})?$")
ENDPOINT = "https://openrouter.ai/api/alpha/decisions"
MAX_ARTICLES = 64
MAX_BATCH_ARTICLES = 12
MAX_REQUEST_BYTES = 24000
MAX_RESPONSE_BYTES = 131072
MAX_IN_FLIGHT = 3
PROBABILITY_SUM_TOLERANCE = 0.001
MIN_PROBABILITY_DEFAULT = 0.95
INSUFFICIENT_LABEL = "insufficient_evidence"
DECISION_ERROR_CODES = frozenset(
    {
        "input_limit",
        "deadline",
        "http_error",
        "response_limit",
        "invalid_response",
        "timeout",
        "transport_error",
    }
)

_REQUIRED_ANSWER_KEYS = frozenset({"type", "choice", "probabilities"})
_ALLOWED_ANSWER_KEYS = frozenset({"type", "choice", "probabilities", "confidence"})


class DecisionError(RuntimeError):
    """A static diagnostic code safe to log without provider or article text."""

    def __init__(self, code: str) -> None:
        normalized = code if code in DECISION_ERROR_CODES else "invalid_response"
        self.code = normalized
        super().__init__(normalized)


@dataclass(frozen=True)
class ArticleDecision:
    index: int
    label: str
    probabilities: dict[str, float]
    confidence: float | None = None

    @property
    def probability(self) -> float:
        return self.probabilities[self.label]

    def usable(self, minimum_probability: float) -> bool:
        return self.label != INSUFFICIENT_LABEL and self.probability >= minimum_probability


@dataclass(frozen=True)
class DecisionResult:
    decisions: tuple[ArticleDecision, ...]
    models: tuple[str, ...]
    input_tokens: int | None
    output_tokens: int | None
    cost: float | None
    elapsed_seconds: float

    def usable(self, minimum_probability: float) -> bool:
        return bool(self.decisions) and all(
            item.usable(minimum_probability) for item in self.decisions
        )


def _number(value: Any, *, maximum: float | None = None) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise DecisionError("invalid_response")
    if maximum is not None and value > maximum:
        raise DecisionError("invalid_response")
    return float(value)


def _token_count(value: Any) -> int:
    if type(value) is not int or value < 0:
        raise DecisionError("invalid_response")
    return value


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DecisionError("invalid_response")
        result[key] = value
    return result


def build_decision_batches(
    items: Sequence[tuple[int, dict[str, Any], dict[str, Any]]],
    *,
    model: str = MODEL,
    max_articles: int = MAX_ARTICLES,
    max_batch_articles: int = MAX_BATCH_ARTICLES,
    max_request_bytes: int = MAX_REQUEST_BYTES,
) -> list[tuple[bytes, tuple[int, ...]]]:
    """Pack indexed (state_item, question) pairs into size- and count-bounded payloads."""
    if len(items) > max_articles:
        raise DecisionError("input_limit")
    batches: list[tuple[bytes, tuple[int, ...]]] = []
    state: dict[str, Any] = {}
    questions: dict[str, Any] = {}
    indices: list[int] = []

    def encode() -> bytes:
        return json.dumps(
            {"model": model, "state": state, "questions": questions},
            ensure_ascii=False,
        ).encode("utf-8")

    for index, item, question in items:
        key = f"article_{index}"
        previous = encode()
        state[key], questions[key] = item, question
        if indices and (len(indices) >= max_batch_articles or len(encode()) > max_request_bytes):
            batches.append((previous, tuple(indices)))
            state, questions, indices = {key: item}, {key: question}, []
        indices.append(index)
        if len(encode()) > max_request_bytes:
            raise DecisionError("input_limit")
    if indices:
        batches.append((encode(), tuple(indices)))
    return batches


def parse_decision_batch(
    raw: bytes,
    indices: tuple[int, ...],
    *,
    labels: Sequence[str],
) -> DecisionResult:
    """Strictly parse and validate one Jev decision batch response."""
    label_set = set(labels)
    if not label_set:
        raise DecisionError("invalid_response")
    try:
        value = json.loads(raw, object_pairs_hook=_unique_object)
        if not isinstance(value, dict) or "error" in value:
            raise DecisionError("invalid_response")
        model = value.get("model")
        if not isinstance(model, str) or not MODEL_PATTERN.fullmatch(model):
            raise DecisionError("invalid_response")
        answers = value["answers"]
        if not isinstance(answers, dict) or set(answers) != {f"article_{i}" for i in indices}:
            raise DecisionError("invalid_response")
        decisions: list[ArticleDecision] = []
        for index in indices:
            answer = answers[f"article_{index}"]
            if not isinstance(answer, dict):
                raise DecisionError("invalid_response")
            answer_keys = set(answer)
            if not (_REQUIRED_ANSWER_KEYS <= answer_keys <= _ALLOWED_ANSWER_KEYS):
                raise DecisionError("invalid_response")
            label = answer["choice"]
            distribution = answer["probabilities"]
            if (
                answer["type"] != "choice"
                or not isinstance(label, str)
                or label not in label_set
                or not isinstance(distribution, dict)
                or set(distribution) != label_set
            ):
                raise DecisionError("invalid_response")
            probabilities = {
                key: _number(probability, maximum=1.0) for key, probability in distribution.items()
            }
            if not math.isclose(
                sum(probabilities.values()), 1.0, abs_tol=PROBABILITY_SUM_TOLERANCE
            ):
                raise DecisionError("invalid_response")
            if probabilities[label] < max(probabilities.values()):
                raise DecisionError("invalid_response")
            confidence = (
                _number(answer["confidence"], maximum=1.0) if "confidence" in answer else None
            )
            decisions.append(ArticleDecision(index, label, probabilities, confidence))

        usage = value.get("usage")
        input_tokens: int | None = None
        output_tokens: int | None = None
        cost: float | None = None
        if usage is not None:
            if not isinstance(usage, dict):
                raise DecisionError("invalid_response")
            if "input_tokens" in usage and usage["input_tokens"] is not None:
                input_tokens = _token_count(usage["input_tokens"])
            if "output_tokens" in usage and usage["output_tokens"] is not None:
                output_tokens = _token_count(usage["output_tokens"])
            if "cost" in usage and usage["cost"] is not None:
                cost = _number(usage["cost"])

        return DecisionResult(
            tuple(decisions),
            (model,),
            input_tokens,
            output_tokens,
            cost,
            0.0,
        )
    except DecisionError:
        raise
    except (KeyError, TypeError, ValueError, UnicodeError, RecursionError, OverflowError) as error:
        raise DecisionError("invalid_response") from error


async def execute_decision_batches(
    batches: Sequence[tuple[bytes, tuple[int, ...]]],
    *,
    api_key: str,
    labels: Sequence[str],
    timeout: float = 4.0,
    deadline: float | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    title: str = "GRCInsight relevance",
    endpoint: str = ENDPOINT,
    max_in_flight: int = MAX_IN_FLIGHT,
    max_response_bytes: int = MAX_RESPONSE_BYTES,
) -> DecisionResult:
    """Execute decision batches with bounded concurrency, deadlines, and cancellation."""
    if not api_key or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("A key and a finite positive timeout are required")
    started = time.monotonic()
    if not batches:
        return DecisionResult((), (), 0, 0, 0.0, 0.0)
    remaining = timeout
    if deadline is not None:
        # Preserve a small fallback opportunity inside a caller-owned budget.
        remaining = min(remaining, deadline - time.monotonic() - 1.0)
        if remaining <= 0:
            raise DecisionError("deadline")
    semaphore = asyncio.Semaphore(max_in_flight)
    try:
        async with (
            asyncio.timeout(remaining),
            httpx.AsyncClient(
                timeout=remaining,
                transport=transport,
                follow_redirects=False,
                trust_env=False,
                verify=isolated_ssl_context(),
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "X-Title": title,
                },
            ) as client,
        ):

            async def run(raw: bytes, indices: tuple[int, ...]) -> DecisionResult:
                async with semaphore:
                    async with client.stream("POST", endpoint, content=raw) as response:
                        if response.status_code != 200:
                            raise DecisionError("http_error")
                        body = bytearray()
                        async for chunk in response.aiter_bytes():
                            if len(body) + len(chunk) > max_response_bytes:
                                raise DecisionError("response_limit")
                            body.extend(chunk)
                    return parse_decision_batch(bytes(body), indices, labels=labels)

            tasks = [asyncio.create_task(run(raw, indices)) for raw, indices in batches]
            try:
                results = await asyncio.gather(*tasks)
            finally:
                # No background decision requests may survive into fallback.
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
    except (TimeoutError, httpx.TimeoutException) as error:
        raise DecisionError("timeout") from error
    except httpx.HTTPError as error:
        raise DecisionError("transport_error") from error

    input_tokens = (
        sum(result.input_tokens for result in results if result.input_tokens is not None)
        if all(result.input_tokens is not None for result in results)
        else None
    )
    output_tokens = (
        sum(result.output_tokens for result in results if result.output_tokens is not None)
        if all(result.output_tokens is not None for result in results)
        else None
    )
    cost = (
        sum(result.cost for result in results if result.cost is not None)
        if all(result.cost is not None for result in results)
        else None
    )
    return DecisionResult(
        tuple(decision for result in results for decision in result.decisions),
        tuple(dict.fromkeys(model for result in results for model in result.models)),
        input_tokens,
        output_tokens,
        cost,
        time.monotonic() - started,
    )
