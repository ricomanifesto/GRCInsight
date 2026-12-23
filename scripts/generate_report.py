#!/usr/bin/env python3
"""Direct CLI runner for GRCInsight report generation.

Executes ``core.workflow.run_grc_analysis_endpoint`` directly and writes an
atomic JSON payload compatible with ``scripts/compose_site_report.py``,
``scripts/publication_state.py``, and ``scripts/relevance_diagnostics.py``.
"""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from types import MappingProxyType
from typing import Any
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]
AGENT_DIR = REPO_ROOT / "agent"
if str(AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(AGENT_DIR))

from config.settings import settings  # noqa: E402
from core.run_outcome import GenerationOutcomeKind, RefusalCategory  # noqa: E402
from core.runtime import (  # noqa: E402
    reset_model_deadline,
    reset_report_id,
    set_model_deadline,
    set_report_id,
)
from core.versioning import (  # noqa: E402
    REPORT_DATA_SCHEMA_VERSION,
    resolve_source_revision,
)
from core.workflow import run_grc_analysis_endpoint  # noqa: E402
from models.api import APIError, GRCAnalysisConfig, WorkflowResponse  # noqa: E402
from services.openrouter_client import (  # noqa: E402
    FREE_LIGHTNING,
    FREE_ALTERNATES,
    PAID_BACKUP,
    FallbackModels,
    GenerationMode,
    ModelFailure,
    model_failure,
    parse_openrouter_model,
    validate_extended_report_budget,
)
from services.stage_routing import STAGES, StageRouting  # noqa: E402
from services.model_route_provenance import (  # noqa: E402
    ModelRouteAttemptObservation,
    ModelRouteAttemptOutcome,
    ModelRouteProvenance,
    ModelRoutePurpose,
)

DEFAULT_LLM_MODEL = "openrouter/nvidia/nemotron-3.5-lightning:free"
DEFAULT_MAX_TOKENS = 8000
DEFAULT_FOCUS_AREAS = ("governance", "compliance", "risk")
VALID_RELEVANCE_MODES = frozenset({"off", "shadow", "enabled"})
_SENTRYDIGEST_PUBLIC_FEED_URL = "https://sentrydigest.ricomanifesto.com/feed.xml"
_SENTRYDIGEST_PUBLIC_SIGNALS_URL = "https://sentrydigest.ricomanifesto.com/cve-signals.json"
_SENTRYDIGEST_RAW_FEED_RE = re.compile(
    r"^https://raw\.githubusercontent\.com/ricomanifesto/SentryDigest/([0-9a-f]{40})/feed\.xml$"
)


@dataclass(frozen=True)
class RuntimeConfig:
    model: str
    max_tokens: int
    focus_areas: tuple[str, ...]
    relevance_mode: str
    relevance_min_probability: float
    relevance_timeout_seconds: float
    fallback_models: FallbackModels
    stage_routing: StageRouting | None = None
    deadline_seconds: float | None = None
    archive_dir: Path | None = None
    current_manifest: Path | None = None
    cve_signals_url: str = ""
    extended_report_budget: bool = False


def default_report_id(now: datetime | None = None) -> str:
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    millis = current.microsecond // 1000
    return f"report_{current.strftime('%Y%m%d_%H%M%S')}_{millis:03d}"


def _validate_openrouter_model(value: str, label: str) -> str:
    cleaned = value.strip()
    if (
        not cleaned
        or re.search(r"\s", cleaned)
        or not cleaned.startswith("openrouter/")
        or not cleaned.removeprefix("openrouter/").strip()
    ):
        raise ValueError(
            f"Invalid {label}; report generation requires openrouter/provider-model format"
        )
    return cleaned


def _validate_feed_url(feed_url: str) -> str:
    if not isinstance(feed_url, str) or not feed_url or re.search(r"\s", feed_url):
        raise ValueError("Invalid feed URL; expected http(s) URL without whitespace")
    parsed = urlparse(feed_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Invalid feed URL; expected http(s) URL without whitespace")
    return feed_url


def default_cve_signals_url(feed_url: str) -> str:
    """Derive the sibling SentryDigest cve-signals.json URL for known feed URLs."""
    if feed_url == _SENTRYDIGEST_PUBLIC_FEED_URL:
        return _SENTRYDIGEST_PUBLIC_SIGNALS_URL
    match = _SENTRYDIGEST_RAW_FEED_RE.fullmatch(feed_url)
    if match is not None:
        sha = match.group(1)
        return (
            f"https://raw.githubusercontent.com/ricomanifesto/SentryDigest/{sha}/cve-signals.json"
        )
    return ""


def _validate_cve_signals_url(url: str) -> str:
    if not isinstance(url, str):
        raise ValueError(
            "Invalid CVE_SIGNALS_URL; expected empty string or http(s) URL without whitespace"
        )
    if url == "":
        return ""
    try:
        return _validate_feed_url(url)
    except ValueError:
        raise ValueError(
            "Invalid CVE_SIGNALS_URL; expected empty string or http(s) URL without whitespace"
        ) from None


def _validate_bounded_float(
    raw: str,
    name: str,
    *,
    minimum: float,
    maximum: float,
    exclusive_min: bool = False,
) -> float:
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"Invalid {name}") from None
    if (
        not math.isfinite(value)
        or value > maximum
        or value < minimum
        or (exclusive_min and value == minimum)
    ):
        raise ValueError(f"Invalid {name}")
    return value


def _stage_policy(env: Mapping[str, str]) -> StageRouting:
    key = env.get("GRC_ADMISSION_KEY")
    if key is None:
        return StageRouting()  # A standalone opt-in has no cross-run history.
    if not env.get("RUNNER_TEMP"):
        raise ValueError("Missing deadline state directory")
    try:
        with (Path(env["RUNNER_TEMP"]) / "model-deadlines.json").open("rb") as stream:
            raw = stream.read(2049)
    except OSError:
        raw = b""
    return StageRouting.load(key, raw if len(raw) <= 2048 else b"")


def validate_runtime_config(
    env: Mapping[str, str],
    *,
    model: str | None = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    extended_report_budget: bool = False,
    focus_areas: list[str] | tuple[str, ...] | None = None,
    deadline_seconds: float | None = None,
    feed_url: str | None = None,
    archive_dir: Path | None = None,
    current_manifest: Path | None = None,
    cve_signals_url: str | None = None,
) -> RuntimeConfig:
    """Validate model, relevance, token cap, deadline, and feed inputs fail-closed."""
    if feed_url is not None:
        _validate_feed_url(feed_url)

    env_model = env.get("LLM_MODEL")
    if env_model is not None:
        _validate_openrouter_model(env_model, "LLM_MODEL")

    selected_model = model if model is not None else (env_model or DEFAULT_LLM_MODEL)
    validated_model = _validate_openrouter_model(selected_model, "LLM_MODEL")
    lightning = validated_model == f"openrouter/{FREE_LIGHTNING.model_id}"
    allowed = {f"openrouter/{m.model_id}": m for m in FREE_ALTERNATES}
    fallback_models = {}
    for name, mode in (
        ("GRC_ANALYSIS_FALLBACK_MODEL", GenerationMode.TEXT),
        ("GRC_REPORT_FALLBACK_MODEL", GenerationMode.REPORT_PLAN),
    ):
        alternate = env.get(name, "")
        if not alternate.strip():
            if lightning:
                fallback_models[mode] = PAID_BACKUP
        elif alternate != "off":
            if not lightning or alternate not in allowed:
                raise ValueError(f"Invalid {name}; expected off or a free fallback for Lightning")
            fallback_models[mode] = allowed[alternate]

    routing = env.get("GRC_STAGE_ROUTING", "off")
    if routing not in ("on", "off"):
        raise ValueError("Invalid GRC_STAGE_ROUTING")
    stage_routing = routing == "on" and PAID_BACKUP in fallback_models.values()
    if stage_routing and extended_report_budget is not True:
        raise ValueError("Stage routing requires the extended budget and 16000 base tokens")

    if (
        isinstance(max_tokens, bool)
        or not isinstance(max_tokens, int)
        or not 1 <= max_tokens <= 16000
    ):
        raise ValueError("Invalid max_tokens; expected integer between 1 and 16000")
    if extended_report_budget is True:
        validate_extended_report_budget(parse_openrouter_model(selected_model), max_tokens)

    relevance_mode = env["GRC_RELEVANCE_MODE"] if "GRC_RELEVANCE_MODE" in env else "off"
    if relevance_mode not in VALID_RELEVANCE_MODES:
        raise ValueError("Invalid GRC_RELEVANCE_MODE")

    min_prob_raw = (
        env["GRC_RELEVANCE_MIN_PROBABILITY"] if "GRC_RELEVANCE_MIN_PROBABILITY" in env else "0.95"
    )
    min_probability = _validate_bounded_float(
        min_prob_raw,
        "GRC_RELEVANCE_MIN_PROBABILITY",
        minimum=0.5,
        maximum=1.0,
        exclusive_min=False,
    )

    timeout_raw = (
        env["GRC_RELEVANCE_TIMEOUT_SECONDS"] if "GRC_RELEVANCE_TIMEOUT_SECONDS" in env else "4"
    )
    timeout_seconds = _validate_bounded_float(
        timeout_raw,
        "GRC_RELEVANCE_TIMEOUT_SECONDS",
        minimum=0.0,
        maximum=10.0,
        exclusive_min=True,
    )

    validated_deadline: float | None = None
    if deadline_seconds is not None:
        if (
            isinstance(deadline_seconds, bool)
            or not math.isfinite(deadline_seconds)
            or deadline_seconds <= 0.0
        ):
            raise ValueError("Invalid deadline_seconds; expected positive finite number")
        validated_deadline = float(deadline_seconds)

    resolved_signals_url = ""
    if "CVE_SIGNALS_URL" in env:
        resolved_signals_url = _validate_cve_signals_url(env["CVE_SIGNALS_URL"])
    if cve_signals_url is not None:
        resolved_signals_url = _validate_cve_signals_url(cve_signals_url)
    elif "CVE_SIGNALS_URL" not in env:
        resolved_signals_url = default_cve_signals_url(feed_url or "")

    areas = tuple(focus_areas) if focus_areas is not None else DEFAULT_FOCUS_AREAS
    return RuntimeConfig(
        model=validated_model,
        fallback_models=MappingProxyType(fallback_models),
        stage_routing=_stage_policy(env) if stage_routing else None,
        extended_report_budget=extended_report_budget,
        max_tokens=max_tokens,
        focus_areas=areas,
        relevance_mode=relevance_mode,
        relevance_min_probability=min_probability,
        relevance_timeout_seconds=timeout_seconds,
        deadline_seconds=validated_deadline,
        archive_dir=archive_dir,
        current_manifest=current_manifest,
        cve_signals_url=resolved_signals_url,
    )


def _format_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _sanitize_error(error: APIError | None) -> str:
    if error is None:
        return "Report generation failed"
    code = re.sub(r"\s+", " ", str(error.code or "")).strip()[:64]
    message = re.sub(r"\s+", " ", str(error.message or "")).strip()[:200]
    if code and message:
        return f"{code}: {message}"
    return message or code or "Report generation failed"


def _build_route_provenance(metadata: Mapping[str, Any]) -> dict[str, Any]:
    raw_requested = str(metadata.get("requested_model") or "").strip()
    resolved_model = str(metadata.get("resolved_model") or "").strip()
    analysis_mode = str(metadata.get("analysis_mode") or "").strip()
    outcome = str(metadata.get("outcome") or "").strip()
    fallback_reason = str(metadata.get("fallback_reason") or "").strip()
    refusal_category = str(metadata.get("refusal_category") or "").strip()

    provider: str | None = None
    requested_model_id = raw_requested
    if raw_requested.startswith("openrouter/"):
        provider = "openrouter"
        requested_model_id = raw_requested.removeprefix("openrouter/").strip()

    requested_models = [requested_model_id] if requested_model_id else []
    requested_providers = [provider] if provider else []

    attempts: list[ModelRouteAttemptObservation] = []
    if analysis_mode == "unchanged" or outcome == GenerationOutcomeKind.NO_ELIGIBLE_EVIDENCE.value:
        pass
    elif resolved_model and analysis_mode != "fallback":
        selected_model = (
            requested_model_id
            if requested_model_id
            and (
                resolved_model == requested_model_id
                or resolved_model.startswith(f"{requested_model_id}-")
            )
            else resolved_model
        )
        attempts.append(
            ModelRouteAttemptObservation(
                requested_model=requested_model_id or resolved_model,
                selected_model=selected_model,
                actual_model=resolved_model,
                provider=provider or "openrouter",
                outcome=ModelRouteAttemptOutcome.SUCCEEDED,
                error_code=None,
                retryable=False,
                purpose=ModelRoutePurpose.REPORT,
            )
        )
    elif requested_model_id or analysis_mode == "fallback":
        error_code = refusal_category or ("model_unavailable" if fallback_reason else "fallback")
        attempts.append(
            ModelRouteAttemptObservation(
                requested_model=requested_model_id or "unknown",
                selected_model=requested_model_id or "unknown",
                actual_model=None,
                provider=provider,
                outcome=ModelRouteAttemptOutcome.FAILED,
                error_code=error_code,
                retryable=False,
                purpose=ModelRoutePurpose.REPORT,
            )
        )

    return ModelRouteProvenance.summarize(
        requested_models=requested_models,
        requested_providers=requested_providers,
        attempts=attempts,
    ).to_dict()


def _resolve_outcome_kind(status: str, result: WorkflowResponse) -> str | None:
    if status == "failed":
        return GenerationOutcomeKind.PRE_MODEL_FAILED.value
    if result.outcome is not None:
        return result.outcome.value
    if result.metadata is not None:
        if result.metadata.outcome is not None:
            return result.metadata.outcome.value
        if result.metadata.analysis_mode == "model":
            return GenerationOutcomeKind.MODEL_READY.value
        if result.metadata.analysis_mode == "unchanged":
            return GenerationOutcomeKind.EVIDENCE_UNCHANGED.value
        if result.metadata.analysis_mode == "fallback":
            return GenerationOutcomeKind.FALLBACK_REFUSED.value
    return None


def serialize_report_data(
    report_id: str,
    result: WorkflowResponse,
    *,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Serialize WorkflowResponse to the report-data.json contract."""
    status = result.status if result.status in {"completed", "failed"} else "failed"
    outcome = _resolve_outcome_kind(status, result)
    payload: dict[str, Any] = {
        "schema_version": REPORT_DATA_SCHEMA_VERSION,
        "source_revision": resolve_source_revision(env),
        "id": report_id,
        "status": status,
    }
    if outcome is not None:
        payload["outcome"] = outcome
    if result.report is not None:
        payload["title"] = result.report.title
        payload["content"] = result.report.content
        payload["generated_at"] = _format_utc(result.report.generated_at)
    if result.metadata is not None:
        metadata = result.metadata.model_dump(mode="json")
        if outcome is not None and not metadata.get("outcome"):
            metadata["outcome"] = outcome
        metadata["route_provenance"] = result.metadata.route_provenance or _build_route_provenance(
            metadata
        )
        payload["metadata"] = metadata
    else:
        payload["metadata"] = {}
    if status == "failed" or result.error is not None:
        payload["error"] = _sanitize_error(result.error)
    return payload


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Write JSON atomically via a temporary sibling file and os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def _log_route_attempts(result: WorkflowResponse) -> None:
    """Use workflow observations only. Serialization may synthesize a route summary."""
    provenance = result.metadata.route_provenance if result.metadata else None
    attempts = provenance.get("attempts") if isinstance(provenance, dict) else None
    if sys.stderr is None or not isinstance(attempts, list):
        return

    stages = (ModelRoutePurpose.ANALYSIS.value, ModelRoutePurpose.REPORT.value)
    models = tuple(model.model_id for model in (FREE_LIGHTNING, *FREE_ALTERNATES, PAID_BACKUP))
    outcomes = tuple(outcome.value for outcome in ModelRouteAttemptOutcome)
    errors = (*RefusalCategory, "provider_unavailable")
    for attempt in attempts:
        if not isinstance(attempt, dict):
            continue
        stage = attempt.get("purpose")
        model = attempt.get("selected_model")
        outcome = attempt.get("outcome")
        if not all(type(field) is str for field in (stage, model, outcome)):
            continue
        if stage not in stages or model not in models or outcome not in outcomes:
            continue
        line = f"model_attempt stage={stage} model={model} outcome={outcome}"
        if outcome == ModelRouteAttemptOutcome.FAILED.value:
            code = attempt.get("error_code")
            if type(code) is not str or code not in errors:
                code = "unknown"
            line += f" error_code={code}"
        try:
            # Avoid a buffered retry at shutdown changing a successful exit to 120.
            os.write(sys.stderr.fileno(), (line + "\n").encode("ascii"))
        except (AttributeError, OSError, TypeError, ValueError):
            return


def _apply_runtime_settings(
    runtime_config: RuntimeConfig, env: Mapping[str, str]
) -> dict[str, Any]:
    previous = {
        "llm_model": settings.llm_model,
        "grc_relevance_mode": settings.grc_relevance_mode,
        "grc_relevance_min_probability": settings.grc_relevance_min_probability,
        "grc_relevance_timeout_seconds": settings.grc_relevance_timeout_seconds,
        "openrouter_api_key": settings.openrouter_api_key,
        "cve_signals_url": settings.cve_signals_url,
    }
    settings.llm_model = runtime_config.model
    settings.grc_relevance_mode = runtime_config.relevance_mode  # type: ignore[assignment]
    settings.grc_relevance_min_probability = runtime_config.relevance_min_probability
    settings.grc_relevance_timeout_seconds = runtime_config.relevance_timeout_seconds
    settings.cve_signals_url = runtime_config.cve_signals_url
    if "OPENROUTER_API_KEY" in env:
        settings.openrouter_api_key = env["OPENROUTER_API_KEY"]
    return previous


def _restore_runtime_settings(previous: Mapping[str, Any]) -> None:
    for key, value in previous.items():
        setattr(settings, key, value)


async def execute_generation(
    *,
    feed_url: str,
    runtime_config: RuntimeConfig,
    report_id: str,
    env: Mapping[str, str],
    clock=None,
    current_manifest_path: Path | str | None = None,
) -> WorkflowResponse:
    previous_settings = _apply_runtime_settings(runtime_config, env)
    clock_fn = time.monotonic if clock is None else clock
    model_deadline = (
        clock_fn() + runtime_config.deadline_seconds
        if runtime_config.deadline_seconds is not None
        else None
    )
    deadline_token = set_model_deadline(model_deadline)
    report_token = set_report_id(report_id)
    try:
        analysis_config = GRCAnalysisConfig(
            model=runtime_config.model,
            max_tokens=runtime_config.max_tokens,
            focus_areas=list(runtime_config.focus_areas),
        )
        workflow_kwargs: dict[str, Any] = {"model_deadline": model_deadline}
        if runtime_config.stage_routing:
            workflow_kwargs["stage_routing"] = runtime_config.stage_routing
        if runtime_config.fallback_models:
            workflow_kwargs["fallback_models"] = runtime_config.fallback_models
        if runtime_config.extended_report_budget is True:
            workflow_kwargs["extended_report_budget"] = True
        if runtime_config.archive_dir is not None:
            workflow_kwargs["archive_dir"] = runtime_config.archive_dir
        effective_manifest = (
            current_manifest_path
            if current_manifest_path is not None
            else runtime_config.current_manifest
        )
        if effective_manifest is not None:
            workflow_kwargs["current_manifest_path"] = effective_manifest
        return await run_grc_analysis_endpoint(
            feed_url,
            analysis_config,
            **workflow_kwargs,
        )
    finally:
        reset_report_id(report_token)
        reset_model_deadline(deadline_token)
        _restore_runtime_settings(previous_settings)


class _BudgetArgument(argparse.Action):
    """Detect conflicting assignments before opting into extended limits."""

    def __call__(self, parser, namespace, values, option_string=None):
        seen = vars(namespace).setdefault("_budget_arguments", set())
        if self.dest in seen:
            namespace.repeated_budget_argument = True
        seen.add(self.dest)
        setattr(namespace, self.dest, values)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate a GRCInsight report directly.")
    parser.add_argument("--feed-url", required=True, help="RSS feed URL to analyze")
    parser.add_argument(
        "--model",
        action=_BudgetArgument,
        default=None,
        help="OpenRouter model route (defaults to LLM_MODEL env or server default)",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        action=_BudgetArgument,
        default=DEFAULT_MAX_TOKENS,
        help=f"Maximum completion tokens (default: {DEFAULT_MAX_TOKENS})",
    )
    parser.add_argument(
        "--extended-report-budget",
        action="count",
        default=0,
        help="Allow 32000 report-plan tokens on free Lightning with --max-tokens 16000",
    )
    parser.add_argument(
        "--focus-areas",
        nargs="+",
        default=list(DEFAULT_FOCUS_AREAS),
        help="Analysis focus areas (default: governance compliance risk)",
    )
    parser.add_argument(
        "--report-id",
        default=None,
        help="Report handle recorded in report-data.json and runtime diagnostics",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("report-data.json"),
        help="Output JSON file path (default: report-data.json)",
    )
    parser.add_argument(
        "--deadline-seconds",
        action=_BudgetArgument,
        type=float,
        default=None,
        help="Bounded model deadline in seconds from start",
    )
    parser.add_argument(
        "--archive-dir",
        type=Path,
        default=None,
        help="Optional archive directory for bounded prior-report context lookup",
    )
    parser.add_argument(
        "--current-manifest",
        type=Path,
        default=None,
        help="Optional current evidence-manifest.json for unchanged-evidence deduplication",
    )
    parser.add_argument(
        "--cve-signals-url",
        default=None,
        help=(
            "Optional exploitation-signals-v1 JSON URL "
            "(empty string disables automatic SentryDigest derivation)"
        ),
    )
    return parser


def main(argv: list[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    effective_env = os.environ if env is None else env

    try:
        if args.extended_report_budget and (
            args.extended_report_budget != 1 or getattr(args, "repeated_budget_argument", False)
        ):
            raise ValueError("Repeated extended budget arguments")
        runtime_config = validate_runtime_config(
            effective_env,
            model=args.model,
            max_tokens=args.max_tokens,
            extended_report_budget=bool(args.extended_report_budget),
            focus_areas=args.focus_areas,
            deadline_seconds=args.deadline_seconds,
            feed_url=args.feed_url,
            archive_dir=args.archive_dir,
            current_manifest=args.current_manifest,
            cve_signals_url=args.cve_signals_url,
        )
    except ValueError as exc:
        print(f"Configuration validation failed: {exc}", file=sys.stderr)
        return 2

    report_id = (args.report_id or "").strip() or default_report_id()
    if re.search(r"[\r\n]", report_id):
        print("Configuration validation failed: invalid report_id", file=sys.stderr)
        return 2

    failure = ModelFailure()
    failure_token = model_failure.set(failure)
    try:
        result = asyncio.run(
            execute_generation(
                feed_url=args.feed_url,
                runtime_config=runtime_config,
                report_id=report_id,
                env=effective_env,
            )
        )
    except Exception:
        result = WorkflowResponse(
            status="failed",
            outcome=GenerationOutcomeKind.PRE_MODEL_FAILED,
            error=APIError(code="WORKFLOW_EXECUTION_ERROR", message="Workflow execution failed"),
        )
    finally:
        model_failure.reset(failure_token)

    payload = serialize_report_data(report_id, result, env=effective_env)
    write_json_atomic(args.output, payload)
    routing = runtime_config.stage_routing
    if routing and sys.stderr is not None:
        for choice in routing.choices:
            line = f"stage_route stage={STAGES[choice.mode]} decision={choice.decision}\n"
            try:
                os.write(sys.stderr.fileno(), line.encode("ascii"))
            except (AttributeError, OSError, TypeError, ValueError):
                break
    if routing and routing.changed:
        try:
            write_json_atomic(
                Path(effective_env["RUNNER_TEMP"]) / "next-model-deadlines.json",
                {"version": 1, **routing.history},
            )
        except OSError:
            print("Model deadline state unavailable", file=sys.stderr)
    _log_route_attempts(result)
    if payload.get("outcome") == GenerationOutcomeKind.FALLBACK_REFUSED.value:
        try:
            if line := failure.diagnostic():
                os.write(sys.stderr.fileno(), (line + "\n").encode("ascii"))
        except Exception:
            pass  # Diagnostics cannot change the result of an atomic write.

    if payload["status"] != "completed":
        print("Report generation failed; details recorded in output JSON.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
