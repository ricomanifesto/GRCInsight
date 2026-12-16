"""Explicit generation run outcome and typed refusal category state machine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

ROUTING_ALIASES = frozenset({"openrouter/free", "openrouter/auto"})


class RefusalCategory(StrEnum):
    """Canonical public refusal categories matching scripts/publication_state.py."""

    PROVIDER_AUTHENTICATION = "provider_authentication"
    PROVIDER_QUOTA = "provider_quota"
    PROVIDER_RATE_LIMIT = "provider_rate_limit"
    PROVIDER_DEADLINE = "provider_deadline"
    PROVIDER_PROVENANCE = "provider_provenance"
    REPORT_QUALITY = "report_quality"
    UNCLASSIFIED_PROVIDER_FAILURE = "unclassified_provider_failure"


class GenerationOutcomeKind(StrEnum):
    """Explicit terminal outcomes for a GRC report generation workflow run."""

    MODEL_READY = "model_ready"
    EVIDENCE_UNCHANGED = "evidence_unchanged"
    NO_ELIGIBLE_EVIDENCE = "no_eligible_evidence"
    FALLBACK_REFUSED = "fallback_refused"
    PRE_MODEL_FAILED = "pre_model_failed"


@dataclass(frozen=True)
class GenerationRunOutcome:
    """Validated terminal state for one generation workflow run."""

    kind: GenerationOutcomeKind
    status: Literal["completed", "failed"]
    analysis_mode: Literal["model", "fallback", "unchanged"] | None = None
    resolved_model: str = ""
    refusal_category: RefusalCategory | None = None
    fallback_reason: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, GenerationOutcomeKind):
            raise ValueError("kind must be a GenerationOutcomeKind")
        if self.refusal_category is not None and not isinstance(
            self.refusal_category, RefusalCategory
        ):
            raise ValueError("refusal_category must be a RefusalCategory or None")

        if self.kind is GenerationOutcomeKind.MODEL_READY:
            if self.status != "completed" or self.analysis_mode != "model":
                raise ValueError("model_ready requires completed status and model analysis_mode")
            cleaned_model = self.resolved_model.strip()
            if not cleaned_model or cleaned_model in ROUTING_ALIASES:
                raise ValueError("model_ready requires a non-alias attested resolved_model")
            if self.refusal_category is not None or self.fallback_reason is not None:
                raise ValueError("model_ready cannot carry a refusal_category or fallback_reason")
            return

        if self.kind is GenerationOutcomeKind.EVIDENCE_UNCHANGED:
            if self.status != "completed" or self.analysis_mode != "unchanged":
                raise ValueError(
                    "evidence_unchanged requires completed status and unchanged analysis_mode"
                )
            if self.resolved_model or self.refusal_category is not None:
                raise ValueError(
                    "evidence_unchanged requires empty resolved_model and no refusal_category"
                )
            return

        if self.kind is GenerationOutcomeKind.NO_ELIGIBLE_EVIDENCE:
            if self.status != "completed" or self.analysis_mode not in {"fallback", "unchanged"}:
                raise ValueError(
                    "no_eligible_evidence requires completed status and non-model analysis_mode"
                )
            if self.resolved_model or self.refusal_category is not None:
                raise ValueError(
                    "no_eligible_evidence requires empty resolved_model and no refusal_category"
                )
            return

        if self.kind is GenerationOutcomeKind.FALLBACK_REFUSED:
            if self.status != "completed" or self.analysis_mode != "fallback":
                raise ValueError(
                    "fallback_refused requires completed status and fallback analysis_mode"
                )
            if self.refusal_category is None:
                raise ValueError("fallback_refused requires an explicit RefusalCategory")
            if self.resolved_model:
                raise ValueError("fallback_refused requires empty resolved_model")
            return

        if self.status != "failed":
            raise ValueError("pre_model_failed requires failed status")
        if self.analysis_mode is not None or self.resolved_model or self.refusal_category:
            raise ValueError("pre_model_failed cannot carry model or refusal metadata")

    @classmethod
    def model_ready(cls, *, resolved_model: str) -> GenerationRunOutcome:
        return cls(
            kind=GenerationOutcomeKind.MODEL_READY,
            status="completed",
            analysis_mode="model",
            resolved_model=resolved_model.strip(),
            refusal_category=None,
            fallback_reason=None,
        )

    @classmethod
    def evidence_unchanged(cls) -> GenerationRunOutcome:
        return cls(
            kind=GenerationOutcomeKind.EVIDENCE_UNCHANGED,
            status="completed",
            analysis_mode="unchanged",
            resolved_model="",
            refusal_category=None,
            fallback_reason=None,
        )

    @classmethod
    def no_eligible_evidence(cls, *, fallback_reason: str | None = None) -> GenerationRunOutcome:
        return cls(
            kind=GenerationOutcomeKind.NO_ELIGIBLE_EVIDENCE,
            status="completed",
            analysis_mode="fallback",
            resolved_model="",
            refusal_category=None,
            fallback_reason=fallback_reason,
        )

    @classmethod
    def fallback_refused(
        cls, *, refusal_category: RefusalCategory, fallback_reason: str
    ) -> GenerationRunOutcome:
        return cls(
            kind=GenerationOutcomeKind.FALLBACK_REFUSED,
            status="completed",
            analysis_mode="fallback",
            resolved_model="",
            refusal_category=refusal_category,
            fallback_reason=fallback_reason,
        )

    @classmethod
    def pre_model_failed(cls) -> GenerationRunOutcome:
        return cls(
            kind=GenerationOutcomeKind.PRE_MODEL_FAILED,
            status="failed",
        )


def classify_http_status_category(status_code: int) -> RefusalCategory:
    """Map an HTTP status code from a model provider to a typed RefusalCategory."""
    if status_code == 401:
        return RefusalCategory.PROVIDER_AUTHENTICATION
    if status_code == 402:
        return RefusalCategory.PROVIDER_QUOTA
    if status_code == 429:
        return RefusalCategory.PROVIDER_RATE_LIMIT
    if status_code in {408, 504}:
        return RefusalCategory.PROVIDER_DEADLINE
    return RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE


def classify_provider_error_category(raw_code: object, error_type: str) -> RefusalCategory:
    """Map a provider error payload code and error_type to a typed RefusalCategory."""
    int_code = raw_code if type(raw_code) is int else None
    if int_code == 401 or error_type in {"authentication_error", "invalid_api_key"}:
        return RefusalCategory.PROVIDER_AUTHENTICATION
    if int_code == 402 or error_type in {"insufficient_quota", "quota_exceeded"}:
        return RefusalCategory.PROVIDER_QUOTA
    if int_code == 429 or error_type == "rate_limit_exceeded":
        return RefusalCategory.PROVIDER_RATE_LIMIT
    if int_code in {408, 504} or error_type == "timeout":
        return RefusalCategory.PROVIDER_DEADLINE
    return RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE


def classify_fallback_reason_category(reason: object) -> RefusalCategory:
    """Classify a legacy free-text fallback reason into a typed RefusalCategory."""
    text = reason.lower() if isinstance(reason, str) else ""
    if text.startswith("report quality validation failed:"):
        return RefusalCategory.REPORT_QUALITY
    if "http 401" in text or "api_key" in text:
        return RefusalCategory.PROVIDER_AUTHENTICATION
    if "http 402" in text or "insufficient_quota" in text:
        return RefusalCategory.PROVIDER_QUOTA
    if "http 429" in text:
        return RefusalCategory.PROVIDER_RATE_LIMIT
    if any(term in text for term in ("deadline", "timed out", "timeout")):
        return RefusalCategory.PROVIDER_DEADLINE
    if "model identity" in text:
        return RefusalCategory.PROVIDER_PROVENANCE
    return RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE


def classify_model_exception(exc: Exception) -> RefusalCategory:
    """Extract or derive a typed RefusalCategory from a model/provider exception."""
    explicit = getattr(exc, "refusal_category", None)
    if isinstance(explicit, RefusalCategory):
        return explicit
    if isinstance(exc, TimeoutError):
        return RefusalCategory.PROVIDER_DEADLINE
    if isinstance(exc, ValueError):
        return classify_fallback_reason_category(str(exc))
    return RefusalCategory.UNCLASSIFIED_PROVIDER_FAILURE
