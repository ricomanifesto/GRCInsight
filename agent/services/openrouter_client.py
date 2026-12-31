"""OpenRouter chat completions client for Lambda model calls."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from enum import Enum
import json
import random
import re
import time
from time import monotonic
from types import MappingProxyType
from typing import Any, Literal

import httpx
from loguru import logger
from core.run_outcome import (
    RefusalCategory,
    classify_http_status_category,
)
from core.runtime import parse_retry_after
from services.model_route import (
    ModelRouteError,
    RouteActivation,
    backup_provider,
    selected_route,
    validate_backup_usage,
    validate_completion,
)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
SERVER_MAX_OUTPUT_TOKENS = 16000
ANALYSIS_TIMEOUT_SECONDS = 360.0
EXTENDED_PLAN_TIMEOUT_SECONDS = 600.0
EXTENDED_PLAN_TOKENS = 32000
RETRY_BASE_DELAY_SECONDS = 0.5
MAX_RETRY_DELAY_SECONDS = 30.0
MIN_RETRY_ATTEMPT_MARGIN_SECONDS = 1.0
POLICY_REFUSAL_STOP_REASONS = frozenset(
    {
        "content_filter",
        "safety",
        "refusal",
        "recitation",
        "prohibited_content",
    }
)


def _policy_refusal_stop_reason(part: Mapping[str, Any]) -> str | None:
    """Return a normalized deterministic policy/safety refusal stop reason, if any."""
    for field in ("finish_reason", "native_finish_reason"):
        value = part.get(field)
        if isinstance(value, str):
            normalized = value.strip().casefold()
            if normalized in POLICY_REFUSAL_STOP_REASONS:
                return normalized
    return None


def _default_retry_jitter(base_delay: float) -> float:
    return random.uniform(0.0, base_delay * 0.25)


def validate_output_limit(value) -> None:
    if type(value) is not int or not 1 <= value <= SERVER_MAX_OUTPUT_TOKENS:
        raise ValueError("Model output allowance exceeds the server policy")


class GenerationMode(Enum):
    TEXT = "text"
    REPORT_PLAN = "report_plan"


@dataclass(frozen=True)
class OpenRouterModel:
    """Validated OpenRouter provider and model identifiers."""

    model_id: str
    provider_id: str = "openrouter"


FREE_LIGHTNING = OpenRouterModel("nvidia/nemotron-3.5-lightning:free")
FREE_ULTRA = OpenRouterModel("nvidia/nemotron-3-ultra-550b-a55b:free")
FREE_GLM = OpenRouterModel("z-ai/glm-5.3:free")
PAID_BACKUP = OpenRouterModel("deepseek/deepseek-v4.1-flash-1214")
FREE_ALTERNATES = (FREE_GLM, FREE_ULTRA)
FallbackModels = Mapping[GenerationMode, OpenRouterModel]
NO_FALLBACKS: FallbackModels = MappingProxyType({})


@dataclass(frozen=True)
class OpenRouterGeneration:
    """Provider-attested text and the upstream model that generated it."""

    text: str
    resolved_model: str
    usage: dict[str, int | float] | None = None


def parse_openrouter_model(model_name: str) -> OpenRouterModel:
    """Parse the required openrouter/provider-model configuration."""
    provider, separator, model_id = model_name.partition("/")
    if provider != "openrouter" or not separator or not model_id:
        raise ValueError("Model must use openrouter/provider-model format")
    return OpenRouterModel(model_id=model_id)


def validate_extended_report_budget(model: OpenRouterModel, max_tokens: int) -> None:
    if model != FREE_LIGHTNING or max_tokens != SERVER_MAX_OUTPUT_TOKENS:
        raise ValueError("The extended report budget requires free Lightning and 16000 base tokens")


class OpenRouterError(RuntimeError):
    """Raised when OpenRouter cannot return usable model output."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        rejection_reason: Literal["provider_rate_limit", "provider_unavailable"] | None = None,
        sent: bool = True,
        transport_timeout: bool = False,
        refusal_category: RefusalCategory = RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.rejection_reason = rejection_reason
        self.sent = sent
        self.transport_timeout = transport_timeout
        self.refusal_category = refusal_category
        self.retry_after = retry_after


ALLOWED_HTTP_STATUS = frozenset(
    {
        "none",
        "200",
        "2xx_other",
        "400",
        "401",
        "402",
        "403",
        "404",
        "408",
        "422",
        "429",
        "4xx_other",
        "500",
        "502",
        "503",
        "504",
        "5xx_other",
        "other",
    }
)
ALLOWED_FAILURE_STAGES = frozenset(
    {
        "preflight",
        "transport_timeout",
        "transport_error",
        "http_error",
        "json_decode",
        "embedded_error",
        "http_status_unconfirmed",
        "provenance",
        "completion_shape",
        "finish_reason",
        "usage_validation",
        "signal_conflict",
        "unknown",
    }
)
ALLOWED_FAILURE_DETAILS = frozenset(
    {
        "none",
        "unknown",
        "budget_exhausted",
        "preflight_refused",
        "deadline",
        "request_error",
        "non_json_body",
        "unmapped_status",
        "empty_body",
        "conflicting_fields",
        "error_code_mismatch",
        "error_fields",
        "metadata_keys",
        "provider_rate_limit",
        "provider_unavailable",
        "duplicate_key",
        "invalid_json",
        "top_level_error",
        "choice_error",
        "message_error",
        "embedded_error_field",
        "non_200_success",
        "model_mismatch",
        "provider_mismatch",
        "service_tier",
        "missing_model",
        "invalid_model",
        "choices_shape",
        "invalid_choice",
        "invalid_message",
        "empty_content",
        "non_text_content",
        "missing_choices",
        "length",
        "content_filter",
        "tool_calls",
        "missing_finish_reason",
        "non_stop",
        "native_finish_reason",
        "invalid_usage",
        "invalid_usage_value",
        "invalid_usage_details",
        "invalid_reasoning_tokens",
        "token_limit_exceeded",
        "missing_usage",
        "byok_unconfirmed",
        "usage_budget_exceeded",
        "unexpected_charge",
        "unexpected_usage_keys",
        "unexpected_usage_counters",
        "nonzero_free_cost",
        "refusal",
        "unexpected_type",
        "unexpected_status",
        "unexpected_status_code",
    }
)
_EXACT_HTTP_STATUS = {
    200: "200",
    400: "400",
    401: "401",
    402: "402",
    403: "403",
    404: "404",
    408: "408",
    422: "422",
    429: "429",
    500: "500",
    502: "502",
    503: "503",
    504: "504",
}


def _classify_http_status(status: int | None) -> str:
    if type(status) is not int:
        return "none"
    if status in _EXACT_HTTP_STATUS:
        return _EXACT_HTTP_STATUS[status]
    if 200 <= status <= 299:
        return "2xx_other"
    if 400 <= status <= 499:
        return "4xx_other"
    if 500 <= status <= 599:
        return "5xx_other"
    return "other"


def _conflicting_signal(part: dict[str, Any], model: OpenRouterModel) -> tuple[str, str] | None:
    finish_reason = part.get("finish_reason", "stop")
    if finish_reason != "stop":
        detail = (
            "missing_finish_reason"
            if finish_reason is None
            else (
                str(finish_reason)
                if finish_reason in ("length", "content_filter", "tool_calls")
                else "non_stop"
            )
        )
        return ("finish_reason", detail)
    if part.get("native_finish_reason") not in (None, "stop", "STOP", "end_turn"):
        return ("finish_reason", "native_finish_reason")
    if part.get("refusal") is not None:
        return ("signal_conflict", "refusal")
    if "error" in part:
        return ("embedded_error", "embedded_error_field")
    if "content_filter" in part:
        return ("signal_conflict", "content_filter")
    if model == PAID_BACKUP and (part.get("tool_calls") or part.get("function_call")):
        return ("signal_conflict", "tool_calls")
    if part.get("type") not in (None, "chat.completion", "message", "text", "output_text"):
        return ("signal_conflict", "unexpected_type")
    if part.get("status") not in (None, "completed", "success", "ok", 200, "200"):
        return ("signal_conflict", "unexpected_status")
    if part.get("status_code") not in (None, 200, "200"):
        return ("signal_conflict", "unexpected_status_code")
    return None


@dataclass
class ModelFailure:
    """Invocation-local CLI diagnostics, independent of routing and report provenance."""

    started: float | None = None
    budget: float | None = None
    alternate: bool = False
    state: Literal["transport", "budget", "preflight", "response", "rejected"] | None = None
    phase: Literal["analysis", "report_plan", "report_correction"] | None = None
    configured: bool = False
    elapsed_ms: int | None = None
    remaining_ms: int | None = None
    http_status: str = "none"
    failure_stage: str = "unknown"
    failure_detail: str = "none"

    def reset(self, *, alternate: bool = False) -> None:
        self.phase = None
        self.configured = False
        self.alternate = alternate
        self.state = "preflight" if alternate else None
        self.started = self.budget = None
        self.elapsed_ms = self.remaining_ms = None
        self.http_status = "none"
        self.failure_stage = "unknown"
        self.failure_detail = "none"

    def record_http_status(self, status: int | None) -> None:
        self.http_status = _classify_http_status(status)

    def record_failure(self, stage: str, detail: str | None = None) -> None:
        self.failure_stage = (
            stage if type(stage) is str and stage in ALLOWED_FAILURE_STAGES else "unknown"
        )
        if detail is None:
            self.failure_detail = "none"
        elif type(detail) is str and detail in ALLOWED_FAILURE_DETAILS:
            self.failure_detail = detail
        else:
            self.failure_detail = "unknown"

    def start_request(self) -> None:
        self.reset(alternate=self.alternate)
        self.state = "transport"
        try:
            started = monotonic()
            if type(started) in (float, int) and started >= 0:
                self.started = started
        except Exception:
            pass  # An observation must not interrupt a request.

    def finish(self, mode: GenerationMode, *, correction: bool, configured: bool) -> None:
        self.phase = "analysis" if mode is GenerationMode.TEXT else "report_plan"
        if correction:
            self.phase = "report_correction"
        self.configured = configured
        # Project the effective shared budget from the original deadline check.
        # The observer's clock may have a different origin from the client's.
        try:
            if self.started is None:
                return
            now = monotonic()
            if type(now) not in (float, int):
                return
            elapsed = now - self.started
            if not 0 <= elapsed <= 86400:
                return
            self.elapsed_ms = int(elapsed * 1000)
            if self.budget is not None and -86400 <= self.budget <= 86400:
                self.remaining_ms = int(max(0, self.budget - elapsed) * 1000)
        except Exception:
            return

    def diagnostic(self) -> str | None:
        if type(self.phase) is not str or self.phase not in (
            "analysis",
            "report_plan",
            "report_correction",
        ):
            return None
        evidence = {
            "transport": ("unknown", "unknown"),
            "response": ("response_observed", "unknown"),
            "rejected": ("response_observed", "rejection_confirmed"),
            "budget": ("not_sent", "not_started"),
            "preflight": ("not_sent", "not_started"),
        }
        if type(self.state) is not str or self.state not in evidence:
            return None
        leg = "alternate" if self.alternate else "primary"
        dispatch, completion = evidence[self.state]
        if self.state in ("budget", "preflight"):
            reason = "budget_exhausted" if self.state == "budget" else "preflight_refused"
        elif self.alternate:
            reason = "alternate_exhausted"
        elif self.phase == "report_correction":
            reason = "correction"
        elif not self.configured:
            reason = "unconfigured"
        elif self.state == "rejected":
            reason = "attempt_limit"
        else:
            reason = "no_confirmed_rejection"

        def milliseconds(value: int | None) -> str:
            return str(value) if type(value) is int and 0 <= value <= 86400000 else "unknown"

        elapsed = milliseconds(self.elapsed_ms)
        remaining = milliseconds(self.remaining_ms)
        http_status = (
            self.http_status
            if type(self.http_status) is str and self.http_status in ALLOWED_HTTP_STATUS
            else "none"
        )
        failure_stage = (
            self.failure_stage
            if type(self.failure_stage) is str and self.failure_stage in ALLOWED_FAILURE_STAGES
            else "unknown"
        )
        if self.failure_detail is None:
            failure_detail = "none"
        elif type(self.failure_detail) is str and self.failure_detail in ALLOWED_FAILURE_DETAILS:
            failure_detail = self.failure_detail
        else:
            failure_detail = "unknown"
        return (
            f"model_failure phase={self.phase} leg={leg} dispatch={dispatch} completion={completion} "
            f"alternate_reason={reason} elapsed_ms={elapsed} remaining_ms={remaining} "
            f"http_status={http_status} failure_stage={failure_stage} failure_detail={failure_detail}"
        )


model_failure: ContextVar[ModelFailure | None] = ContextVar("model_failure", default=None)


def _record_model_failure(stage: str, detail: str | None = None) -> None:
    if observation := model_failure.get():
        observation.record_failure(stage, detail)


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise OpenRouterError("Duplicate response field")
    return fields


class OpenRouterClient:
    """Small async client for OpenRouter chat completions."""

    def __init__(
        self,
        *,
        api_key: str,
        max_tokens: int,
        base_url: str = OPENROUTER_BASE_URL,
        timeout: float = 120.0,
        total_timeout: float | None = None,
        deadline: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        max_attempts: int = 2,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        jitter: Callable[[float], float] = _default_retry_jitter,
        activation: RouteActivation = RouteActivation.DISABLED,
        extended_report_budget: bool = False,
    ) -> None:
        validate_output_limit(max_tokens)
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if timeout <= 0:
            raise ValueError("timeout must be greater than zero")
        if total_timeout is not None and total_timeout <= 0:
            raise ValueError("total_timeout must be greater than zero")
        self.api_key = api_key
        self.max_tokens = max_tokens
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.total_timeout = total_timeout
        self.transport = transport
        self.max_attempts = max_attempts
        self.clock = clock
        self._sleep = sleep
        self._jitter = jitter
        self._deadline = deadline
        self._total_timeout_applied = False
        self.activation = activation
        self.extended_report_budget = extended_report_budget

    def _prepare_alternate(
        self, client: httpx.AsyncClient, payload: dict[str, Any], model: OpenRouterModel
    ) -> int:
        max_tokens = self.max_tokens
        validate_output_limit(max_tokens)
        payload.update(model=model.model_id, max_tokens=max_tokens)
        if model in (PAID_BACKUP, FREE_GLM):
            payload["reasoning"] = {"effort": "low", "exclude": True}
        if model == PAID_BACKUP:
            try:
                payload["provider"] = backup_provider(
                    str(client.base_url).rstrip("/"),
                    payload["messages"],
                    max_tokens,
                )
            except ModelRouteError as exc:
                _record_model_failure(
                    exc.diagnostic_stage or "preflight",
                    exc.diagnostic_detail or "preflight_refused",
                )
                raise OpenRouterError("Backup request refused", sent=False) from None
        return max_tokens

    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: OpenRouterModel,
        title: str,
        mode: GenerationMode = GenerationMode.TEXT,
        single_free_attempt: bool = False,
        start_on_backup: bool = False,
        fallback_on_rejection: OpenRouterModel | None = None,
        on_retry: Callable[[OpenRouterError], None] | None = None,
    ) -> OpenRouterGeneration:
        """Generate text and retain OpenRouter's resolved upstream model."""
        route = selected_route(model.model_id, model.provider_id)
        if route is not None:
            route.require_offline(self.activation, self.transport, self.api_key, self.base_url)
        else:
            validate_output_limit(self.max_tokens)
            # These documented model forms can add separately billed server
            # search/tools, outside provider token price ceilings.
            if any(
                part.strip().casefold() == "online" for part in model.model_id.split(":")[1:]
            ) or re.search(r"@\s*preset\s*/", model.model_id, re.IGNORECASE):
                raise ValueError("Unowned indirect model configuration is disabled")
        if not isinstance(mode, GenerationMode):
            raise ValueError("Unsupported generation mode")
        max_tokens = self.max_tokens
        attempt_timeout = self.timeout
        if single_free_attempt and model not in (FREE_LIGHTNING, *FREE_ALTERNATES):
            raise ValueError("Unsupported free model route")
        if fallback_on_rejection is not None and (
            model != FREE_LIGHTNING
            or single_free_attempt is not True
            or fallback_on_rejection not in (*FREE_ALTERNATES, PAID_BACKUP)
        ):
            raise ValueError("Unsupported backup route")
        if start_on_backup and (
            start_on_backup is not True
            or fallback_on_rejection != PAID_BACKUP
            or self.extended_report_budget is not True
        ):
            raise ValueError("Unsupported initial route")
        if single_free_attempt and model in FREE_ALTERNATES:
            attempt_timeout = min(self.timeout, ANALYSIS_TIMEOUT_SECONDS)
        elif self.extended_report_budget is True:
            validate_extended_report_budget(model, max_tokens)
            if mode is GenerationMode.REPORT_PLAN:
                max_tokens = EXTENDED_PLAN_TOKENS
                attempt_timeout = min(self.timeout, EXTENDED_PLAN_TIMEOUT_SECONDS)
            else:
                attempt_timeout = min(self.timeout, ANALYSIS_TIMEOUT_SECONDS)
        payload: dict[str, Any] = {
            "model": model.model_id,
            "max_tokens": max_tokens,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if route is None:
            # Every unowned chat route is free-only, including aliases/routers
            # and caller-selected IDs without a :free suffix.
            payload["provider"] = {
                "allow_fallbacks": False,
                "max_price": {"prompt": 0, "completion": 0, "request": 0, "image": 0},
            }
        if single_free_attempt and model == FREE_GLM:
            payload["reasoning"] = {"effort": "low", "exclude": True}
        if route is not None:
            payload.update(
                provider=route.provider_payload(),
                service_tier="default",
                reasoning={"effort": "low", "exclude": True},
            )
            if mode is GenerationMode.REPORT_PLAN:
                from core.report_plan import report_plan_response_format

                payload["response_format"] = report_plan_response_format()
            route.validate_input(payload)
        # A paid operation has one transport attempt. The free route retains
        # its established retry behavior and caller deadline.
        attempts = 1 if route is not None or single_free_attempt else self.max_attempts
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
            transport=self.transport,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "X-Title": title,
            },
        ) as client:

            if start_on_backup:
                if observation := model_failure.get():
                    observation.state = "preflight"
                model = PAID_BACKUP
                max_tokens = self._prepare_alternate(client, payload, model)
                attempt_timeout = min(self.timeout, ANALYSIS_TIMEOUT_SECONDS)
                fallback_on_rejection = None

            async def post(limit: float) -> httpx.Response:
                remaining = min(limit, self._remaining_timeout())
                async with asyncio.timeout(remaining):
                    # ASCII escapes keep the size estimate exact and stop a malformed
                    # character in source text from failing the request.
                    return await client.post(
                        "/chat/completions", content=json.dumps(payload), timeout=remaining
                    )

            for attempt in range(attempts):
                try:
                    response = await post(attempt_timeout)
                    # Only decoding this Lightning HTTP response can trigger one
                    # switch. A raised transport exception carries no authority.
                    try:
                        decoded = self._decode_payload(response)
                    except OpenRouterError as rejection:
                        if (
                            fallback_on_rejection is None
                            or self.max_attempts < 2
                            or response.status_code not in (429, 503)
                            or rejection.rejection_reason is None
                        ):
                            raise
                        if on_retry is not None:
                            on_retry(rejection)
                        if observation := model_failure.get():
                            observation.reset(alternate=True)
                        model = fallback_on_rejection
                        max_tokens = self._prepare_alternate(client, payload, model)
                        response = await post(min(self.timeout, ANALYSIS_TIMEOUT_SECONDS))
                        decoded = self._decode_payload(response)
                    if route is None:
                        self._check_errors(decoded)
                    if single_free_attempt:
                        if response.status_code != 200:
                            _record_model_failure("http_status_unconfirmed", "non_200_success")
                            raise OpenRouterError("OpenRouter did not confirm a full completion")
                        usage = self._validate_routed_completion(decoded, model, max_tokens)
                    elif route is not None:
                        usage = self._validate_selected_route_completion(decoded, model.model_id)
                    else:
                        return self._extract_generation(decoded)
                    generation = self._extract_generation(decoded)
                    return OpenRouterGeneration(generation.text, generation.resolved_model, usage)
                except TimeoutError as exc:
                    _record_model_failure("transport_timeout", "deadline")
                    error = OpenRouterError(
                        "OpenRouter request deadline exceeded",
                        transport_timeout=True,
                        retryable=True,
                        refusal_category=RefusalCategory.PROVIDER_DEADLINE,
                    )
                    if attempt + 1 >= attempts:
                        raise error from exc
                except httpx.RequestError as exc:
                    is_timeout = isinstance(exc, httpx.TimeoutException)
                    _record_model_failure(
                        "transport_timeout" if is_timeout else "transport_error",
                        "deadline" if is_timeout else "request_error",
                    )
                    error = OpenRouterError(
                        "OpenRouter request failed",
                        transport_timeout=is_timeout,
                        retryable=True,
                        refusal_category=(
                            RefusalCategory.PROVIDER_DEADLINE
                            if is_timeout
                            else RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE
                        ),
                    )
                    if attempt + 1 >= attempts:
                        raise error from exc
                except OpenRouterError as failure:
                    if not failure.retryable or attempt + 1 >= attempts:
                        raise
                    error = failure
                await self._wait_before_retry(attempt, error, on_retry)

        raise OpenRouterError("OpenRouter request failed")

    async def _wait_before_retry(
        self,
        attempt: int,
        error: OpenRouterError,
        on_retry: Callable[[OpenRouterError], None] | None,
    ) -> None:
        delay = self._retry_delay(attempt, error)
        if delay is None:
            raise error
        if on_retry is not None:
            on_retry(error)
        if delay > 0:
            await self._sleep(delay)

    def _retry_delay(self, attempt: int, error: OpenRouterError) -> float | None:
        """Compute bounded backoff with jitter and Retry-After; return None to fail fast."""
        base_delay = RETRY_BASE_DELAY_SECONDS * (2**attempt)
        jitter = max(0.0, float(self._jitter(base_delay)))
        delay = max(base_delay + jitter, error.retry_after or 0.0)
        if self._deadline is not None:
            remaining = self._deadline - self.clock()
            if remaining <= 0:
                self._remaining_timeout()
            if delay > MAX_RETRY_DELAY_SECONDS or delay >= (
                remaining - MIN_RETRY_ATTEMPT_MARGIN_SECONDS
            ):
                return None
        elif delay > MAX_RETRY_DELAY_SECONDS:
            return None
        return delay

    def _remaining_timeout(self) -> float:
        """Return this attempt's limit within all workflow runtime budgets."""
        observation = model_failure.get()
        if observation:
            observation.start_request()
        now = self.clock()
        if self.total_timeout is not None and not self._total_timeout_applied:
            total_deadline = now + self.total_timeout
            self._deadline = (
                total_deadline if self._deadline is None else min(self._deadline, total_deadline)
            )
            self._total_timeout_applied = True

        if self._deadline is None:
            return self.timeout

        remaining = self._deadline - now
        if observation:
            observation.budget = remaining
        if remaining <= 0:
            if observation:
                observation.state = "budget"
                observation.record_failure("preflight", "budget_exhausted")
            raise OpenRouterError(
                "OpenRouter total request budget exceeded",
                sent=False,
                refusal_category=RefusalCategory.PROVIDER_DEADLINE,
            )
        return min(self.timeout, remaining)

    def _decode_payload(self, response: httpx.Response) -> dict[str, Any]:
        observation = model_failure.get()
        if observation:
            observation.state = "response"
            observation.record_http_status(response.status_code)
        try:
            payload = response.json(object_pairs_hook=_unique_fields) if response.content else {}
        except OpenRouterError:
            if observation:
                observation.record_failure("json_decode", "duplicate_key")
            raise
        except ValueError:
            payload = None
        if not response.is_success:
            # An HTTP status alone can justify a retry on the original route.
            # Only a bare, corroborating error object can justify switching.
            envelope = payload if isinstance(payload, dict) else {}
            retry_after = (
                parse_retry_after(response.headers.get("Retry-After"))
                if response.status_code in (429, 503)
                else None
            )
            error, detail = self._analyze_provider_error(
                envelope.get("error", {}),
                response.status_code,
                envelope=envelope,
                retry_after=retry_after,
                has_content=bool(response.content),
                valid_json_dict=isinstance(payload, dict),
            )
            if observation:
                observation.record_failure("http_error", detail)
                if error.rejection_reason is not None:
                    observation.state = "rejected"
            raise error
        if not isinstance(payload, dict):
            if observation:
                observation.record_failure("json_decode", "invalid_json")
            raise OpenRouterError("OpenRouter returned invalid JSON", retryable=True)
        return payload

    def _check_errors(self, payload: dict[str, Any]) -> None:
        """A completion can contain conflicting errors, even with HTTP success."""
        has_top_level_error = "error" in payload
        errors = [payload["error"]] if has_top_level_error else []
        has_refusal = bool(payload.get("refusal"))
        has_choice_error = False
        has_message_error = False
        has_content_filter = _policy_refusal_stop_reason(payload) is not None
        invalid = has_refusal or has_content_filter
        choices = payload.get("choices", [])
        if isinstance(choices, list):
            for choice in choices:
                if not isinstance(choice, dict):
                    invalid = True
                    continue
                message = choice.get("message") or {}
                if not isinstance(message, dict) or message.get("refusal") or choice.get("refusal"):
                    invalid = True
                    if (
                        isinstance(message, dict)
                        and message.get("refusal")
                        or choice.get("refusal")
                    ):
                        has_refusal = True
                elif "error" in message:
                    has_message_error = True
                    errors.append(message["error"])
                if "error" in choice or choice.get("finish_reason") == "error":
                    has_choice_error = True
                    errors.append(choice.get("error"))
                if _policy_refusal_stop_reason(choice) is not None or (
                    isinstance(message, dict) and _policy_refusal_stop_reason(message) is not None
                ):
                    has_content_filter = True
                    invalid = True
        if errors or invalid:
            if observation := model_failure.get():
                if has_top_level_error:
                    observation.record_failure("embedded_error", "top_level_error")
                elif has_choice_error:
                    observation.record_failure("embedded_error", "choice_error")
                elif has_message_error:
                    observation.record_failure("embedded_error", "message_error")
                elif has_content_filter:
                    observation.record_failure("finish_reason", "content_filter")
                elif has_refusal:
                    observation.record_failure("signal_conflict", "refusal")
                else:
                    observation.record_failure("completion_shape", "invalid_choice")
            failures = [self._analyze_provider_error(error)[0] for error in errors]
            for failure in failures:
                if not failure.retryable:
                    raise failure
            if invalid or len(errors) != 1 or choices or "usage" in payload:
                raise OpenRouterError("OpenRouter returned a conflicting completion")
            raise failures[0]

    def _validate_selected_route_completion(
        self, payload: dict[str, Any], model_id: str
    ) -> dict | None:
        try:
            return validate_completion(payload, model_id, self.max_tokens)
        except ModelRouteError as exc:
            _record_model_failure(
                exc.diagnostic_stage or "unknown",
                exc.diagnostic_detail or "none",
            )
            raise

    def _validate_routed_completion(
        self, payload: dict, model: OpenRouterModel, max_tokens: int
    ) -> dict | None:
        if payload.get("model") != model.model_id or (
            model == PAID_BACKUP and payload.get("provider") not in ("DigitalOcean", "digitalocean")
        ):
            if observation := model_failure.get():
                detail = (
                    "model_mismatch"
                    if payload.get("model") != model.model_id
                    else "provider_mismatch"
                )
                observation.record_failure("provenance", detail)
            raise OpenRouterError(
                "OpenRouter returned a different model",
                refusal_category=RefusalCategory.PROVIDER_PROVENANCE,
            )
        try:
            usage = validate_completion(payload, model.model_id, max_tokens)
            if model == PAID_BACKUP:
                validate_backup_usage(payload, usage)
        except ModelRouteError as exc:
            if observation := model_failure.get():
                observation.record_failure(
                    exc.diagnostic_stage or "unknown",
                    exc.diagnostic_detail or "none",
                )
            raise OpenRouterError("OpenRouter returned an invalid completion") from None
        # A stop on the choice cannot override a denial or truncation elsewhere.
        choice = payload["choices"][0]
        for part in (payload, choice, choice["message"]):
            conflict = _conflicting_signal(part, model)
            if conflict is not None:
                if observation := model_failure.get():
                    observation.record_failure(*conflict)
                raise OpenRouterError("OpenRouter returned conflicting completion signals")
        if model == PAID_BACKUP:
            return usage
        if usage is not None and "cost" in usage and usage["cost"] != 0:
            if observation := model_failure.get():
                observation.record_failure("usage_validation", "nonzero_free_cost")
            raise OpenRouterError(
                "OpenRouter returned a nonzero cost",
                refusal_category=RefusalCategory.PROVIDER_QUOTA,
            )

        return None

    def _extract_generation(self, payload: dict[str, Any]) -> OpenRouterGeneration:
        resolved_model = payload.get("model")
        if not isinstance(resolved_model, str):
            if observation := model_failure.get():
                observation.record_failure("provenance", "missing_model")
            raise OpenRouterError(
                "OpenRouter response did not include resolved model identity",
                retryable=True,
                refusal_category=RefusalCategory.PROVIDER_PROVENANCE,
            )
        resolved_model = resolved_model.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{1,255}", resolved_model):
            if observation := model_failure.get():
                observation.record_failure("provenance", "invalid_model")
            raise OpenRouterError(
                "OpenRouter response included invalid resolved model identity",
                retryable=True,
                refusal_category=RefusalCategory.PROVIDER_PROVENANCE,
            )

        choices = payload.get("choices")
        if not isinstance(choices, list):
            if observation := model_failure.get():
                observation.record_failure("completion_shape", "missing_choices")
            raise OpenRouterError(
                "OpenRouter response did not include choices",
                retryable=True,
            )

        text_parts = []
        for choice in choices:
            if not isinstance(choice, dict):
                continue
            message = choice.get("message")
            if isinstance(message, dict):
                content = message.get("content")
                if isinstance(content, str) and content.strip():
                    text_parts.append(content)

        if text_parts:
            return OpenRouterGeneration(
                text="\n".join(text_parts),
                resolved_model=resolved_model,
            )

        if any(isinstance(c, dict) and c.get("finish_reason") == "length" for c in choices):
            if observation := model_failure.get():
                observation.record_failure("finish_reason", "length")
            logger.warning("OpenRouter completion reached the token limit without text")
        else:
            if observation := model_failure.get():
                observation.record_failure("completion_shape", "empty_content")
        raise OpenRouterError(
            "OpenRouter response did not include text output",
            retryable=True,
        )

    def _analyze_provider_error(
        self,
        error: Any,
        status: int | None = None,
        *,
        envelope: dict[str, Any] | None = None,
        retry_after: float | None = None,
        has_content: bool = True,
        valid_json_dict: bool = True,
    ) -> tuple[OpenRouterError, str]:
        """Use only known signals. A denial or unknown field defeats a retry hint."""
        envelope = envelope or {}
        fields: dict[str, Any] = error if isinstance(error, dict) else {}
        metadata: dict[str, Any] = fields.get("metadata", {})
        invalid = not isinstance(error, dict)
        codes = [status] if status is not None else []
        types = {
            "authentication_error": 401,
            "invalid_api_key": 401,
            "insufficient_quota": 402,
            "quota_exceeded": 402,
            "rate_limit_exceeded": 429,
            "provider_overloaded": 503,
            "provider_unavailable": 503,
            "timeout": 504,
        }
        signal_keys = {"code", "type", "error_type", "status", "status_code"}
        for source in (envelope, envelope.get("metadata", {}), fields, metadata):
            if not isinstance(source, dict):
                invalid = True
                continue
            if source.keys() & {"choices", "usage", "output", "refusal", "content", "completion"}:
                invalid = True
            for key in signal_keys.intersection(source):
                value = source[key]
                if key in {"type", "error_type"} and isinstance(value, str) and value in types:
                    codes.append(types[value])
                elif (
                    key in {"code", "status", "status_code"}
                    and type(value) in (int, str)
                    and re.fullmatch(r"[1-5][0-9]{2}", str(value))
                ):
                    codes.append(int(value))
                else:
                    invalid = True
        retryable = (
            bool(codes) and not invalid and all(c in {408, 429, 502, 503, 504} for c in codes)
        )
        category_code = next((c for c in (401, 402, 403, 408, 504, 429) if c in codes), 0)
        message = (
            f"OpenRouter chat completion failed: HTTP {status}"
            if status
            else "OpenRouter generation failed: unknown"
        )
        # Only an explicit pre-generation rejection can authorize another model.
        # Keep this distinct from the legacy same-model retry policy.
        rejection_reason = None
        if (
            retryable
            and status in {429, 503}
            and envelope.keys() == {"error"}
            and type(fields.get("code")) is int
            and fields["code"] == status
            and all(c == status for c in codes)
            and fields.keys() <= signal_keys | {"metadata", "message"}
            and metadata.keys() <= signal_keys | {"provider_name"}
            and isinstance(fields.get("message", ""), str)
            and isinstance(metadata.get("provider_name", ""), str)
        ):
            rejection_reason = "provider_rate_limit" if status == 429 else "provider_unavailable"
        if has_content and not valid_json_dict:
            detail = "non_json_body"
        elif status not in {429, 503}:
            detail = "unmapped_status"
        elif rejection_reason is not None:
            detail = rejection_reason
        elif not has_content:
            detail = "empty_body"
        elif invalid or not all(c == status for c in codes) or envelope.keys() != {"error"}:
            detail = "conflicting_fields"
        elif type(fields.get("code")) is not int or fields["code"] != status:
            detail = "error_code_mismatch"
        elif not (fields.keys() <= signal_keys | {"metadata", "message"}) or not isinstance(
            fields.get("message", ""), str
        ):
            detail = "error_fields"
        elif not (metadata.keys() <= signal_keys | {"provider_name"}) or not isinstance(
            metadata.get("provider_name", ""), str
        ):
            detail = "metadata_keys"
        else:
            detail = "conflicting_fields"
        return (
            OpenRouterError(
                message,
                retryable=retryable,
                rejection_reason=rejection_reason,
                refusal_category=classify_http_status_category(category_code),
                retry_after=retry_after,
            ),
            detail,
        )
