"""Fixed chat route policies and completion validation."""

from dataclasses import dataclass
from enum import Enum
import json
import math

import httpx

FRAMING_RESERVE = 4096
OFFLINE_KEY = "offline-synthetic-key"
ENDPOINT_BASE = "https://openrouter.ai/api/v1"


class RouteActivation(Enum):
    DISABLED = "disabled"
    OFFLINE = "offline"


class ModelRouteError(ValueError):
    """Static refusal that contains no prompt, answer or provider body."""

    def __init__(
        self,
        message: str,
        *,
        diagnostic_stage: str | None = None,
        diagnostic_detail: str | None = None,
    ) -> None:
        super().__init__(message)
        self.diagnostic_stage = diagnostic_stage
        self.diagnostic_detail = diagnostic_detail


@dataclass(frozen=True)
class ModelRoutePolicy:
    model_id: str
    endpoint: str
    context_tokens: int
    max_output_tokens: int

    def provider_payload(self) -> dict:
        return {
            "only": [self.endpoint],
            "allow_fallbacks": False,
            "require_parameters": True,
            "data_collection": "deny",
            "zdr": True,
            "max_price": {"prompt": 2, "completion": 10, "request": 0},
        }

    def require_offline(self, activation, transport, api_key, base_url) -> None:
        if (
            activation is not RouteActivation.OFFLINE
            or type(transport) is not httpx.MockTransport
            or api_key != OFFLINE_KEY
            or base_url != ENDPOINT_BASE
        ):
            raise ModelRouteError("Selected paid model route is disabled outside offline rehearsal")

    def validate_output(self, output) -> None:
        if type(output) is not int or not 1 <= output <= self.max_output_tokens:
            raise ModelRouteError("Selected model output allowance is invalid")

    def validate_input(self, payload: dict) -> None:
        if any(type(row["content"]) is not str for row in payload["messages"]):
            raise ModelRouteError("Selected model input must be text-only")
        output = payload["max_tokens"]
        self.validate_output(output)
        # A UTF-8 byte per token is deliberately conservative for text. Include
        # the complete schema and escaped wire framing, then an explicit reserve.
        # This is a bound/estimate, not an attestation of Google's tokenizer.
        complete = {"messages": payload["messages"]}
        if "response_format" in payload:
            complete["response_format"] = payload["response_format"]
        count = len(json.dumps(complete, ensure_ascii=True).encode("utf-8")) + FRAMING_RESERVE
        if count + output > self.context_tokens:
            raise ModelRouteError(
                "Selected model input exceeds the complete-message context budget"
            )


ARGON_ROUTE = ModelRoutePolicy(
    model_id="google/gemini-4-argon",
    endpoint="google-vertex/global",
    context_tokens=1048576,
    max_output_tokens=16000,
)


def selected_route(model_id: str, provider_id: str = "openrouter") -> ModelRoutePolicy | None:
    """Recognize family ownership for refusal; only exact canonical IDs opt in.

    Normalization never turns a malformed/native/aliased request into an
    accepted route. It prevents those forms from escaping into legacy clients.
    """

    def normalized(value):
        return "/".join(part.strip().casefold() for part in value.split("/"))

    # Family names identify ownership even when a caller supplies a native or
    # wrong provider. Only the raw canonical pair below can receive the policy.
    family_names = (
        ARGON_ROUTE.model_id.split("/", 1)[1],
        "gemini-pro-latest",
    )
    parts = normalized(provider_id).split("/") + normalized(model_id).split("/")
    family = any(part.startswith(name) for part in parts for name in family_names)
    if not family:
        return None
    if provider_id != "openrouter" or model_id != ARGON_ROUTE.model_id:
        raise ModelRouteError(
            "Selected model requires its exact canonical OpenRouter identity; other forms are disabled"
        )
    return ARGON_ROUTE


def _classify_finish_reason(reason: object) -> str:
    if reason is None:
        return "missing_finish_reason"
    if reason in ("length", "content_filter", "tool_calls"):
        return str(reason)
    return "non_stop"


def _validate_completion_choice(choice: object) -> None:
    msg = "Selected model did not return one complete visible answer"
    if type(choice) is not dict:
        raise ModelRouteError(
            msg, diagnostic_stage="completion_shape", diagnostic_detail="invalid_choice"
        )
    if "error" in choice or choice.get("finish_reason") == "error":
        raise ModelRouteError(
            msg, diagnostic_stage="embedded_error", diagnostic_detail="choice_error"
        )
    if choice.get("finish_reason") != "stop":
        raise ModelRouteError(
            msg,
            diagnostic_stage="finish_reason",
            diagnostic_detail=_classify_finish_reason(choice.get("finish_reason")),
        )
    message = choice.get("message")
    if type(message) is not dict:
        raise ModelRouteError(
            msg, diagnostic_stage="completion_shape", diagnostic_detail="invalid_message"
        )
    if "error" in message:
        raise ModelRouteError(
            msg, diagnostic_stage="embedded_error", diagnostic_detail="message_error"
        )
    if message.get("refusal"):
        raise ModelRouteError(msg, diagnostic_stage="signal_conflict", diagnostic_detail="refusal")
    content = message.get("content")
    if content is None or (isinstance(content, str) and not content.strip()):
        raise ModelRouteError(
            msg, diagnostic_stage="completion_shape", diagnostic_detail="empty_content"
        )
    if not isinstance(content, str):
        raise ModelRouteError(
            msg, diagnostic_stage="completion_shape", diagnostic_detail="non_text_content"
        )


def validate_completion(payload: dict, model_id: str, max_tokens: int) -> dict | None:
    """Accept complete visible output; account for reasoning inside completion."""
    header_msg = "Selected model completion identity or tier is invalid"
    if "error" in payload:
        raise ModelRouteError(
            header_msg, diagnostic_stage="embedded_error", diagnostic_detail="top_level_error"
        )
    if payload.get("model") != model_id:
        raise ModelRouteError(
            header_msg, diagnostic_stage="provenance", diagnostic_detail="model_mismatch"
        )
    if payload.get("service_tier") not in (None, "default"):
        raise ModelRouteError(
            header_msg, diagnostic_stage="provenance", diagnostic_detail="service_tier"
        )
    choices = payload.get("choices")
    if type(choices) is not list or len(choices) != 1:
        raise ModelRouteError(
            header_msg, diagnostic_stage="completion_shape", diagnostic_detail="choices_shape"
        )
    _validate_completion_choice(choices[0])
    raw = payload.get("usage")
    if raw is None:
        return None  # Missing accounting is unknown, never zero cost.
    if type(raw) is not dict:
        raise ModelRouteError(
            "Selected model usage is invalid",
            diagnostic_stage="usage_validation",
            diagnostic_detail="invalid_usage",
        )
    result = {}
    for name in ("prompt_tokens", "completion_tokens", "total_tokens", "cost"):
        if name not in raw:
            continue
        value = raw[name]
        allowed = (int, float) if name == "cost" else (int,)
        if type(value) not in allowed or not 0 <= value <= 2**53 or not math.isfinite(value):
            raise ModelRouteError(
                "Selected model usage is invalid",
                diagnostic_stage="usage_validation",
                diagnostic_detail="invalid_usage_value",
            )
        result[name] = value
    details = raw.get("completion_tokens_details")
    if details is not None:
        if type(details) is not dict:
            raise ModelRouteError(
                "Selected model usage is invalid",
                diagnostic_stage="usage_validation",
                diagnostic_detail="invalid_usage_details",
            )
        if "reasoning_tokens" in details:
            value = details["reasoning_tokens"]
            if type(value) is not int or not 0 <= value <= result.get("completion_tokens", -1):
                raise ModelRouteError(
                    "Selected model reasoning accounting is invalid",
                    diagnostic_stage="usage_validation",
                    diagnostic_detail="invalid_reasoning_tokens",
                )
            result["reasoning_tokens"] = value
    if result.get("completion_tokens", 0) > max_tokens:
        raise ModelRouteError(
            "Selected model combined output exceeded its allowance",
            diagnostic_stage="usage_validation",
            diagnostic_detail="token_limit_exceeded",
        )
    return result


# Reserve the entire context as input even when some of it is needed for output.
BACKUP_CONTEXT = 1_048_576
BACKUP_CAP_USD = 0.17
PROMPT_NANODOLLARS = 150
COMPLETION_NANODOLLARS = 600
# Billed costs arrive as floats, so a bill at the maximum rate can differ in the
# last digits. Half the smallest price unit absorbs that and no real charge.
ROUNDING_USD = 0.5e-9


def _backup_limit(prompt: int, completion: int) -> float:
    return (prompt * PROMPT_NANODOLLARS + completion * COMPLETION_NANODOLLARS) / 1_000_000_000


def backup_provider(base_url: str, messages: list[dict], max_tokens: int) -> dict:
    """Refuse before sending if one complete text request cannot be covered."""
    if (
        base_url != ENDPOINT_BASE
        or any(type(row["content"]) is not str for row in messages)
        or len(json.dumps(messages, ensure_ascii=True)) + FRAMING_RESERVE + max_tokens
        > BACKUP_CONTEXT
        or not _backup_limit(BACKUP_CONTEXT, max_tokens) <= BACKUP_CAP_USD
    ):
        raise ModelRouteError(
            "Backup request outside the allowed route or budget",
            diagnostic_stage="preflight",
            diagnostic_detail="preflight_refused",
        )
    return {
        "only": ["digitalocean"],
        "allow_fallbacks": False,
        "require_parameters": True,
        "data_collection": "deny",
        "zdr": True,
        "max_price": {
            "prompt": PROMPT_NANODOLLARS / 1000,
            "completion": COMPLETION_NANODOLLARS / 1000,
            "request": 0,
            "image": 0,
        },
    }


def validate_backup_usage(payload: dict, usage: dict | None) -> None:
    """Require measured token billing, with no external key or tool charges."""
    if (
        not usage
        or not {"prompt_tokens", "completion_tokens", "total_tokens", "cost"} <= usage.keys()
    ):
        raise ModelRouteError(
            "Backup accounting is missing",
            diagnostic_stage="usage_validation",
            diagnostic_detail="missing_usage",
        )
    prompt = usage["prompt_tokens"]
    completion = usage["completion_tokens"]
    raw = payload["usage"]
    if (
        prompt <= 0
        or completion <= 0
        or prompt + completion != usage["total_tokens"]
        or usage["total_tokens"] > BACKUP_CONTEXT
        or usage["cost"] > min(BACKUP_CAP_USD, _backup_limit(prompt, completion) + ROUNDING_USD)
    ):
        raise ModelRouteError(
            "Backup usage outside the allowed budget",
            diagnostic_stage="usage_validation",
            diagnostic_detail="usage_budget_exceeded",
        )
    if raw.get("is_byok") is not False or payload.get("is_byok", False) is not False:
        raise ModelRouteError(
            "Backup usage outside the allowed budget",
            diagnostic_stage="usage_validation",
            diagnostic_detail="byok_unconfirmed",
        )
    # Provider cost details break down the same inference. Discounts can
    # reduce the billed cost below upstream prices. No separate fees apply.
    costs = {
        "upstream_inference_cost": _backup_limit(prompt, completion) + ROUNDING_USD,
        "upstream_inference_prompt_cost": _backup_limit(prompt, 0) + ROUNDING_USD,
        "upstream_inference_completions_cost": _backup_limit(0, completion) + ROUNDING_USD,
        "server_tool_cost": 0,
    }
    details = raw.get("cost_details", {})
    if not isinstance(details, dict) or any(
        key not in costs
        or (value is not None and (type(value) not in (float, int) or not 0 <= value <= costs[key]))
        for key, value in details.items()
    ):
        raise ModelRouteError(
            "Unexpected backup charge",
            diagnostic_stage="usage_validation",
            diagnostic_detail="unexpected_charge",
        )
    counters = {
        "server_tool_use": {"web_search_requests": 0, "web_fetch_requests": 0},
        "prompt_tokens_details": {
            "cached_tokens": prompt,
            "cache_write_tokens": 0,
            "audio_tokens": 0,
            "image_tokens": 0,
            "video_tokens": 0,
        },
        "completion_tokens_details": {
            "reasoning_tokens": completion,
            "audio_tokens": 0,
            "image_tokens": 0,
            "accepted_prediction_tokens": 0,
            "rejected_prediction_tokens": 0,
        },
    }
    if "server_tool_use" in payload or not raw.keys() <= {
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "cost",
        "is_byok",
        "cost_details",
        *counters,
    }:
        raise ModelRouteError(
            "Unexpected backup accounting",
            diagnostic_stage="usage_validation",
            diagnostic_detail="unexpected_usage_keys",
        )
    for name, limits in counters.items():
        counts = raw.get(name, {})
        if not isinstance(counts, dict) or any(
            type(value) is not int or not 0 <= value <= limits.get(key, -1)
            for key, value in counts.items()
        ):
            raise ModelRouteError(
                "Unexpected backup token or tool usage",
                diagnostic_stage="usage_validation",
                diagnostic_detail="unexpected_usage_counters",
            )
