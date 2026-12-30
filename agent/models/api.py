"""Pydantic models for API requests and responses."""

from datetime import datetime
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator

from config.settings import settings
from core.focus_areas import validate_focus_areas
from core.run_outcome import GenerationOutcomeKind, RefusalCategory
from core.versioning import REPORT_CONTRACT_VERSION, resolve_source_revision

MAX_ARTICLES = 50
MAX_ARTICLE_TEXT = 100_000
MAX_BATCH_TEXT = 1_000_000


def validate_article_batch(articles) -> None:
    if len(articles) > MAX_ARTICLES:
        raise ValueError("Too many articles")
    if sum(len(article.content) + len(article.summary) for article in articles) > MAX_BATCH_TEXT:
        raise ValueError("Article batch text exceeds the server limit")


# Request Models
class GRCAnalysisConfig(BaseModel):
    """Configuration for GRC analysis."""

    model: str = Field(default_factory=lambda: settings.llm_model, max_length=200)
    max_tokens: int = Field(default=16000, strict=True, ge=1, le=16000)
    # Replaces the server's focus areas for this request; empty keeps them.
    focus_areas: List[str] = Field(default_factory=list)

    @field_validator("model")
    @classmethod
    def server_model_only(cls, model: str) -> str:
        if model and model != settings.llm_model:
            raise ValueError("Requested model is not enabled by the server")
        return model or settings.llm_model

    @field_validator("focus_areas")
    @classmethod
    def bounded_focus_areas(cls, areas: List[str]) -> List[str]:
        return list(validate_focus_areas(areas))


class ArticleInput(BaseModel):
    """Input model for an article to be analyzed."""

    title: str = Field(max_length=2000)
    url: str = Field(max_length=4096)
    content: str = Field(max_length=MAX_ARTICLE_TEXT)
    summary: str = Field(default="", max_length=MAX_ARTICLE_TEXT)
    source: str = Field(default="", max_length=2000)
    digest_url: str = Field(default="", max_length=4096)
    published: datetime
    # False when the feed gave no usable date and ``published`` is a capture-time placeholder.
    published_known: bool = True
    # Where ``content`` came from, and whether it was cut when captured.
    content_origin: Literal["feed_item", "publisher_page"] = "feed_item"
    content_truncated: bool = False


class ArticleRecord(ArticleInput):
    """Article with extracted GRC analysis details."""

    has_grc_content: bool = False
    regulations: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    industries: List[str] = Field(default_factory=list)
    regulatory_bodies: List[str] = Field(default_factory=list)


class WorkflowRequest(BaseModel):
    """Request model for running the complete GRC workflow."""

    feed_url: str = Field(..., max_length=4096, description="URL of the RSS feed to analyze")
    config: GRCAnalysisConfig = Field(default_factory=GRCAnalysisConfig)


class AnalysisRequest(BaseModel):
    """Request model for analyzing specific articles."""

    articles: List[ArticleInput] = Field(max_length=MAX_ARTICLES)
    config: GRCAnalysisConfig = Field(default_factory=GRCAnalysisConfig)

    @model_validator(mode="after")
    def bounded_batch(self):
        validate_article_batch(self.articles)
        return self


# Response Models
class APIError(BaseModel):
    """Error response model."""

    code: str
    message: str
    details: Optional[str] = None


class AnalysisResult(BaseModel):
    """Analysis result for a single article."""

    article_url: str
    has_grc_content: bool
    regulations: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    industries: List[str] = Field(default_factory=list)
    regulatory_bodies: List[str] = Field(default_factory=list)
    risk_levels: List[str] = Field(default_factory=list)


class AnalysisSummary(BaseModel):
    """Summary of analysis results."""

    total_articles: int
    grc_articles: int
    top_regulations: List[str] = Field(default_factory=list)
    top_frameworks: List[str] = Field(default_factory=list)
    affected_industries: List[str] = Field(default_factory=list)


class AnalysisResponse(BaseModel):
    """Response model for analysis requests."""

    status: str
    results: List[AnalysisResult] = Field(default_factory=list)
    summary: AnalysisSummary
    error: Optional[APIError] = None


class ReportMetadata(BaseModel):
    """Metadata for generated reports."""

    article_count: int
    grc_article_count: int
    analysis_mode: Optional[Literal["model", "fallback", "unchanged"]] = None
    outcome: Optional[GenerationOutcomeKind] = None
    refusal_category: Optional[RefusalCategory] = None
    fallback_reason: Optional[str] = None
    source_name: str = ""
    source_url: str = ""
    source_home_url: str = ""
    source_issue_date: str = ""
    source_issue_url: str = ""
    analysis_period: str = ""
    requested_model: str = ""
    resolved_model: str = ""
    route_provenance: Optional[Dict[str, Any]] = Field(default=None, exclude=True)
    source_articles: List[Dict[str, Any]] = Field(default_factory=list)
    report_plan: Optional[Dict[str, Any]] = None
    regulations_mentioned: List[str] = Field(default_factory=list)
    frameworks_referenced: List[str] = Field(default_factory=list)
    industries_affected: List[str] = Field(default_factory=list)
    regulatory_bodies: List[str] = Field(default_factory=list)
    # Bounded relevance pilot evidence for this report; None when the pilot is off.
    relevance_diagnostics: Optional[Dict[str, Any]] = None


class Report(BaseModel):
    """Generated GRC report."""

    title: str
    content: str
    generated_at: datetime
    metadata: Optional[ReportMetadata] = None


class WorkflowResponse(BaseModel):
    """Response model for workflow execution."""

    status: str
    outcome: Optional[GenerationOutcomeKind] = None
    report_id: Optional[str] = None
    report: Optional[Report] = None
    error: Optional[APIError] = None
    metadata: Optional[ReportMetadata] = None
    articles: Optional[List[ArticleRecord]] = None


class HealthStatus(BaseModel):
    """Health status response."""

    status: str
    timestamp: datetime
    version: str = Field(default_factory=resolve_source_revision)
    source_revision: str = Field(default_factory=resolve_source_revision)
    report_contract_version: int = REPORT_CONTRACT_VERSION
    services: Dict[str, Any] = Field(default_factory=dict)


class RSSFeedResponse(BaseModel):
    """RSS feed fetch response."""

    title: str
    description: str = ""
    link: str = ""
    last_updated: str = ""
    entry_count: int
    entries: List[Dict[str, Any]] = Field(default_factory=list)
    error: Optional[str] = None
