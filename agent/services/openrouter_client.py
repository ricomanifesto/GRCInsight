"""OpenRouter chat completions client for Lambda model calls."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
import json
import re
import time
from typing import Any

import httpx
from loguru import logger
from core.run_outcome import (
    RefusalCategory,
    classify_http_status_category,
    classify_provider_error_category,
)
from services.model_route import RouteActivation, selected_route, validate_completion

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
SERVER_MAX_OUTPUT_TOKENS = 16000
ANALYSIS_TIMEOUT_SECONDS = 360.0
EXTENDED_PLAN_TIMEOUT_SECONDS = 600.0
EXTENDED_PLAN_TOKENS = 32000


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
        refusal_category: RefusalCategory = RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE,
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.refusal_category = refusal_category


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
        self._deadline = deadline
        self._total_timeout_applied = False
        self.activation = activation
        self.extended_report_budget = extended_report_budget

    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: OpenRouterModel,
        title: str,
        mode: GenerationMode = GenerationMode.TEXT,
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
        if self.extended_report_budget is True:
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
        attempts = 1 if route is not None else self.max_attempts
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
            for attempt in range(attempts):
                try:
                    remaining = min(attempt_timeout, self._remaining_timeout())
                    async with asyncio.timeout(remaining):
                        response = await client.post(
                            "/chat/completions",
                            json=payload,
                            timeout=remaining,
                        )
                    self._raise_for_status(response)
                    decoded = self._decode_payload(response)
                    if route is not None:
                        usage = validate_completion(decoded, model.model_id, self.max_tokens)
                        generation = self._extract_generation(decoded)
                        return OpenRouterGeneration(
                            generation.text, generation.resolved_model, usage
                        )
                    return self._extract_generation(decoded)
                except TimeoutError as exc:
                    error = OpenRouterError(
                        "OpenRouter request deadline exceeded",
                        retryable=True,
                        refusal_category=RefusalCategory.PROVIDER_DEADLINE,
                    )
                    if attempt + 1 >= attempts:
                        raise error from exc
                except httpx.RequestError as exc:
                    error = OpenRouterError(
                        "OpenRouter request failed",
                        retryable=True,
                        refusal_category=(
                            RefusalCategory.PROVIDER_DEADLINE
                            if isinstance(exc, httpx.TimeoutException)
                            else RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE
                        ),
                    )
                    if attempt + 1 >= attempts:
                        raise error from exc
                except OpenRouterError as error:
                    if not error.retryable or attempt + 1 >= attempts:
                        raise

        raise OpenRouterError("OpenRouter request failed")

    def _remaining_timeout(self) -> float:
        """Return this attempt's limit within all workflow runtime budgets."""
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
        if remaining <= 0:
            raise OpenRouterError(
                "OpenRouter total request budget exceeded",
                refusal_category=RefusalCategory.PROVIDER_DEADLINE,
            )
        return min(self.timeout, remaining)

    def _raise_for_status(self, response: httpx.Response) -> None:
        if response.is_success:
            return
        raise OpenRouterError(
            f"OpenRouter chat completion failed: HTTP {response.status_code}",
            retryable=response.status_code in {408, 429, 502, 503, 504},
            refusal_category=classify_http_status_category(response.status_code),
        )

    def _decode_payload(self, response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json()
        except json.JSONDecodeError as exc:
            raise OpenRouterError("OpenRouter returned invalid JSON", retryable=True) from exc
        if not isinstance(payload, dict):
            raise OpenRouterError("OpenRouter returned invalid JSON", retryable=True)
        return payload

    def _extract_generation(self, payload: dict[str, Any]) -> OpenRouterGeneration:
        error = payload.get("error")
        if isinstance(error, dict):
            raise self._provider_error(error)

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
            choice_error = choice.get("error")
            if isinstance(choice_error, dict) or choice.get("finish_reason") == "error":
                raise self._provider_error(choice_error or {})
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

    def _provider_error(self, error: dict[str, Any]) -> OpenRouterError:
        def token(value) -> str:
            if type(value) is int and 0 <= value <= 999999:
                return str(value)
            if type(value) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value):
                return value
            return "unknown"

        raw_code = error.get("code")
        code = token(raw_code)
        metadata = error.get("metadata")
        error_type = token(metadata.get("error_type")) if isinstance(metadata, dict) else "unknown"
        retryable_codes = {408, 429, 502, 503, 504}
        retryable_types = {
            "provider_overloaded",
            "provider_unavailable",
            "rate_limit_exceeded",
            "timeout",
        }
        return OpenRouterError(
            f"OpenRouter generation failed: {code}",
            retryable=(type(raw_code) is int and raw_code in retryable_codes)
            or error_type in retryable_types,
            refusal_category=classify_provider_error_category(raw_code, error_type),
        )
