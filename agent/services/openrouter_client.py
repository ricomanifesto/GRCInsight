"""OpenRouter chat completions client for Lambda model calls."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from enum import Enum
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

    def reset(self, *, alternate: bool = False) -> None:
        self.phase = None
        self.configured = False
        self.alternate = alternate
        self.state = "preflight" if alternate else None
        self.started = self.budget = None
        self.elapsed_ms = self.remaining_ms = None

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
        return (
            f"model_failure phase={self.phase} leg={leg} dispatch={dispatch} completion={completion} "
            f"alternate_reason={reason} elapsed_ms={elapsed} remaining_ms={remaining}"
        )


model_failure: ContextVar[ModelFailure | None] = ContextVar("model_failure", default=None)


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
            except ModelRouteError:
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
                    return await client.post("/chat/completions", json=payload, timeout=remaining)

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
                            raise OpenRouterError("OpenRouter did not confirm a full completion")
                        usage = self._validate_routed_completion(decoded, model, max_tokens)
                    elif route is not None:
                        usage = validate_completion(decoded, model.model_id, self.max_tokens)
                    else:
                        return self._extract_generation(decoded)
                    generation = self._extract_generation(decoded)
                    return OpenRouterGeneration(generation.text, generation.resolved_model, usage)
                except TimeoutError as exc:
                    error = OpenRouterError(
                        "OpenRouter request deadline exceeded",
                        transport_timeout=True,
                        retryable=True,
                        refusal_category=RefusalCategory.PROVIDER_DEADLINE,
                    )
                    if attempt + 1 >= attempts:
                        raise error from exc
                except httpx.RequestError as exc:
                    error = OpenRouterError(
                        "OpenRouter request failed",
                        transport_timeout=isinstance(exc, httpx.TimeoutException),
                        retryable=True,
                        refusal_category=(
                            RefusalCategory.PROVIDER_DEADLINE
                            if isinstance(exc, httpx.TimeoutException)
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
        try:
            payload = response.json(object_pairs_hook=_unique_fields) if response.content else {}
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
            error = self._provider_error(
                envelope.get("error", {}),
                response.status_code,
                envelope=envelope,
                retry_after=retry_after,
            )
            if observation and error.rejection_reason is not None:
                observation.state = "rejected"
            raise error
        if not isinstance(payload, dict):
            raise OpenRouterError("OpenRouter returned invalid JSON", retryable=True)
        return payload

    def _check_errors(self, payload: dict[str, Any]) -> None:
        """A completion can contain conflicting errors, even with HTTP success."""
        errors = [payload["error"]] if "error" in payload else []
        invalid = bool(payload.get("refusal"))
        choices = payload.get("choices", [])
        if isinstance(choices, list):
            for choice in choices:
                if not isinstance(choice, dict):
                    invalid = True
                    continue
                message = choice.get("message") or {}
                if not isinstance(message, dict) or message.get("refusal") or choice.get("refusal"):
                    invalid = True
                elif "error" in message:
                    errors.append(message["error"])
                if "error" in choice or choice.get("finish_reason") == "error":
                    errors.append(choice.get("error"))
                if choice.get("finish_reason") == "content_filter":
                    invalid = True
        if errors or invalid:
            failures = [self._provider_error(error) for error in errors]
            for failure in failures:
                if not failure.retryable:
                    raise failure
            if invalid or len(errors) != 1 or choices or "usage" in payload:
                raise OpenRouterError("OpenRouter returned a conflicting completion")
            raise failures[0]

    def _validate_routed_completion(
        self, payload: dict, model: OpenRouterModel, max_tokens: int
    ) -> dict | None:
        if payload.get("model") != model.model_id or (
            model == PAID_BACKUP and payload.get("provider") not in ("DigitalOcean", "digitalocean")
        ):
            raise OpenRouterError(
                "OpenRouter returned a different model",
                refusal_category=RefusalCategory.PROVIDER_PROVENANCE,
            )
        try:
            usage = validate_completion(payload, model.model_id, max_tokens)
            if model == PAID_BACKUP:
                validate_backup_usage(payload, usage)
        except ModelRouteError:
            raise OpenRouterError("OpenRouter returned an invalid completion") from None
        # A stop on the choice cannot override a denial or truncation elsewhere.
        choice = payload["choices"][0]
        for part in (payload, choice, choice["message"]):
            if (
                part.get("finish_reason", "stop") != "stop"
                or part.get("native_finish_reason") not in (None, "stop", "STOP", "end_turn")
                or part.get("refusal") is not None
                or "error" in part
                or "content_filter" in part
                or (model == PAID_BACKUP and (part.get("tool_calls") or part.get("function_call")))
                or part.get("type")
                not in (None, "chat.completion", "message", "text", "output_text")
                or part.get("status") not in (None, "completed", "success", "ok", 200, "200")
                or part.get("status_code") not in (None, 200, "200")
            ):
                raise OpenRouterError("OpenRouter returned conflicting completion signals")
        if model == PAID_BACKUP:
            return usage
        if usage is not None and "cost" in usage and usage["cost"] != 0:
            raise OpenRouterError(
                "OpenRouter returned a nonzero cost",
                refusal_category=RefusalCategory.PROVIDER_QUOTA,
            )

        return None

    def _extract_generation(self, payload: dict[str, Any]) -> OpenRouterGeneration:
        resolved_model = payload.get("model")
        if not isinstance(resolved_model, str):
            raise OpenRouterError(
                "OpenRouter response did not include resolved model identity",
                retryable=True,
                refusal_category=RefusalCategory.PROVIDER_PROVENANCE,
            )
        resolved_model = resolved_model.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{1,255}", resolved_model):
            raise OpenRouterError(
                "OpenRouter response included invalid resolved model identity",
                retryable=True,
                refusal_category=RefusalCategory.PROVIDER_PROVENANCE,
            )

        choices = payload.get("choices")
        if not isinstance(choices, list):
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
            logger.warning("OpenRouter completion reached the token limit without text")
        raise OpenRouterError(
            "OpenRouter response did not include text output",
            retryable=True,
        )

    def _provider_error(
        self,
        error: Any,
        status: int | None = None,
        *,
        envelope: dict[str, Any] | None = None,
        retry_after: float | None = None,
    ) -> OpenRouterError:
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
        return OpenRouterError(
            message,
            retryable=retryable,
            rejection_reason=rejection_reason,
            refusal_category=classify_http_status_category(category_code),
            retry_after=retry_after,
        )
