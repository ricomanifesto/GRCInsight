"""FastAPI server for GRCInsight Python Agent Service."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from api.routes import workflow, analysis, health, rss
from api.security import RequestSizeLimitMiddleware
from config.settings import settings
from core.versioning import REPORT_CONTRACT_VERSION, resolve_source_revision


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan events."""
    logger.info("Starting GRCInsight Python Agent Service")
    logger.info(f"Model configured: {settings.llm_model}")
    yield
    logger.info("Shutting down GRCInsight Python Agent Service")


# Create FastAPI application
app = FastAPI(
    title="GRCInsight Python Agent",
    description="AI-powered GRC analysis service using LangGraph workflows",
    version=resolve_source_revision(),
    lifespan=lifespan,
)
app.add_middleware(RequestSizeLimitMiddleware)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(workflow.router, prefix="/api/v1", tags=["workflow"])
app.include_router(analysis.router, prefix="/api/v1", tags=["analysis"])
app.include_router(rss.router, prefix="/api/v1", tags=["rss"])


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint."""
    revision = resolve_source_revision()
    return {
        "message": "GRCInsight Python Agent Service",
        "version": revision,
        "source_revision": revision,
        "report_contract_version": REPORT_CONTRACT_VERSION,
        "status": "running",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
        log_level=settings.log_level.lower(),
    )
