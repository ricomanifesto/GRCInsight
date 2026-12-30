"""LangGraph workflow for FastAPI service."""

from collections import Counter
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import stat
from typing import Any, Dict, List, TypedDict
from urllib.parse import urljoin, urlparse
from loguru import logger

from models.api import (
    WorkflowResponse,
    Report,
    ReportMetadata,
    APIError,
    GRCAnalysisConfig,
    ArticleInput,
    ArticleRecord,
    MAX_ARTICLES,
)
from config.settings import settings
from services.rss_service import RSSService
from services.public_fetch import validate_public_url
from services.model_service import ArticleAnalysisResult, GRCModelService
from services.openrouter_client import NO_FALLBACKS, FallbackModels
from services.model_route_provenance import ModelRouteProvenance
from services.stage_routing import StageRouting
from services.regulatory_sources import enrich_regulatory_sources
from core.article_evidence import capture_article_evidence
from core.content_policy import contains_virtual_event
from core.article_selection import article_text, selected_article_mask, workflow_selected
from core.entities import analyze_article_grc_content, detect_risk_categories
from core.exploitation_signals import ExploitationSignalsSnapshot, has_active_exploitation_cue
from core.prior_coverage import load_prior_coverage
from core.report_evidence import is_regulatory_publisher
from core.reporting_identity import (
    ReportingIdentityError,
    normalize_reporting_url,
    sentrydigest_issue_date,
    sentrydigest_issue_url,
    sentrydigest_item_url,
)
from core.run_outcome import (
    GenerationOutcomeKind,
    GenerationRunOutcome,
    ROUTING_ALIASES,
    RefusalCategory,
    classify_fallback_reason_category,
    classify_model_exception,
)

# Initialize services
rss_service = RSSService()

SOURCE_EVIDENCE_LIMIT = 12
REPORT_CVE_LIMIT = 10
REPORT_CVE_EVIDENCE_LIMIT = min(REPORT_CVE_LIMIT, SOURCE_EVIDENCE_LIMIT - 2)
MAX_CURRENT_MANIFEST_BYTES = 4 * 1024 * 1024
NO_GRC_CANDIDATES_REASON = (
    "Report quality validation failed: no GRC-relevant articles or "
    "primary regulatory sources in feed"
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _build_article_reason(local: Dict[str, Any], risk_categories: List[str]) -> str:
    """Create a compact reviewer-facing reason for article relevance."""
    if local.get("regulations"):
        return f"Regulation references: {', '.join(local['regulations'][:2])}"
    if local.get("frameworks"):
        return f"Framework references: {', '.join(local['frameworks'][:2])}"
    if local.get("regulatory_bodies"):
        return f"Regulatory bodies: {', '.join(local['regulatory_bodies'][:2])}"
    if risk_categories:
        return f"Risk themes: {', '.join(risk_categories[:2])}"
    return "Operational and compliance monitoring signal"


def _extract_cves(text: str) -> List[str]:
    """Extract valid-shape CVE identifiers while preserving first-seen order."""
    seen = set()
    cves = []
    for match in re.finditer(r"\bCVE-\d{4}-\d{4,}\b", text, re.IGNORECASE):
        cve = match.group(0).upper()
        if cve not in seen:
            seen.add(cve)
            cves.append(cve)
    return cves


def _canonical_public_url(value: str, field: str) -> str:
    """Normalize the WHATWG-aligned URL identity used by SentryDigest cards."""
    if not str(value or "").strip():
        raise ValueError(f"{field} must be a credential-free HTTP URL")
    try:
        return normalize_reporting_url(value)
    except ReportingIdentityError as error:
        raise ValueError(f"{field}: {error}") from error


def _feed_home(feed_url: str, channel: str) -> str:
    """Accept a same-origin home or the public home of a pinned digest snapshot."""
    feed = validate_public_url(_canonical_public_url(feed_url, "feed URL"))
    home = validate_public_url(_canonical_public_url(channel, "feed home URL"))
    if re.fullmatch(
        r"https://raw\.githubusercontent\.com/ricomanifesto/SentryDigest/[0-9a-f]{40}/(?:site/)?feed\.xml",
        str(feed),
    ):
        if str(home) != "https://sentrydigest.ricomanifesto.com/":
            raise ValueError("Unexpected snapshot home")
    elif (feed.scheme, feed.host, feed.port) != (home.scheme, home.host, home.port):
        raise ValueError("Feed home differs from the feed origin")
    return str(home)


def _sentrydigest_issue_date(feed_data: Dict[str, Any]) -> str:
    """Return the UTC issue date attested by the fetched RSS channel."""
    try:
        return sentrydigest_issue_date(feed_data.get("last_updated"))
    except ReportingIdentityError as error:
        raise ValueError(str(error)) from error


def _sentrydigest_issue_url(feed_home_url: str, issue_date: str) -> str:
    """Build the retained issue URL owned by SentryDigest."""
    try:
        return sentrydigest_issue_url(feed_home_url, issue_date)
    except ReportingIdentityError as error:
        raise ValueError(str(error)) from error


def _sentrydigest_item_url(feed_home_url: str, issue_date: str, article_url: str) -> str:
    """Build the dated item permalink defined by SentryDigest identity."""
    try:
        return sentrydigest_item_url(feed_home_url, issue_date, article_url)
    except ReportingIdentityError as error:
        raise ValueError(str(error)) from error


_ROUTINE_CVE_RANK = 4


def _cve_priority_rank(
    cve: str,
    exploitation_signals: ExploitationSignalsSnapshot | None,
    *,
    has_cue: bool,
) -> int:
    """Rank CVEs so attested wild/confirmed exploitation precedes routine feed order."""
    if exploitation_signals is not None:
        tier = exploitation_signals.tier_for(cve)
        if tier == "going_wild":
            return 0
        if tier == "confirmed_exploited":
            return 1
        if has_cue:
            return 2
        if tier == "weaponization_watch":
            return 3
        return _ROUTINE_CVE_RANK
    return 2 if has_cue else _ROUTINE_CVE_RANK


def _build_source_evidence(
    enriched_articles: List[ArticleInput],
    exploitation_signals: ExploitationSignalsSnapshot | None = None,
) -> List[Dict[str, Any]]:
    """Build bounded current-source evidence for report-specific claims."""
    evidence: List[Dict[str, Any]] = []
    article_has_cue: List[bool] = []
    article_ranks: List[int] = []
    for article in enriched_articles:
        text = "\n".join(filter(None, [article.title, article.summary, article.content]))
        cves = _extract_cves(text)
        has_cue = has_active_exploitation_cue(text)
        if exploitation_signals is not None and len(cves) > 1:
            cves = sorted(
                cves,
                key=lambda cve: _cve_priority_rank(cve, exploitation_signals, has_cue=has_cue),
            )
        article_has_cue.append(has_cue)
        article_ranks.append(
            min(
                (_cve_priority_rank(cve, exploitation_signals, has_cue=has_cue) for cve in cves),
                default=_ROUTINE_CVE_RANK,
            )
        )
        evidence.append(
            {
                "title": article.title,
                "url": article.url,
                "digest_url": article.digest_url,
                "snippet": re.sub(r"\s+", " ", text).strip()[:700],
                "article_evidence": capture_article_evidence(
                    summary=article.summary, content=article.content
                ),
                "cves": cves,
            }
        )

    selected_indices: List[int] = []
    selected_index_set: set[int] = set()
    selected_cves: set[str] = set()

    def add(index: int) -> bool:
        if len(selected_indices) >= SOURCE_EVIDENCE_LIMIT or index in selected_index_set:
            return False
        selected_indices.append(index)
        selected_index_set.add(index)
        return True

    # Pass 1a: prioritize articles covering attested wild/confirmed CVEs,
    # explicit active-exploitation cues, or weaponization-watch CVEs before
    # routine feed entries can exhaust REPORT_CVE_LIMIT.
    prioritized_indices = sorted(
        (
            index
            for index, item in enumerate(evidence)
            if item["cves"] and article_ranks[index] < _ROUTINE_CVE_RANK
        ),
        key=lambda index: (article_ranks[index], index),
    )
    for index in prioritized_indices:
        if len(selected_cves) >= REPORT_CVE_LIMIT:
            break
        has_cue = article_has_cue[index]
        prioritized_cves = [
            cve
            for cve in evidence[index]["cves"]
            if cve not in selected_cves
            and _cve_priority_rank(cve, exploitation_signals, has_cue=has_cue) < _ROUTINE_CVE_RANK
        ]
        if prioritized_cves and add(index):
            selected_cves.update(prioritized_cves[: REPORT_CVE_LIMIT - len(selected_cves)])
        if len(selected_indices) >= REPORT_CVE_EVIDENCE_LIMIT:
            break

    # Pass 1b: preserve evidence for distinct routine CVEs across the feed.
    # Repeated coverage of one CVE must not consume the bounded evidence budget.
    for index, item in enumerate(evidence):
        if len(selected_cves) >= REPORT_CVE_LIMIT:
            break
        new_cves = [cve for cve in item["cves"] if cve not in selected_cves]
        if new_cves and add(index):
            selected_cves.update(new_cves[: REPORT_CVE_LIMIT - len(selected_cves)])
        if len(selected_indices) >= REPORT_CVE_EVIDENCE_LIMIT:
            break

    for index in range(len(evidence)):
        add(index)

    selected = [(index, evidence[index]) for index in selected_indices]
    cve_best_rank: dict[str, tuple[int, int]] = {}
    cve_seen_counter = 0
    for orig_index, item in selected:
        has_cue = article_has_cue[orig_index]
        for cve in item["cves"]:
            rank = _cve_priority_rank(cve, exploitation_signals, has_cue=has_cue)
            if cve not in cve_best_rank:
                cve_best_rank[cve] = (rank, cve_seen_counter)
                cve_seen_counter += 1
            elif rank < cve_best_rank[cve][0]:
                cve_best_rank[cve] = (rank, cve_best_rank[cve][1])

    ranked_cves = sorted(cve_best_rank, key=lambda cve: cve_best_rank[cve])
    allowed_cves = set(ranked_cves[:REPORT_CVE_LIMIT])

    bounded_evidence = []
    for _orig_index, item in selected:
        identity_cves = _extract_cves(f'{item["title"]}\n{item["url"]}')
        retained_cves = [cve for cve in item["cves"] if cve in allowed_cves]
        retained_cves.extend(cve for cve in identity_cves if cve not in retained_cves)
        bounded_evidence.append(
            {
                **item,
                "cves": retained_cves,
            }
        )
    return bounded_evidence


def _build_local_analysis(enriched_articles: List[ArticleInput]):
    """Build deterministic article analysis for no-LLM fallback mode."""
    regulations = set()
    frameworks = set()
    industries = set()
    regulatory_bodies = set()
    risk_counter: Counter[str] = Counter()
    local_signals: List[Dict[str, Any]] = []
    grc_articles = []

    for article in enriched_articles:
        local = analyze_article_grc_content(article.model_dump())
        risk_categories = detect_risk_categories(article_text(article))
        entity_signal = bool(local.get("has_grc_content", False))
        has_grc = workflow_selected(entity=entity_signal, risk=bool(risk_categories), model=False)

        local["entity_signal"] = entity_signal
        local["has_grc_content"] = has_grc
        local["risk_categories"] = risk_categories
        local_signals.append(local)

        regulations.update(local.get("regulations", []))
        frameworks.update(local.get("frameworks", []))
        industries.update(local.get("industries", []))
        regulatory_bodies.update(local.get("regulatory_bodies", []))
        risk_counter.update(risk_categories)

        if has_grc:
            grc_articles.append(
                {
                    "title": article.title,
                    "url": article.url,
                    "reason": _build_article_reason(local, risk_categories),
                }
            )

    grc_count = sum(1 for signal in local_signals if signal.get("has_grc_content"))
    analysis = {
        "grc_articles": grc_articles,
        "summary": {
            "total_articles": len(enriched_articles),
            "grc_relevant_count": grc_count,
        },
        "analysis": {
            "regulations_mentioned": sorted(regulations),
            "frameworks_referenced": sorted(frameworks),
            "industries_affected": sorted(industries),
            "regulatory_bodies": sorted(regulatory_bodies),
            "risk_categories": [name for name, _ in risk_counter.most_common(6)],
        },
    }
    return local_signals, analysis


def _relevance_diagnostics(model_service: Any, model_analysis: Any = None) -> Dict[str, Any] | None:
    """The report's relevance evidence; never allowed to affect report generation."""
    if isinstance(model_analysis, ArticleAnalysisResult):
        return model_analysis.relevance_diagnostics
    summarize = getattr(model_service, "relevance_summary", None)
    if not callable(summarize):
        return None
    try:
        return summarize()
    except Exception:
        logger.warning("Article relevance summary was unavailable for this report")
        return None


def _unavailable_report_content(title: str, generated_at: datetime) -> str:
    """Body stored for a refused run.

    Publication refuses every report whose analysis mode is not ``model``, so a
    refused run carries no report sections. The reason stays in metadata.
    """
    return "\n".join(
        [
            f"# {title} - Unavailable",
            f"**Generated:** {generated_at.isoformat().replace('+00:00', 'Z')}",
            "",
            "Model-backed analysis was unavailable, so this run produced no publishable report.",
            "",
        ]
    )


def _unchanged_report_content(title: str, generated_at: datetime) -> str:
    """Body stored when selected GRC evidence matches the current published report."""
    return "\n".join(
        [
            f"# {title} - Unchanged",
            f"**Generated:** {generated_at.isoformat().replace('+00:00', 'Z')}",
            "",
            "Selected GRC evidence matches the current published report, so generative synthesis was skipped.",
            "",
        ]
    )


def _read_current_manifest(manifest_path: Path | str | None) -> Dict[str, Any] | None:
    """Safely load a readable non-symlink evidence-manifest.json regular file."""
    if manifest_path is None:
        return None
    path = Path(manifest_path)
    try:
        if path.is_symlink():
            return None
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags)
        try:
            file_stat = os.fstat(fd)
            if (
                not stat.S_ISREG(file_stat.st_mode)
                or file_stat.st_size > MAX_CURRENT_MANIFEST_BYTES
            ):
                return None
            with os.fdopen(fd, "rb") as handle:
                fd = -1
                raw = handle.read(MAX_CURRENT_MANIFEST_BYTES + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw) > MAX_CURRENT_MANIFEST_BYTES:
            return None
        parsed = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _canonical_source_item(item: Mapping[str, Any]) -> Dict[str, Any]:
    """Project the report-shaping fields of a source evidence item into canonical form."""
    raw_cves = item.get("cves")
    cves: List[str] = []
    if isinstance(raw_cves, list):
        seen: set[str] = set()
        for raw_cve in raw_cves:
            cve = str(raw_cve or "").strip().upper()
            if cve and cve not in seen:
                seen.add(cve)
                cves.append(cve)
    return {
        "title": re.sub(r"\s+", " ", str(item.get("title") or "")).strip(),
        "url": str(item.get("url") or "").strip(),
        "digest_url": str(item.get("digest_url") or "").strip(),
        "cves": cves,
        "snippet": str(item.get("snippet") or ""),
        "article_evidence": item.get("article_evidence"),
        "effective_date_evidence": item.get("effective_date_evidence"),
    }


def _evidence_fingerprint(
    *,
    requested_model: str,
    source_issue_date: str,
    source_issue_url: str,
    sources: List[Dict[str, Any]],
) -> str:
    payload = {
        "requested_model": requested_model.strip(),
        "digest_issue_date": source_issue_date.strip(),
        "digest_issue_url": source_issue_url.strip(),
        "sources": [_canonical_source_item(source) for source in sources],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _matches_current_manifest(
    manifest_path: Path | str | None,
    *,
    requested_model: str,
    source_issue_date: str,
    source_issue_url: str,
    source_evidence: List[Dict[str, Any]],
    articles_out: List[ArticleRecord],
    grc_article_count: int,
    has_regulatory_source: bool,
) -> bool:
    """Return True when report-shaping inputs canonically match the current manifest."""
    if not source_evidence or (grc_article_count <= 0 and not has_regulatory_source):
        return False
    manifest = _read_current_manifest(manifest_path)
    if manifest is None:
        return False
    manifest_sources = manifest.get("sources")
    if (
        not isinstance(manifest_sources, list)
        or not manifest_sources
        or not all(isinstance(item, dict) for item in manifest_sources)
    ):
        return False
    manifest_model = manifest.get("requested_model")
    manifest_issue_date = manifest.get("digest_issue_date")
    manifest_issue_url = manifest.get("digest_issue_url")
    if not (
        isinstance(manifest_model, str)
        and isinstance(manifest_issue_date, str)
        and isinstance(manifest_issue_url, str)
    ):
        return False

    current_digest = _evidence_fingerprint(
        requested_model=requested_model,
        source_issue_date=source_issue_date,
        source_issue_url=source_issue_url,
        sources=source_evidence,
    )
    manifest_digest = _evidence_fingerprint(
        requested_model=manifest_model,
        source_issue_date=manifest_issue_date,
        source_issue_url=manifest_issue_url,
        sources=manifest_sources,
    )
    if current_digest != manifest_digest:
        return False

    manifest_urls = {str(item.get("url") or "").strip() for item in manifest_sources}
    source_evidence_urls = {str(item.get("url") or "").strip() for item in source_evidence}
    for article in articles_out:
        if article.has_grc_content:
            url = str(article.url or "").strip()
            if url in source_evidence_urls and url not in manifest_urls:
                return False
    return True


def _accepts_deadline(fn: Callable[..., Any]) -> bool:
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return "deadline" in params or any(
        param.kind is inspect.Parameter.VAR_KEYWORD for param in params.values()
    )


async def _call_with_optional_deadline(
    fn: Callable[..., Any], arg: Any, deadline: float | None
) -> Any:
    if deadline is not None and _accepts_deadline(fn):
        return await fn(arg, deadline=deadline)
    return await fn(arg)


def _parse_entry_published(published_raw: Any) -> datetime | None:
    if not published_raw:
        return None
    published_dt: datetime | None = None
    try:
        published_dt = parsedate_to_datetime(published_raw)
    except Exception:
        try:
            published_dt = datetime.fromisoformat(str(published_raw).replace("Z", "+00:00"))
        except Exception:
            return None
    if published_dt.tzinfo is None:
        return published_dt.replace(tzinfo=timezone.utc)
    return published_dt.astimezone(timezone.utc)


class _ModelServiceOptions(TypedDict, total=False):
    stage_routing: StageRouting
    fallback_models: FallbackModels
    extended_report_budget: bool
    focus_areas: tuple[str, ...]


async def run_grc_analysis_endpoint(
    feed_url: str,
    config: GRCAnalysisConfig,
    model_deadline: float | None = None,
    archive_dir: Path | str | None = None,
    current_manifest_path: Path | str | None = None,
    cve_signals_url: str | None = None,
    *,
    extended_report_budget: bool = False,
    fallback_models: FallbackModels = NO_FALLBACKS,
    stage_routing: StageRouting | None = None,
) -> WorkflowResponse:
    """
    Main workflow endpoint that orchestrates the complete GRC analysis.
    """
    logger.info("Starting GRC analysis workflow")

    try:
        # Step 1: Fetch RSS feed
        logger.info("Step 1: Fetching RSS feed")
        feed_data = await _call_with_optional_deadline(
            rss_service.fetch_feed, feed_url, model_deadline
        )

        if "error" in feed_data:
            failed_outcome = GenerationRunOutcome.pre_model_failed()
            return WorkflowResponse(
                status=failed_outcome.status,
                outcome=failed_outcome.kind,
                error=APIError(
                    code="RSS_FETCH_FAILED",
                    message="Failed to fetch RSS feed",
                ),
            )

        # Step 2: Convert entries to ArticleInput format
        logger.info("Step 2: Processing feed entries")
        try:
            feed_home_url = _feed_home(feed_url, str(feed_data.get("link") or ""))
            source_issue_date = _sentrydigest_issue_date(feed_data)
            source_issue_url = _sentrydigest_issue_url(feed_home_url, source_issue_date)
        except ValueError:
            failed_outcome = GenerationRunOutcome.pre_model_failed()
            return WorkflowResponse(
                status=failed_outcome.status,
                outcome=failed_outcome.kind,
                error=APIError(
                    code="FEED_IDENTITY_INVALID",
                    message="Feed does not expose a usable retained issue identity",
                ),
            )
        articles: List[ArticleInput] = []
        seen_article_urls: set[str] = set()
        for entry in feed_data.get("entries", [])[:MAX_ARTICLES]:
            try:
                title = re.sub(r"\s+", " ", str(entry.get("title") or "")).strip()
                raw_url = str(entry.get("link") or "").strip()
                url = urljoin(feed_url, raw_url) if raw_url else ""
                parsed_url = urlparse(url)
                if (
                    not title
                    or re.search(r"\s", url)
                    or parsed_url.scheme not in {"http", "https"}
                    or not parsed_url.netloc
                ):
                    logger.warning("Skipping feed entry that cannot serve as linked evidence")
                    continue
                if url in seen_article_urls:
                    logger.warning(
                        "Skipping duplicate feed entry URL to preserve canonical evidence"
                    )
                    continue
                if contains_virtual_event(
                    {key: entry.get(key) for key in ("title", "description", "content")}
                ):
                    logger.info("Skipping a tagged virtual-event promotion")
                    continue
                seen_article_urls.add(url)
                published_dt = _parse_entry_published(entry.get("published", ""))

                article = ArticleInput(
                    title=title,
                    url=url,
                    content=entry.get("content", ""),
                    summary=entry.get("description", ""),
                    source=feed_data.get("title", "Unknown Source"),
                    digest_url=_sentrydigest_item_url(feed_home_url, source_issue_date, url),
                    published=published_dt or datetime.now(timezone.utc),
                    published_known=published_dt is not None,
                )
                articles.append(article)
            except Exception as e:
                logger.warning("Skipping invalid article entry: {}", type(e).__name__)
                continue

        logger.info(f"Processed {len(articles)} articles from feed")
        if not articles:
            failed_outcome = GenerationRunOutcome.pre_model_failed()
            return WorkflowResponse(
                status=failed_outcome.status,
                outcome=failed_outcome.kind,
                error=APIError(
                    code="NO_LINKED_ARTICLES",
                    message="Feed contains no articles with usable evidence links",
                ),
            )

        # Step 3: Enrich articles with full content
        logger.info("Step 3: Enriching articles with full content")
        enriched_articles = await _call_with_optional_deadline(
            rss_service.enrich_articles, articles, model_deadline
        )

        # Build local analysis upfront, used as fallback if model output is unavailable.
        local_signals, local_analysis = _build_local_analysis(enriched_articles)

        # Step 4: Initialize model service
        logger.info("Step 4: Initializing model service")
        fallback_reason = ""
        refusal_category: RefusalCategory | None = None
        analysis_results = local_analysis
        model_analysis: Any = None
        used_model_analysis = False
        model_service = None

        options: _ModelServiceOptions = {}
        if stage_routing:
            options["stage_routing"] = stage_routing
        if fallback_models:
            options["fallback_models"] = fallback_models
        if extended_report_budget is True:
            options["extended_report_budget"] = True
        if config.focus_areas:
            options["focus_areas"] = tuple(config.focus_areas)
        try:
            model_service = GRCModelService(
                model_name=config.model,
                max_tokens=config.max_tokens,
                model_deadline=model_deadline,
                **options,
            )
        except ValueError as e:
            fallback_reason = "Model service unavailable"
            refusal_category = classify_model_exception(e)
            logger.warning(f"Model service unavailable, falling back to local analysis: {e}")

        # Step 5: Analyze articles for GRC content with the configured model
        logger.info("Step 5: Analyzing articles for GRC content")
        if model_service is not None:
            # The notes would add only framework names to one prompt line, and the
            # articles' own text supplies the ones it names. Waiting for the call delays every
            # report, and a failed call would refuse it.
            model_service.enrich_uncertain = False
            model_analysis = await model_service.analyze_articles_for_grc(enriched_articles)
            if "error" in model_analysis:
                fallback_reason = "Model analysis unavailable"
                typed_category = getattr(model_analysis, "refusal_category", None)
                refusal_category = (
                    typed_category
                    if isinstance(typed_category, RefusalCategory)
                    else classify_fallback_reason_category(model_analysis.get("error"))
                )
                logger.warning(f"GRC analysis failed, using local fallback: {fallback_reason}")
            else:
                analysis_results = model_analysis
                used_model_analysis = True

        relevance_diagnostics = _relevance_diagnostics(model_service, model_analysis)

        grc_article_count = analysis_results.get("summary", {}).get("grc_relevant_count", 0)
        effective_signals_url = (
            settings.cve_signals_url if cve_signals_url is None else cve_signals_url
        ).strip()
        exploitation_signals: ExploitationSignalsSnapshot | None = None
        if effective_signals_url:
            fetch_signals = getattr(rss_service, "fetch_exploitation_signals", None)
            if callable(fetch_signals):
                exploitation_signals = await _call_with_optional_deadline(
                    fetch_signals, effective_signals_url, model_deadline
                )
        source_evidence = await enrich_regulatory_sources(
            _build_source_evidence(enriched_articles, exploitation_signals=exploitation_signals),
            model_deadline=model_deadline,
        )
        analysis_results["source_evidence"] = source_evidence
        if exploitation_signals is not None:
            analysis_results["exploitation_signals"] = exploitation_signals

        # Build per-article output
        selected = selected_article_mask(enriched_articles, analysis_results)

        articles_out: List[ArticleRecord] = []
        for art, local, model_selected in zip(enriched_articles, local_signals, selected):
            has_grc = workflow_selected(
                entity=local["entity_signal"],
                risk=bool(local["risk_categories"]),
                model=model_selected,
            )
            articles_out.append(
                ArticleRecord(
                    title=art.title,
                    url=art.url,
                    content=art.content,
                    summary=art.summary,
                    source=art.source,
                    digest_url=art.digest_url,
                    published=art.published,
                    published_known=art.published_known,
                    content_origin=art.content_origin,
                    content_truncated=art.content_truncated,
                    has_grc_content=has_grc,
                    regulations=local.get("regulations", []),
                    frameworks=local.get("frameworks", []),
                    industries=local.get("industries", []),
                    regulatory_bodies=local.get("regulatory_bodies", []),
                )
            )

        if "grc_article_indices" in analysis_results:
            grc_article_count = sum(article.has_grc_content for article in articles_out)
            analysis_results["summary"]["grc_relevant_count"] = grc_article_count
        logger.info(f"Found {grc_article_count} articles with GRC content")

        # Step 6: Generate comprehensive report
        logger.info("Step 6: Generating comprehensive GRC report")
        report_content = ""
        resolved_model = ""
        report_plan = None
        unchanged_report = False
        no_eligible_evidence = False
        has_regulatory_source = any(
            is_regulatory_publisher(str(item.get("url") or "")) for item in source_evidence
        )

        if used_model_analysis and model_service is not None:
            if grc_article_count == 0 and not has_regulatory_source:
                no_eligible_evidence = True
                fallback_reason = NO_GRC_CANDIDATES_REASON
                refusal_category = None
                logger.info(
                    "Skipping generative report synthesis: no GRC-relevant articles or "
                    "primary regulatory sources"
                )
            elif _matches_current_manifest(
                current_manifest_path,
                requested_model=config.model,
                source_issue_date=source_issue_date,
                source_issue_url=source_issue_url,
                source_evidence=source_evidence,
                articles_out=articles_out,
                grc_article_count=grc_article_count,
                has_regulatory_source=has_regulatory_source,
            ):
                unchanged_report = True
                logger.info(
                    "Skipping generative report synthesis: selected GRC evidence matches "
                    "the current published manifest"
                )
            else:
                prior_coverage = (
                    load_prior_coverage(
                        archive_dir,
                        source_evidence,
                        before_timestamp=_utc_now(),
                    )
                    if archive_dir is not None
                    else []
                )
                if prior_coverage:
                    report_generation = await model_service.generate_grc_report(
                        analysis_results, feed_data, prior_coverage=prior_coverage
                    )
                else:
                    report_generation = await model_service.generate_grc_report(
                        analysis_results, feed_data
                    )
                report_content = report_generation.content
                resolved_model = report_generation.resolved_model
                report_plan = report_generation.report_plan
                if report_generation.failure_reason:
                    fallback_reason = report_generation.failure_reason
                    refusal_category = (
                        report_generation.refusal_category
                        or classify_fallback_reason_category(fallback_reason)
                    )
                    report_content = ""
                    resolved_model = ""
                elif not resolved_model or resolved_model in ROUTING_ALIASES:
                    fallback_reason = "OpenRouter did not attest a usable upstream model identity"
                    refusal_category = RefusalCategory.PROVIDER_PROVENANCE
                    report_content = ""
                    resolved_model = ""
                if not report_content or report_content.startswith(
                    "# GRC Intelligence Report - Error"
                ):
                    fallback_reason = (
                        fallback_reason or report_content or "empty report content from model"
                    )
                    refusal_category = (
                        refusal_category
                        or report_generation.refusal_category
                        or classify_fallback_reason_category(fallback_reason)
                    )
                    report_content = ""
                    resolved_model = ""

        # Step 7: Create response
        logger.info("Step 7: Creating workflow response")

        generated_at = _utc_now()
        title = f"GRC Intelligence Report - {generated_at.strftime('%Y-%m-%d')}"
        if unchanged_report:
            run_outcome = GenerationRunOutcome.evidence_unchanged()
            report_content = _unchanged_report_content(title, generated_at)
        elif no_eligible_evidence:
            run_outcome = GenerationRunOutcome.no_eligible_evidence(
                fallback_reason=NO_GRC_CANDIDATES_REASON
            )
            report_content = _unavailable_report_content(title, generated_at)
        elif not report_content:
            resolved_refusal = refusal_category or classify_fallback_reason_category(
                fallback_reason
            )
            run_outcome = GenerationRunOutcome.fallback_refused(
                refusal_category=resolved_refusal,
                fallback_reason=fallback_reason or "Model output unavailable",
            )
            report_content = _unavailable_report_content(title, generated_at)
            logger.warning("Model output was unavailable; recording a refused run")
        else:
            run_outcome = GenerationRunOutcome.model_ready(resolved_model=resolved_model)

        report = Report(
            title=title,
            content=report_content,
            generated_at=generated_at,
        )

        analysis_data = analysis_results.get("analysis", {})
        metadata = ReportMetadata(
            article_count=len(articles),
            grc_article_count=grc_article_count,
            analysis_mode=run_outcome.analysis_mode,
            outcome=run_outcome.kind,
            refusal_category=run_outcome.refusal_category,
            fallback_reason=run_outcome.fallback_reason,
            source_name=feed_data.get("title") or "Unknown Feed",
            source_url=feed_url,
            source_home_url=feed_home_url,
            source_issue_date=source_issue_date,
            source_issue_url=source_issue_url,
            analysis_period=generated_at.strftime("%B %Y"),
            requested_model=config.model,
            resolved_model=run_outcome.resolved_model,
            route_provenance=(
                ModelRouteProvenance.summarize(
                    requested_models=[] if stage_routing else [model_service.model.model_id],
                    requested_providers=[model_service.model.provider_id],
                    attempts=model_service.route_attempts,
                ).to_dict()
                if fallback_models and model_service is not None
                else None
            ),
            report_plan=(
                None
                if run_outcome.kind is not GenerationOutcomeKind.MODEL_READY or report_plan is None
                else report_plan.as_json()
            ),
            source_articles=[
                {
                    "title": source["title"],
                    "url": source["url"],
                    "digest_url": source["digest_url"],
                    "cves": source["cves"],
                    "snippet": source["snippet"],
                    "article_evidence": source["article_evidence"],
                    "effective_date_evidence": source["effective_date_evidence"],
                }
                for source in source_evidence
            ],
            regulations_mentioned=analysis_data.get("regulations_mentioned", []),
            frameworks_referenced=analysis_data.get("frameworks_referenced", []),
            industries_affected=analysis_data.get("industries_affected", []),
            regulatory_bodies=analysis_data.get("regulatory_bodies", []),
            relevance_diagnostics=relevance_diagnostics,
        )

        logger.info("GRC workflow completed successfully")
        return WorkflowResponse(
            status=run_outcome.status,
            outcome=run_outcome.kind,
            report=report,
            metadata=metadata,
            articles=articles_out,
        )

    except Exception as e:
        logger.error("Workflow execution failed: {}", type(e).__name__)
        failed_outcome = GenerationRunOutcome.pre_model_failed()
        return WorkflowResponse(
            status=failed_outcome.status,
            outcome=failed_outcome.kind,
            error=APIError(
                code="WORKFLOW_EXECUTION_ERROR",
                message="Workflow execution failed",
            ),
        )
