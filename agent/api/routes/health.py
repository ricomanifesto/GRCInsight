"""Health check endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from loguru import logger

from api.security import require_deep_health_access
from core.versioning import REPORT_CONTRACT_VERSION, resolve_source_revision
from models.api import HealthStatus
from services.model_service import GRCModelService

router = APIRouter()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@router.get(
    "/health", response_model=HealthStatus, dependencies=[Depends(require_deep_health_access)]
)
async def health_check(
    deep: bool = Query(default=False, description="Run deeper checks (LLM call)")
):
    """Comprehensive health check."""
    logger.info("Health check requested")

    overall = "healthy"
    services = {}

    # Model readiness: ensure config is valid and the client can be constructed.
    try:
        model_service = GRCModelService()
        if deep:
            try:
                _ = await model_service._invoke(
                    system_prompt="Return a one-word health response.",
                    user_prompt="ping",
                    title="GRCInsight health check",
                )
                services["llm"] = {
                    "status": "healthy",
                    "provider": model_service.model.provider_id,
                    "model": model_service.model.model_id,
                    "deep": True,
                }
            except Exception as llm_err:
                services["llm"] = {
                    "status": "unhealthy",
                    "provider": model_service.model.provider_id,
                    "model": model_service.model.model_id,
                    "error": "Model health check failed",
                }
                logger.error("Model health check failed: {}", type(llm_err).__name__)
                overall = "unhealthy"
        else:
            services["llm"] = {
                "status": "healthy",
                "provider": model_service.model.provider_id,
                "model": model_service.model.model_id,
            }
    except Exception as e:
        services["llm"] = {"status": "unhealthy", "error": "Model configuration unavailable"}
        logger.error("Model readiness failed: {}", type(e).__name__)
        overall = "unhealthy"

    # Workflow readiness: trivial OK for now (no background queues here)
    services["workflow"] = {"status": "healthy"}

    revision = resolve_source_revision()
    return HealthStatus(
        status=overall,
        timestamp=_utc_now(),
        version=revision,
        source_revision=revision,
        report_contract_version=REPORT_CONTRACT_VERSION,
        services=services,
    )


@router.get("/health/ready")
async def readiness_check():
    """Readiness check for container orchestration."""
    return {"status": "ready", "timestamp": _utc_now()}


@router.get("/health/live")
async def liveness_check():
    """Liveness check for container orchestration."""
    return {"status": "alive", "timestamp": _utc_now()}
