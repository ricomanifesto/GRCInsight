"""Workflow execution endpoints."""

from fastapi import APIRouter, Depends, Request
from loguru import logger

from api.security import require_api_key, require_work_budget
from core.runtime import (
    CALLER_DEADLINE_HEADER,
    deadline_from_unix_ms,
    earliest_deadline,
    get_model_deadline,
)
from core.workflow import run_grc_analysis_endpoint
from models.api import APIError, WorkflowRequest, WorkflowResponse

router = APIRouter(dependencies=[Depends(require_api_key)])


@router.post(
    "/workflow/run", response_model=WorkflowResponse, dependencies=[Depends(require_work_budget)]
)
async def run_workflow(request: WorkflowRequest, http_request: Request):
    """Execute the complete GRC analysis workflow."""
    logger.info(f"Starting workflow execution for feed: {request.feed_url}")

    try:
        model_deadline = earliest_deadline(
            get_model_deadline(),
            deadline_from_unix_ms(http_request.headers.get(CALLER_DEADLINE_HEADER)),
        )
        result = await run_grc_analysis_endpoint(
            request.feed_url,
            request.config,
            model_deadline=model_deadline,
        )

        logger.info("Workflow execution completed successfully")
        return result

    except Exception as e:
        logger.error(f"Workflow execution failed: {str(e)}")
        return WorkflowResponse(
            status="failed",
            error=APIError(code="WORKFLOW_ERROR", message="Workflow execution error"),
        )
