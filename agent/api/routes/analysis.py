"""GRC analysis endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Body, Request
from loguru import logger

from models.api import (
    AnalysisRequest,
    AnalysisResponse,
    AnalysisResult,
    AnalysisSummary,
    APIError,
)
from services.model_service import GRCModelService
from core.entities import analyze_article_grc_content
from core.article_selection import selected_article_mask
from api.security import require_api_key, require_work_budget
from core.runtime import (
    CALLER_DEADLINE_HEADER,
    deadline_from_unix_ms,
    earliest_deadline,
    get_model_deadline,
)

router = APIRouter(dependencies=[Depends(require_api_key)])


@router.post(
    "/analyze", response_model=AnalysisResponse, dependencies=[Depends(require_work_budget)]
)
async def analyze_ar(request: AnalysisRequest, http_request: Request):
    """Analyze articles for GRC content using the configured model service."""
    logger.info(f"Starting analysis of {len(request.articles)} articles")

    try:
        try:
            model_deadline = earliest_deadline(
                get_model_deadline(),
                deadline_from_unix_ms(http_request.headers.get(CALLER_DEADLINE_HEADER)),
            )
            model_service = GRCModelService(
                model_name=request.config.model or None,
                max_tokens=request.config.max_tokens,
                model_deadline=model_deadline,
                focus_areas=tuple(request.config.focus_areas),
            )
        except ValueError as init_err:
            logger.error(f"Model service initialization failed: {init_err}")
            return AnalysisResponse(
                status="failed",
                results=[],
                summary=AnalysisSummary(
                    total_articles=len(request.articles),
                    grc_articles=0,
                    top_regulations=[],
                    top_frameworks=[],
                    affected_industries=[],
                ),
                error=APIError(
                    code="LLM_INIT_FAILED",
                    message="Model service initialization failed",
                ),
            )

        # Run analysis
        analysis = await model_service.analyze_articles_for_grc(request.articles)

        if "error" in analysis:
            logger.error(f"GRC analysis error: {analysis['error']}")
            return AnalysisResponse(
                status="failed",
                results=[],
                summary=AnalysisSummary(
                    total_articles=len(request.articles),
                    grc_articles=0,
                    top_regulations=[],
                    top_frameworks=[],
                    affected_industries=[],
                ),
                error=APIError(
                    code="GRC_ANALYSIS_FAILED",
                    message="GRC analysis failed",
                ),
            )

        selected = selected_article_mask(request.articles, analysis)

        # Map per-article results (augment with local entity extraction)
        results = []
        for art, has_grc in zip(request.articles, selected):
            # Local entity extraction to populate details regardless of LLM output
            try:
                local = analyze_article_grc_content(art.model_dump())
            except Exception:
                local = {
                    "regulations": [],
                    "frameworks": [],
                    "industries": [],
                    "regulatory_bodies": [],
                    "risk_levels": [],
                }

            results.append(
                AnalysisResult(
                    article_url=art.url,
                    has_grc_content=has_grc or bool(local.get("has_grc_content")),
                    regulations=local.get("regulations", []),
                    frameworks=local.get("frameworks", []),
                    industries=local.get("industries", []),
                    regulatory_bodies=local.get("regulatory_bodies", []),
                    risk_levels=[
                        r.get("level", "")
                        for r in local.get("risk_levels", [])
                        if isinstance(r, dict)
                    ],
                )
            )

        # Build summary from analysis aggregates
        summary_data = analysis.get("summary", {})
        analysis_data = analysis.get("analysis", {})
        summary = AnalysisSummary(
            total_articles=summary_data.get("total_articles", len(request.articles)),
            grc_articles=(
                sum(result.has_grc_content for result in results)
                if "grc_article_indices" in analysis
                else summary_data.get("grc_relevant_count", 0)
            ),
            top_regulations=analysis_data.get("regulations_mentioned", []) or [],
            top_frameworks=analysis_data.get("frameworks_referenced", []) or [],
            affected_industries=analysis_data.get("industries_affected", []) or [],
        )

        logger.info("Article analysis completed successfully")
        return AnalysisResponse(status="success", results=results, summary=summary)

    except Exception as e:
        logger.error(f"Article analysis failed: {str(e)}")
        return AnalysisResponse(
            status="failed",
            results=[],
            summary=AnalysisSummary(
                total_articles=len(request.articles),
                grc_articles=0,
                top_regulations=[],
                top_frameworks=[],
                affected_industries=[],
            ),
            error=APIError(
                code="ANALYSIS_ERROR",
                message="Article analysis failed",
            ),
        )


@router.post("/extract/entities", dependencies=[Depends(require_work_budget)])
async def extract_entities(text: str = Body(embed=True, max_length=100_000)):
    """Extract GRC entities from text."""
    logger.info("Extracting entities from text")

    try:
        # Import here to avoid circular imports
        from core.entities import extract_entities

        entities = extract_entities(text)

        return {"status": "success", "entities": entities}

    except Exception as e:
        logger.error(f"Entity extraction failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Entity extraction failed")
