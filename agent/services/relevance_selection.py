"""Per-article relevance dispositions and selection records.

Selection policy keep-uncertain-v2: when the decision model returns a complete,
valid result, every insufficient-evidence or below-threshold position stays
selected, including when every position is uncertain. Only accepted irrelevant
labels are not selected. Unavailable or invalid results keep the full legacy
selection. keep-uncertain-v1 routed an all-uncertain result to the full legacy
path, where the prose parser could still drop those articles.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
import hashlib
import re
from typing import Any

from core.article_selection import (
    analyze_selected,
    article_text,
    local_overrides,
    workflow_selected,
)
from core.content_policy import contains_virtual_event
from models.api import ArticleInput
from services.relevance_decisions import ArticleDecision, RelevanceResult

SELECTION_POLICY = "keep-uncertain-v2"

DECISION_ROUTE = "decision"
LEGACY_FULL = "legacy_full"

ACCEPTED_RELEVANT = "accepted_relevant"
ACCEPTED_IRRELEVANT = "accepted_irrelevant"
CO_MENTION_RESCUED = "co_mention_rescued"
UNCERTAIN_KEPT = "uncertain_kept"
INSUFFICIENT_EVIDENCE_KEPT = "insufficient_evidence_kept"
KEPT_UNDECIDED = frozenset({UNCERTAIN_KEPT, INSUFFICIENT_EVIDENCE_KEPT})

INTERNAL_ERROR = "internal_error"
FALLBACK_ERROR = "fallback_error"

MAX_ANCHOR_BATCH_FREQUENCY = 4
CVE_ANCHOR_PATTERN = re.compile(r"\bCVE-\d{4}-\d{4,}\b", re.IGNORECASE)
_STRUCTURED_ANCHOR_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:NIST[ \t]+)?SP[ \t]+800-\d+(?:r\d+)?\b",
        r"\bISO(?:/IEC)?[ \t]+\d{4,5}(?::\d{4})?\b",
        r"\bFIPS[ \t]+(?:PUB[ \t]+)?\d{3}(?:-\d+)?\b",
        r"\bPCI[ \t-]+DSS(?:[ \t]+v?\d+(?:\.\d+)*)?\b",
        r"\b(?:BOD|ED)[ \t]+\d{2}-\d{2}\b",
        r"\b(?:Docket|File|Release|Case|Order)[ \t]+(?:No\.?[ \t]*)?(?=[A-Z0-9.-]*\d)[A-Z0-9][A-Z0-9.-]{1,24}\b",
        r"\b(?:GDPR|DORA|NIS2|HIPAA|SOX|CCPA|CPRA|SEC|FINRA|FTC|OCC|FDIC|EBA|ESMA)"
        r"[ \t]+(?:Article|Section|Rule|Directive|Regulation|Order)"
        r"[ \t]+(?=[A-Z0-9.-]*\d)[A-Z0-9][A-Z0-9.-]{0,16}\b",
        r"\bSOC[ \t]+[123][ \t]+Type[ \t]+(?:I|II)\b",
    )
)
_ENTITY_PHRASE_PATTERN = re.compile(
    r"\b(?:[A-Z][A-Za-z0-9.&-]{1,}|[A-Z]{2,})"
    r"(?:[ \t]+(?:[A-Z][A-Za-z0-9.&-]{1,}|[A-Z]{2,}|v?\d+(?:\.\d+)*)){1,3}\b"
)
GENERIC_ANCHOR_STOPWORDS: frozenset[str] = frozenset(
    {
        "access",
        "across",
        "advisory",
        "after",
        "agency",
        "alert",
        "alerts",
        "and",
        "annual",
        "april",
        "attack",
        "attacks",
        "audit",
        "august",
        "before",
        "breach",
        "breaches",
        "breaking",
        "cloud",
        "compliance",
        "control",
        "controls",
        "critical",
        "cyber",
        "cybersecurity",
        "daily",
        "data",
        "december",
        "digital",
        "enterprise",
        "february",
        "federal",
        "for",
        "friday",
        "from",
        "global",
        "governance",
        "incident",
        "incidents",
        "into",
        "january",
        "july",
        "june",
        "latest",
        "local",
        "major",
        "management",
        "march",
        "may",
        "monday",
        "monthly",
        "multiple",
        "national",
        "network",
        "networks",
        "new",
        "november",
        "october",
        "online",
        "other",
        "over",
        "patch",
        "patches",
        "platform",
        "policy",
        "private",
        "public",
        "quarterly",
        "recent",
        "report",
        "review",
        "risk",
        "same",
        "saturday",
        "security",
        "september",
        "service",
        "services",
        "several",
        "software",
        "sunday",
        "system",
        "systems",
        "that",
        "the",
        "these",
        "this",
        "those",
        "threat",
        "threats",
        "thursday",
        "today",
        "tuesday",
        "under",
        "update",
        "updates",
        "vulnerabilities",
        "vulnerability",
        "wednesday",
        "weekly",
        "with",
        "within",
    }
)
_LEADING_ENTITY_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "after",
        "an",
        "april",
        "as",
        "at",
        "august",
        "before",
        "by",
        "critical",
        "december",
        "during",
        "february",
        "for",
        "friday",
        "from",
        "in",
        "january",
        "july",
        "june",
        "latest",
        "major",
        "march",
        "may",
        "monday",
        "new",
        "november",
        "october",
        "of",
        "on",
        "over",
        "recent",
        "saturday",
        "september",
        "sunday",
        "that",
        "the",
        "these",
        "this",
        "those",
        "thursday",
        "to",
        "tuesday",
        "under",
        "wednesday",
        "with",
    }
)


def disposition(decision: ArticleDecision, threshold: float) -> str:
    """Classify one decision; only an accepted irrelevant label is not selected."""
    if decision.label == "insufficient_evidence":
        return INSUFFICIENT_EVIDENCE_KEPT
    if decision.probability < threshold:
        return UNCERTAIN_KEPT
    return ACCEPTED_RELEVANT if decision.label == "relevant" else ACCEPTED_IRRELEVANT


@dataclass(frozen=True)
class SelectionPlan:
    """How the enabled route decides one batch before any generative call."""

    route: str
    reason: str | None
    decisions: tuple[ArticleDecision, ...] | None
    dispositions: tuple[str, ...]
    # Set only on the decision route; a legacy_full batch is decided by legacy output.
    model_selected: tuple[bool, ...] | None
    # Positions sent to the subset generative call, which enriches aggregates only.
    fallback_indices: tuple[int, ...]
    # Positions promoted from accepted_irrelevant via shared kept-item anchors.
    rescued_co_mention_indices: tuple[int, ...] = ()

    @property
    def rescued_co_mention_count(self) -> int:
        return len(self.rescued_co_mention_indices)


def is_promotional_article(article: ArticleInput) -> bool:
    """Return True when content policy marks the article as a promotional item."""
    return contains_virtual_event(
        {
            "title": article.title,
            "summary": article.summary,
            "content": article.content,
            "source": article.source,
        }
    )


def _valid_entity_tokens(tokens: list[str]) -> list[str] | None:
    cleaned = [token.strip(".,;:-") for token in tokens]
    cleaned = [token for token in cleaned if token]
    while len(cleaned) >= 2 and cleaned[0].lower() in _LEADING_ENTITY_STOPWORDS:
        cleaned = cleaned[1:]
    if len(cleaned) < 2:
        return None
    lowered = [token.lower() for token in cleaned]
    specific = [
        token
        for token in lowered
        if any(char.isalpha() for char in token) and token not in GENERIC_ANCHOR_STOPWORDS
    ]
    if not specific:
        return None
    if len(cleaned) == 2 and len(specific) == 1 and len(specific[0]) < 3:
        return None
    return lowered


def extract_co_mention_anchors(article: ArticleInput) -> frozenset[str]:
    """Extract canonical CVE IDs and specific multi-token entity/docket anchors."""
    text = article_text(article)
    anchors: set[str] = set()

    for match in CVE_ANCHOR_PATTERN.finditer(text):
        anchors.add(match.group(0).upper())

    for pattern in _STRUCTURED_ANCHOR_PATTERNS:
        for match in pattern.finditer(text):
            normalized = re.sub(r"\s+", " ", match.group(0).strip()).lower()
            words = re.findall(r"[a-z]+", normalized)
            if words and not all(word in GENERIC_ANCHOR_STOPWORDS for word in words):
                anchors.add(normalized)

    entity_text = CVE_ANCHOR_PATTERN.sub(" | ", text)
    for match in _ENTITY_PHRASE_PATTERN.finditer(entity_text):
        lowered = _valid_entity_tokens(match.group(0).split())
        if lowered is None:
            continue
        anchors.add(" ".join(lowered))
        if (
            len(lowered) >= 3
            and lowered[0] not in GENERIC_ANCHOR_STOPWORDS
            and lowered[1] not in GENERIC_ANCHOR_STOPWORDS
            and len(lowered[0]) >= 3
            and len(lowered[1]) >= 3
        ):
            anchors.add(f"{lowered[0]} {lowered[1]}")

    return frozenset(anchors)


def rescue_co_mentioned_selections(
    plan: SelectionPlan,
    articles: Sequence[ArticleInput],
    *,
    max_anchor_frequency: int = MAX_ANCHOR_BATCH_FREQUENCY,
) -> SelectionPlan:
    """Order-independently rescue non-promotional drops sharing kept-item anchors.

    Anchors are extracted only from non-promotional kept (accepted_relevant)
    items and capped at ``max_anchor_frequency`` across the batch so ubiquitous
    topics never cause runaway promotion. All-uncertain batches keep their
    ``keep-uncertain-v2`` dispositions unchanged, and noise-only batches with
    zero kept items rescue zero items.
    """
    if plan.route != DECISION_ROUTE or plan.model_selected is None or plan.decisions is None:
        return plan
    if len(articles) != len(plan.dispositions):
        raise ValueError("Articles do not match selection plan length")

    promotional = [is_promotional_article(article) for article in articles]
    kept_indices = [
        index
        for index, item in enumerate(plan.dispositions)
        if item == ACCEPTED_RELEVANT and not promotional[index]
    ]
    if not kept_indices:
        return plan

    article_anchors = [extract_co_mention_anchors(article) for article in articles]
    article_cves = [
        frozenset(anchor for anchor in anchors if CVE_ANCHOR_PATTERN.fullmatch(anchor))
        for anchors in article_anchors
    ]
    batch_frequency: Counter[str] = Counter()
    for anchors in article_anchors:
        batch_frequency.update(anchors)

    allowed_anchors = {
        anchor for anchor, frequency in batch_frequency.items() if frequency <= max_anchor_frequency
    }
    seed_profiles = [
        (article_anchors[index] & allowed_anchors, article_cves[index])
        for index in kept_indices
        if article_anchors[index] & allowed_anchors
    ]
    if not seed_profiles:
        return plan

    dispositions = list(plan.dispositions)
    model_selected = list(plan.model_selected)
    rescued: list[int] = []
    for index, item in enumerate(plan.dispositions):
        if item != ACCEPTED_IRRELEVANT or promotional[index]:
            continue
        candidate_anchors = article_anchors[index]
        candidate_cves = article_cves[index]
        matched = False
        for seed_anchors, seed_cves in seed_profiles:
            if seed_cves and candidate_cves and seed_cves.isdisjoint(candidate_cves):
                continue
            if candidate_anchors & seed_anchors:
                matched = True
                break
        if matched:
            dispositions[index] = CO_MENTION_RESCUED
            model_selected[index] = True
            rescued.append(index)

    if not rescued:
        return plan

    return SelectionPlan(
        route=plan.route,
        reason=plan.reason,
        decisions=plan.decisions,
        dispositions=tuple(dispositions),
        model_selected=tuple(model_selected),
        fallback_indices=plan.fallback_indices,
        rescued_co_mention_indices=tuple(rescued),
    )


def _ordered(result: RelevanceResult, count: int) -> tuple[ArticleDecision, ...] | None:
    by_index: dict[int, ArticleDecision] = {}
    for item in result.decisions:
        if not 0 <= item.index < count or item.index in by_index:
            return None
        by_index[item.index] = item
    if len(by_index) != count:
        return None
    return tuple(by_index[index] for index in range(count))


def _legacy(reason: str, count: int) -> SelectionPlan:
    return SelectionPlan(LEGACY_FULL, reason, None, (LEGACY_FULL,) * count, None, ())


def plan_selection(
    result: RelevanceResult | None,
    failure: str | None,
    count: int,
    threshold: float,
    *,
    articles: Sequence[ArticleInput] | None = None,
) -> SelectionPlan:
    """Apply keep-uncertain-v2 to one batch of decisions or a decision failure."""
    if result is None:
        if failure is None or failure == INTERNAL_ERROR:
            return _legacy(INTERNAL_ERROR, count)
        return _legacy(f"jev_{failure}", count)
    decisions = _ordered(result, count)
    if decisions is None:
        # A missing or duplicate position is an invariant failure, never a drop.
        return _legacy(INTERNAL_ERROR, count)
    dispositions = tuple(disposition(item, threshold) for item in decisions)
    # An all-uncertain result is still a complete decision: every position stays
    # selected. If the caller enriches the group, it is never parsed for selection.
    plan = SelectionPlan(
        DECISION_ROUTE,
        None,
        decisions,
        dispositions,
        tuple(item != ACCEPTED_IRRELEVANT for item in dispositions),
        tuple(index for index, item in enumerate(dispositions) if item in KEPT_UNDECIDED),
    )
    if articles is not None:
        return rescue_co_mentioned_selections(plan, articles)
    return plan


def selection_summary(
    plan: SelectionPlan,
    records: Sequence[SelectionRecord] | None = None,
) -> dict[str, Any]:
    """Build a content-free, storage-safe diagnostic summary for one selection plan."""
    summary: dict[str, Any] = {
        "policy": SELECTION_POLICY,
        "route": plan.route,
        "reason": plan.reason,
        "rescued_co_mention_count": plan.rescued_co_mention_count,
    }
    if records is not None:
        summary["positions"] = len(records)
        summary["selected_positions"] = sum(record.workflow_selected is True for record in records)
        summary["dropped_positions"] = sum(record.workflow_selected is False for record in records)
        summary["undecided_positions"] = sum(record.workflow_selected is None for record in records)
    return summary


def article_key(url: str) -> str:
    """A stable article identity that carries no article text."""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SelectionRecord:
    """One position's selection, with no article text."""

    index: int
    article_key: str
    route: str
    disposition: str
    reason: str | None
    label: str | None
    probabilities: dict[str, float] | None
    confidence: float | None
    model_selected: bool | None
    entity_override: bool
    risk_override: bool
    workflow_selected: bool | None
    analyze_selected: bool | None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def selection_records(
    articles: Sequence[ArticleInput],
    plan: SelectionPlan,
    *,
    legacy_selected: Sequence[bool] | None = None,
    analysis_failed: bool = False,
) -> tuple[SelectionRecord, ...]:
    """Build one record per position for the enabled route or its shadow counterfactual.

    ``legacy_selected`` is the legacy mask for a legacy_full plan. A failed analysis
    leaves every model selection unknown.
    """
    model = plan.model_selected if plan.route == DECISION_ROUTE else legacy_selected
    if model is not None and len(model) != len(articles):
        raise ValueError("Selection mask does not cover every position")
    reason = FALLBACK_ERROR if analysis_failed and plan.route == DECISION_ROUTE else plan.reason
    records = []
    for index, article in enumerate(articles):
        entity, risk = local_overrides(article)
        chosen = None if analysis_failed or model is None else model[index]
        decision = plan.decisions[index] if plan.decisions is not None else None
        records.append(
            SelectionRecord(
                index=index,
                article_key=article_key(article.url),
                route=plan.route,
                disposition=plan.dispositions[index],
                reason=reason,
                label=decision.label if decision else None,
                probabilities=dict(decision.probabilities) if decision else None,
                confidence=decision.confidence if decision else None,
                model_selected=chosen,
                entity_override=entity,
                risk_override=risk,
                workflow_selected=workflow_selected(entity=entity, risk=risk, model=chosen),
                analyze_selected=analyze_selected(entity=entity, model=chosen),
            )
        )
    return tuple(records)


def keep_violations(records: Sequence[SelectionRecord], threshold: float) -> tuple[int, ...]:
    """Positions that break the keep contract, judged from raw labels.

    A record carrying a raw decision must be on the decision route, so an
    all-uncertain result cannot hide as ``legacy_full``. Every raw
    insufficient-evidence or below-threshold label must keep an undecided
    disposition and stay selected unless the enrichment call failed, which
    leaves its selection unknown rather than dropped.
    """
    violations = []
    for record in records:
        if record.label is None or record.probabilities is None:
            continue
        undecided = (
            record.label == "insufficient_evidence"
            or record.probabilities[record.label] < threshold
        )
        if record.route != DECISION_ROUTE:
            violations.append(record.index)
        elif undecided and (
            record.disposition not in KEPT_UNDECIDED
            or record.model_selected is False
            or (record.model_selected is None and record.reason != FALLBACK_ERROR)
        ):
            violations.append(record.index)
    return tuple(violations)
