"""Deterministic 30-day backward reporting-connections matcher.

Implements the ``reporting-connections`` v1 contract rules (strictly backward
30-day window, same-source exclusion, explicit basis priority, dotted-brand
anchor equivalence, bounded corpus frequency, and corroboration checks) with
zero network calls and zero runtime dependency outside ``agent/core``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import ipaddress
import re

from core.reporting_identity import ReportingIdentityError, normalize_reporting_url

SCHEMA_VERSION = 1
CONTRACT_NAME = "reporting-connections"
CONTRACT_VERSION = 1

WINDOW_DAYS = 30
MIN_DAYS_APART = 1
EXCLUDE_SAME_SOURCE_URL = True
MAX_CONNECTIONS_PER_ITEM = 3
MAX_ANCHOR_DOC_COUNT = 10
MAX_ANCHOR_DOC_RATIO = 0.025
MIN_CORPUS_SIZE_FOR_RATIO = 50
MIN_CORROBORATING_TERMS_FOR_SINGLE_TITLE_ANCHOR = 1
MIN_DISTINCTIVE_ANCHORS_WITHOUT_TITLE_BOTH = 2

ALLOWED_BASES: tuple[str, ...] = (
    "same_cve",
    "cites_prior_source",
    "inferred_30d_thread",
)
BASIS_PRIORITY: tuple[str, ...] = (
    "same_cve",
    "cites_prior_source",
    "inferred_30d_thread",
)
BASIS_RANK: Mapping[str, int] = {basis: index for index, basis in enumerate(BASIS_PRIORITY)}

EPISTEMIC_LABELS: Mapping[str, str] = {
    "same_cve": "Shared CVE coverage (30d)",
    "cites_prior_source": "Cited prior coverage (30d)",
    "inferred_30d_thread": "Earlier related coverage (30d)",
}
EPISTEMIC_DISCLOSURE = (
    "Connections identify prior coverage within 30 days by shared CVE, direct "
    "source citation, or bounded entity correlation. Inferred threads indicate "
    "related prior reporting and do not assert verified single-incident equivalence."
)

CVE_PATTERN = re.compile(r"\bCVE-\d{4}-\d{4,}\b", re.IGNORECASE)
CVE_FULL_PATTERN = re.compile(r"^cve-\d{4}-\d{4,}$")
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*")
POSSESSIVE_STRIP_PATTERN = re.compile(r"['’]s\b")
VERSION_NUMBER_PATTERN = re.compile(r"^\d+(?:\.\d+)*$")
HTTP_URL_PATTERN = re.compile(r"https?://[^\s)\]>\"']+")
IPV4_SHAPE_PATTERN = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")
SENTENCE_BOUNDARY_CHARS = frozenset({".", "!", "?", "\n", ":"})

STANDARD_DOMAIN_OR_FILE_SUFFIXES: frozenset[str] = frozenset(
    {
        "7z",
        "ai",
        "apk",
        "app",
        "asp",
        "aspx",
        "au",
        "bat",
        "bin",
        "biz",
        "ca",
        "cfm",
        "cgi",
        "cn",
        "co",
        "com",
        "css",
        "csv",
        "de",
        "dev",
        "dll",
        "dmg",
        "doc",
        "docx",
        "edu",
        "exe",
        "fr",
        "gg",
        "gif",
        "gov",
        "gz",
        "htm",
        "html",
        "ico",
        "in",
        "info",
        "int",
        "io",
        "ipa",
        "jpeg",
        "jpg",
        "jp",
        "js",
        "json",
        "jsp",
        "md",
        "me",
        "mil",
        "msi",
        "net",
        "org",
        "pdf",
        "php",
        "pkg",
        "png",
        "ps1",
        "py",
        "rar",
        "ru",
        "sh",
        "so",
        "svg",
        "tar",
        "ts",
        "tv",
        "txt",
        "uk",
        "us",
        "webp",
        "xls",
        "xlsx",
        "xml",
        "xyz",
        "yaml",
        "yml",
        "zip",
    }
)

STOPWORDS: frozenset[str] = frozenset(
    {
        "about",
        "according",
        "across",
        "add",
        "added",
        "adds",
        "admit",
        "admits",
        "admitted",
        "affect",
        "affected",
        "affecting",
        "affects",
        "after",
        "again",
        "against",
        "age",
        "all",
        "allow",
        "allowed",
        "allows",
        "along",
        "already",
        "also",
        "and",
        "announce",
        "announced",
        "announces",
        "another",
        "apr",
        "april",
        "are",
        "around",
        "aug",
        "august",
        "because",
        "been",
        "before",
        "behind",
        "being",
        "between",
        "beyond",
        "block",
        "blocked",
        "blocks",
        "but",
        "can",
        "caught",
        "confirm",
        "confirmed",
        "confirms",
        "could",
        "daily",
        "days",
        "dec",
        "december",
        "despite",
        "disclose",
        "disclosed",
        "discloses",
        "disclosure",
        "discovered",
        "drop",
        "dropped",
        "drops",
        "during",
        "eight",
        "expose",
        "exposed",
        "exposes",
        "exposing",
        "feb",
        "february",
        "find",
        "finds",
        "first",
        "five",
        "flag",
        "flagged",
        "flags",
        "for",
        "found",
        "four",
        "fri",
        "friday",
        "from",
        "gave",
        "get",
        "gets",
        "give",
        "gives",
        "got",
        "had",
        "has",
        "have",
        "help",
        "helping",
        "helps",
        "here",
        "hit",
        "hits",
        "how",
        "impact",
        "impacting",
        "impacts",
        "into",
        "investigated",
        "investigates",
        "investigating",
        "its",
        "jan",
        "january",
        "jul",
        "july",
        "jun",
        "june",
        "just",
        "keep",
        "keeps",
        "kept",
        "latest",
        "let",
        "lets",
        "major",
        "make",
        "many",
        "mar",
        "march",
        "may",
        "missed",
        "mon",
        "monday",
        "month",
        "months",
        "more",
        "most",
        "multiple",
        "new",
        "nine",
        "not",
        "nov",
        "november",
        "now",
        "oct",
        "october",
        "one",
        "only",
        "other",
        "our",
        "out",
        "over",
        "push",
        "pushes",
        "recap",
        "recent",
        "report",
        "reported",
        "reportedly",
        "reports",
        "reveal",
        "revealed",
        "reveals",
        "said",
        "sat",
        "saturday",
        "say",
        "says",
        "second",
        "sep",
        "september",
        "seven",
        "should",
        "show",
        "showed",
        "shows",
        "since",
        "six",
        "some",
        "state",
        "still",
        "stop",
        "stops",
        "such",
        "sun",
        "sunday",
        "take",
        "taken",
        "takes",
        "target",
        "targeted",
        "targeting",
        "targets",
        "ten",
        "than",
        "that",
        "the",
        "their",
        "them",
        "there",
        "they",
        "third",
        "this",
        "three",
        "through",
        "thu",
        "thursday",
        "today",
        "told",
        "took",
        "tue",
        "tuesday",
        "turn",
        "turns",
        "two",
        "uncovered",
        "under",
        "urge",
        "urged",
        "urges",
        "used",
        "using",
        "warn",
        "warned",
        "warning",
        "warnings",
        "warns",
        "was",
        "wed",
        "wednesday",
        "week",
        "weekly",
        "weeks",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "why",
        "will",
        "with",
        "within",
        "without",
        "would",
        "year",
        "years",
        "your",
    }
)

GENERIC_SECURITY_TERMS: frozenset[str] = frozenset(
    {
        "0-day",
        "access",
        "account",
        "accounts",
        "active",
        "actively",
        "actor",
        "actors",
        "address",
        "admin",
        "administrator",
        "admits",
        "advisories",
        "advisory",
        "africa",
        "agencies",
        "agency",
        "agent",
        "agents",
        "ai",
        "ai-assisted",
        "ai-driven",
        "ai-powered",
        "alert",
        "alerts",
        "amazon",
        "american",
        "americans",
        "android",
        "anthropic",
        "api",
        "apis",
        "app",
        "app-store",
        "apple",
        "application",
        "applications",
        "apps",
        "artificial",
        "asia",
        "attack",
        "attacker",
        "attackers",
        "attacks",
        "attribution",
        "audit",
        "australian",
        "authorities",
        "authority",
        "automated",
        "autonomous",
        "aws",
        "backdoor",
        "backdoors",
        "ban",
        "bank",
        "banks",
        "belarus",
        "belarusian",
        "billion",
        "bleeping",
        "bleepingcomputer",
        "bod",
        "botnet",
        "breach",
        "breached",
        "breaches",
        "british",
        "browser",
        "bug",
        "bugs",
        "bureau",
        "bypass",
        "c2",
        "ca",
        "campaign",
        "campaigns",
        "canadian",
        "capabilities",
        "cas",
        "catalog",
        "center",
        "centre",
        "cert",
        "cert-in",
        "certificate",
        "certificates",
        "chain",
        "china",
        "chinese",
        "chrome",
        "cisa",
        "cisco",
        "ciso",
        "cisos",
        "classic",
        "cli",
        "client",
        "cloud",
        "cloudflare",
        "cluster",
        "clusters",
        "cni",
        "code",
        "command",
        "commands",
        "commission",
        "commons",
        "companies",
        "company",
        "compliance",
        "compromise",
        "compromised",
        "computer",
        "confirm",
        "confirms",
        "console",
        "consoles",
        "container",
        "containers",
        "control",
        "controller",
        "controllers",
        "corruption",
        "creative",
        "credential",
        "credentials",
        "critical",
        "cryptographic",
        "cryptography",
        "customer",
        "customers",
        "cve",
        "cves",
        "cvss",
        "cyber",
        "cyberattack",
        "cyberattacks",
        "cybersecurity",
        "dark",
        "darkreading",
        "data",
        "defense",
        "defenses",
        "defender",
        "defenders",
        "department",
        "device",
        "devices",
        "digital",
        "director",
        "disruption",
        "disruptions",
        "dlp",
        "dns",
        "domain",
        "domains",
        "download",
        "downloads",
        "downtime",
        "during",
        "editors",
        "email",
        "emails",
        "encryption",
        "energy",
        "enforcement",
        "enterprise",
        "era",
        "escalation",
        "escape",
        "espionage",
        "europe",
        "european",
        "execution",
        "expert",
        "experts",
        "exploit",
        "exploitation",
        "exploited",
        "exploiting",
        "exploits",
        "extension",
        "extensions",
        "extortion",
        "faa",
        "fake",
        "fbi",
        "fceb",
        "features",
        "federal",
        "file",
        "files",
        "financial",
        "fix",
        "fixed",
        "fixes",
        "flaw",
        "flaws",
        "france",
        "framework",
        "frameworks",
        "fraud",
        "french",
        "ftp",
        "future",
        "gang",
        "gangs",
        "gdpr",
        "german",
        "germany",
        "github",
        "global",
        "google",
        "google-play",
        "governance",
        "government",
        "group",
        "groups",
        "guide",
        "hack",
        "hacked",
        "hacker",
        "hackers",
        "hacking",
        "hardware",
        "health",
        "healthcare",
        "high",
        "hijack",
        "hospital",
        "hospitals",
        "host",
        "hosts",
        "html",
        "http",
        "https",
        "hundreds",
        "ics",
        "ict",
        "identity",
        "incident",
        "incidents",
        "india",
        "indian",
        "infect",
        "infected",
        "info",
        "information",
        "infrastructure",
        "injection",
        "insights",
        "install",
        "installed",
        "intelligence",
        "internet",
        "investigation",
        "ios",
        "ip",
        "iphone",
        "iran",
        "iranian",
        "isc",
        "israel",
        "israeli",
        "issue",
        "issues",
        "italian",
        "italy",
        "japan",
        "japanese",
        "json",
        "kernel",
        "kev",
        "key",
        "keys",
        "known",
        "korea",
        "korean",
        "krebs",
        "krebsonsecurity",
        "kvm",
        "law",
        "leak",
        "leaked",
        "leaks",
        "library",
        "license",
        "link",
        "links",
        "linux",
        "llm",
        "low",
        "macos",
        "malware",
        "management",
        "manager",
        "medium",
        "memory",
        "message",
        "messages",
        "meta",
        "microsoft",
        "millions",
        "ministry",
        "model",
        "models",
        "modern",
        "msp",
        "msps",
        "nation",
        "national",
        "network",
        "networks",
        "new",
        "nist",
        "noncommercial",
        "north",
        "nsa",
        "nvidia",
        "offline",
        "official",
        "officials",
        "on-premises",
        "online",
        "open-source",
        "openai",
        "operation",
        "oracle",
        "organization",
        "organizations",
        "os",
        "ot",
        "outage",
        "outages",
        "overflow",
        "page",
        "pages",
        "password",
        "passwords",
        "patch",
        "patched",
        "patches",
        "patching",
        "payment",
        "payments",
        "pc",
        "pcs",
        "pdf",
        "percent",
        "personal",
        "phishing",
        "pki",
        "platform",
        "platforms",
        "play",
        "plc",
        "plcs",
        "plugin",
        "plugins",
        "police",
        "post-quantum",
        "power",
        "pqc",
        "pre-auth",
        "privacy",
        "private",
        "privilege",
        "provider",
        "providers",
        "public",
        "ransom",
        "ransomware",
        "rce",
        "reading",
        "regulator",
        "regulators",
        "regulatory",
        "release",
        "released",
        "remote",
        "researcher",
        "researchers",
        "response",
        "reverse",
        "reverse-shell",
        "risk",
        "root",
        "router",
        "routers",
        "russia",
        "russian",
        "sandbox",
        "sans",
        "scam",
        "scams",
        "school",
        "schools",
        "sdk",
        "sec",
        "secret",
        "secrets",
        "security",
        "self-hosted",
        "sensitive",
        "series",
        "server",
        "servers",
        "service",
        "services",
        "severity",
        "shell",
        "shells",
        "soc",
        "software",
        "spain",
        "spanish",
        "spotlight",
        "spyware",
        "sql",
        "ssh",
        "state-aligned",
        "state-sponsored",
        "states",
        "steal",
        "stole",
        "stolen",
        "store",
        "stormcast",
        "supply",
        "support",
        "system",
        "systems",
        "taiwan",
        "team",
        "teams",
        "thehackernews",
        "third-party",
        "thousands",
        "threat",
        "threats",
        "threatsday",
        "tls",
        "token",
        "tokens",
        "tool",
        "tools",
        "trojan",
        "tv",
        "u.k",
        "u.s",
        "ui",
        "uk",
        "united",
        "unpatched",
        "update",
        "updated",
        "updates",
        "url",
        "urls",
        "us",
        "usa",
        "user",
        "users",
        "using",
        "vendor",
        "vendors",
        "version",
        "versions",
        "video",
        "vm",
        "vms",
        "vpn",
        "vulnerabilities",
        "vulnerability",
        "vulnerable",
        "warns",
        "web",
        "website",
        "websites",
        "wild",
        "windows",
        "world",
        "xml",
        "xss",
        "zero-day",
        "zero-trust",
    }
)

_EXCLUDED_ANCHOR_TERMS: frozenset[str] = STOPWORDS | GENERIC_SECURITY_TERMS


@dataclass(frozen=True)
class ConnectionItem:
    """Normalized representation of a finding or source item for connection checks."""

    url: str
    title: str
    summary: str = ""
    published_at: datetime | str | None = None
    issue_date: str | None = None
    cves: tuple[str, ...] = ()
    referenced_urls: tuple[str, ...] = ()
    extra_titles: tuple[str, ...] = ()


@dataclass(frozen=True)
class AnchorProfile:
    """Extracted identity, anchor tokens, and corroborating terms for one item."""

    canonical_url: str | None
    cves: frozenset[str]
    referenced_urls: frozenset[str]
    title_anchors: dict[str, str]
    all_anchors: dict[str, str]
    corroborating_terms: frozenset[str]


@dataclass(frozen=True)
class ConnectionEvaluation:
    """Result of evaluating one source item against one strictly earlier target."""

    connected: bool
    basis: str | None = None
    epistemic_label: str | None = None
    days_apart: int | None = None
    shared_terms: tuple[str, ...] = ()
    corroborating_terms: tuple[str, ...] = ()
    reason: str | None = None


def safe_canonical_url(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return normalize_reporting_url(value)
    except ReportingIdentityError:
        return None


def _parse_utc_datetime(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _parse_issue_date(value: str | None) -> date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def _item_time(item: ConnectionItem) -> tuple[datetime | None, date | None]:
    dt = _parse_utc_datetime(item.published_at)
    if dt is not None:
        return dt, dt.date()
    return None, _parse_issue_date(item.issue_date)


def extract_cves(texts: Sequence[str], explicit: Iterable[str] = ()) -> frozenset[str]:
    found: set[str] = set()
    for candidate in explicit:
        if isinstance(candidate, str):
            normalized = candidate.strip().upper()
            if CVE_FULL_PATTERN.fullmatch(normalized.lower()):
                found.add(normalized)
    for text in texts:
        if not text:
            continue
        for match in CVE_PATTERN.finditer(text):
            found.add(match.group(0).upper())
    return frozenset(found)


def extract_referenced_urls(
    texts: Sequence[str],
    explicit: Iterable[str] = (),
    *,
    exclude_url: str | None = None,
) -> frozenset[str]:
    found: set[str] = set()
    for candidate in explicit:
        canonical = safe_canonical_url(candidate)
        if canonical is not None and canonical != exclude_url:
            found.add(canonical)
    for text in texts:
        if not text:
            continue
        for match in HTTP_URL_PATTERN.finditer(text):
            raw = match.group(0).rstrip(".,;:!?)\"'")
            canonical = safe_canonical_url(raw)
            if canonical is not None and canonical != exclude_url:
                found.add(canonical)
    return frozenset(found)


def _strip_possessives(text: str) -> str:
    return POSSESSIVE_STRIP_PATTERN.sub("", text)


def _is_global_ipv4(lower_token: str) -> bool:
    if not IPV4_SHAPE_PATTERN.fullmatch(lower_token):
        return False
    try:
        return ipaddress.IPv4Address(lower_token).is_global
    except ValueError:
        return False


def _anchor_key(token: str) -> str | None:
    low = token.lower()
    if VERSION_NUMBER_PATTERN.fullmatch(low) or CVE_FULL_PATTERN.fullmatch(low):
        return None
    if low in _EXCLUDED_ANCHOR_TERMS:
        return None
    if "." in low:
        if _is_global_ipv4(low):
            return low
        if IPV4_SHAPE_PATTERN.fullmatch(low):
            return None
        parts = low.split(".")
        if parts[-1] in STANDARD_DOMAIN_OR_FILE_SUFFIXES:
            return None
        collapsed = low.replace(".", "")
        if (
            len(collapsed) < 3
            or collapsed in _EXCLUDED_ANCHOR_TERMS
            or VERSION_NUMBER_PATTERN.fullmatch(collapsed)
        ):
            return None
        return collapsed
    if len(low) < 3:
        return None
    if "-" in low or "_" in low:
        parts = [part for part in re.split(r"[-_]+", low) if part]
        if parts and all(
            part in _EXCLUDED_ANCHOR_TERMS or VERSION_NUMBER_PATTERN.fullmatch(part)
            for part in parts
        ):
            return None
    return low


def _has_structural_signature(token: str) -> bool:
    low = token.lower()
    if "." in low:
        if _is_global_ipv4(low):
            return True
        if not VERSION_NUMBER_PATTERN.fullmatch(low) and any(ch.isalpha() for ch in token):
            parts = low.split(".")
            if parts[-1] not in STANDARD_DOMAIN_OR_FILE_SUFFIXES:
                return True
    has_alpha = any(ch.isalpha() for ch in token)
    has_digit = any(ch.isdigit() for ch in token)
    if has_alpha and has_digit:
        return True
    if any(ch.islower() for ch in token) and any(ch.isupper() for ch in token[1:]):
        return True
    alpha_chars = [ch for ch in token if ch.isalpha()]
    if len(alpha_chars) >= 3 and all(ch.isupper() for ch in alpha_chars):
        return True
    return False


def _is_plain_capitalized_proper_noun(token: str) -> bool:
    return len(token) >= 4 and token[0].isupper() and any(ch.islower() for ch in token[1:])


def _is_title_case(title: str) -> bool:
    cleaned = _strip_possessives(title)
    words = [
        match.group(0)
        for match in TOKEN_PATTERN.finditer(cleaned)
        if len(match.group(0)) >= 4 and match.group(0).isalpha()
    ]
    if len(words) < 3:
        return False
    capitalized = sum(1 for word in words if word[0].isupper())
    return (capitalized / len(words)) >= 0.6


def _is_sentence_initial(text: str, start: int) -> bool:
    cursor = start - 1
    while cursor >= 0 and text[cursor] in " \t\"'([{\u201c\u2018":
        cursor -= 1
    if cursor < 0:
        return True
    return text[cursor] in SENTENCE_BOUNDARY_CHARS


def _prefer_display(current: str | None, candidate: str) -> str:
    if current is None:
        return candidate

    def rank(token: str) -> tuple[int, int, int, int, str]:
        has_dot = 1 if "." in token else 0
        mixed_case = (
            1 if any(ch.isupper() for ch in token) and any(ch.islower() for ch in token) else 0
        )
        has_upper = 1 if any(ch.isupper() for ch in token) else 0
        return (has_dot, mixed_case, has_upper, len(token), token)

    return candidate if rank(candidate) > rank(current) else current


def _singularize_corroborating(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("es") and word[:-2].endswith(("sh", "ch", "x", "z", "s")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is", "os")):
        return word[:-1]
    return word


def _extract_corroborating_terms(texts: Sequence[str]) -> frozenset[str]:
    terms: set[str] = set()
    for text in texts:
        if not text:
            continue
        cleaned = _strip_possessives(text)
        for match in TOKEN_PATTERN.finditer(cleaned):
            raw = match.group(0).lower()
            if VERSION_NUMBER_PATTERN.fullmatch(raw) or CVE_FULL_PATTERN.fullmatch(raw):
                continue
            parts = (
                [part for part in re.split(r"[-_]+", raw) if part]
                if ("-" in raw or "_" in raw)
                else [raw]
            )
            for part in parts:
                if (
                    len(part) < 3
                    or VERSION_NUMBER_PATTERN.fullmatch(part)
                    or CVE_FULL_PATTERN.fullmatch(part)
                    or part in STOPWORDS
                ):
                    continue
                normalized = _singularize_corroborating(part)
                if len(normalized) >= 3 and normalized not in STOPWORDS:
                    terms.add(normalized)
    return frozenset(terms)


def extract_profile(item: ConnectionItem) -> AnchorProfile:
    """Extract canonical URL, CVEs, referenced URLs, distinctive anchors, and terms."""
    canonical_url = safe_canonical_url(item.url)
    titles = tuple(t for t in (item.title, *item.extra_titles) if t)
    all_texts = (*titles, item.summary)

    cves = extract_cves(all_texts, item.cves)
    referenced_urls = extract_referenced_urls(
        all_texts, item.referenced_urls, exclude_url=canonical_url
    )

    summary_clean = _strip_possessives(item.summary)
    summary_caps_keys: set[str] = set()
    summary_lower_keys: set[str] = set()
    all_anchors: dict[str, str] = {}

    for match in TOKEN_PATTERN.finditer(summary_clean):
        tok = match.group(0)
        key = _anchor_key(tok)
        if key is None:
            continue
        if tok[0].islower() and tok == tok.lower():
            summary_lower_keys.add(key)
        elif _is_plain_capitalized_proper_noun(tok):
            summary_caps_keys.add(key)

        if _has_structural_signature(tok):
            all_anchors[key] = _prefer_display(all_anchors.get(key), tok)
        elif _is_plain_capitalized_proper_noun(tok) and not _is_sentence_initial(
            summary_clean, match.start()
        ):
            all_anchors[key] = _prefer_display(all_anchors.get(key), tok)

    summary_confirmed_caps = summary_caps_keys - summary_lower_keys

    title_anchors: dict[str, str] = {}
    for title in titles:
        title_clean = _strip_possessives(title)
        title_case = _is_title_case(title_clean)
        for match in TOKEN_PATTERN.finditer(title_clean):
            tok = match.group(0)
            key = _anchor_key(tok)
            if key is None:
                continue
            accepted = False
            if _has_structural_signature(tok):
                accepted = True
            elif _is_plain_capitalized_proper_noun(tok):
                if not title_case or key in summary_confirmed_caps:
                    accepted = True
            if accepted:
                title_anchors[key] = _prefer_display(title_anchors.get(key), tok)
                all_anchors[key] = _prefer_display(all_anchors.get(key), tok)

    corroborating_terms = _extract_corroborating_terms(all_texts)

    return AnchorProfile(
        canonical_url=canonical_url,
        cves=cves,
        referenced_urls=referenced_urls,
        title_anchors=title_anchors,
        all_anchors=all_anchors,
        corroborating_terms=corroborating_terms,
    )


def corpus_anchor_doc_counts(profiles: Iterable[AnchorProfile]) -> tuple[int, dict[str, int]]:
    """Count distinct-document occurrences of each anchor key across a 30-day corpus."""
    counts: dict[str, int] = {}
    corpus_size = 0
    for profile in profiles:
        corpus_size += 1
        for key in profile.all_anchors:
            counts[key] = counts.get(key, 0) + 1
    return corpus_size, counts


def anchor_within_frequency_bound(
    anchor_key: str,
    *,
    corpus_size: int = 0,
    anchor_doc_counts: Mapping[str, int] | None = None,
) -> bool:
    if not anchor_doc_counts:
        return True
    doc_count = anchor_doc_counts.get(anchor_key, 0)
    if doc_count > MAX_ANCHOR_DOC_COUNT:
        return False
    if corpus_size >= MIN_CORPUS_SIZE_FOR_RATIO and corpus_size > 0:
        if (doc_count / corpus_size) > MAX_ANCHOR_DOC_RATIO:
            return False
    return True


def _anchor_exclusion_terms(keys: Iterable[str], displays: Iterable[str]) -> set[str]:
    excluded: set[str] = set()
    for key in keys:
        excluded.add(key)
        excluded.add(_singularize_corroborating(key))
    for display in displays:
        low = display.lower()
        excluded.add(low)
        excluded.add(low.replace(".", ""))
        for part in re.split(r"[._-]+", low):
            if part:
                excluded.add(part)
                excluded.add(_singularize_corroborating(part))
    return excluded


def evaluate_connection(
    source: ConnectionItem,
    target: ConnectionItem,
    *,
    source_profile: AnchorProfile | None = None,
    target_profile: AnchorProfile | None = None,
    corpus_size: int = 0,
    anchor_doc_counts: Mapping[str, int] | None = None,
    window_days: int = WINDOW_DAYS,
    min_days_apart: int = MIN_DAYS_APART,
) -> ConnectionEvaluation:
    """Evaluate whether ``source`` connects strictly backward to ``target``."""
    src = source_profile or extract_profile(source)
    tgt = target_profile or extract_profile(target)

    if (
        EXCLUDE_SAME_SOURCE_URL
        and src.canonical_url is not None
        and tgt.canonical_url is not None
        and src.canonical_url == tgt.canonical_url
    ):
        return ConnectionEvaluation(connected=False, reason="same_source")

    src_dt, src_date = _item_time(source)
    tgt_dt, tgt_date = _item_time(target)
    days_apart: int | None = None

    if src_dt is not None and tgt_dt is not None:
        delta = src_dt - tgt_dt
        if delta <= timedelta(0):
            return ConnectionEvaluation(connected=False, reason="not_strictly_earlier")
        if delta > timedelta(days=window_days):
            return ConnectionEvaluation(connected=False, reason="outside_30d_window")

    if src_date is not None and tgt_date is not None:
        days_apart = (src_date - tgt_date).days
        if days_apart < min_days_apart:
            return ConnectionEvaluation(connected=False, reason="not_strictly_earlier")
        if days_apart > window_days:
            return ConnectionEvaluation(connected=False, reason="outside_30d_window")

    # 1. Shared CVE across distinct URLs.
    shared_cves = tuple(sorted(src.cves & tgt.cves))
    if shared_cves:
        return ConnectionEvaluation(
            connected=True,
            basis="same_cve",
            epistemic_label=EPISTEMIC_LABELS["same_cve"],
            days_apart=days_apart,
            shared_terms=shared_cves,
        )

    # 2. Direct source citation referencing the prior item's canonical URL.
    if tgt.canonical_url is not None and tgt.canonical_url in src.referenced_urls:
        return ConnectionEvaluation(
            connected=True,
            basis="cites_prior_source",
            epistemic_label=EPISTEMIC_LABELS["cites_prior_source"],
            days_apart=days_apart,
            shared_terms=(tgt.canonical_url,),
        )

    # 3. Bounded inferred 30-day thread via low-frequency distinctive anchors.
    raw_shared_keys = set(src.all_anchors) & set(tgt.all_anchors)
    if not raw_shared_keys:
        return ConnectionEvaluation(connected=False, reason="no_distinctive_anchor")

    bounded_keys = {
        key
        for key in raw_shared_keys
        if anchor_within_frequency_bound(
            key, corpus_size=corpus_size, anchor_doc_counts=anchor_doc_counts
        )
    }
    if not bounded_keys:
        return ConnectionEvaluation(connected=False, reason="anchor_exceeds_frequency_bound")

    in_both_titles = {
        key for key in bounded_keys if key in src.title_anchors and key in tgt.title_anchors
    }
    in_either_title = {
        key for key in bounded_keys if key in src.title_anchors or key in tgt.title_anchors
    }

    display_by_key = {
        key: _prefer_display(src.all_anchors.get(key), tgt.all_anchors[key]) for key in bounded_keys
    }
    excluded_terms = _anchor_exclusion_terms(bounded_keys, display_by_key.values())
    corroborating = tuple(
        sorted((src.corroborating_terms & tgt.corroborating_terms) - excluded_terms)
    )

    multi_anchor_ok = len(bounded_keys) >= MIN_DISTINCTIVE_ANCHORS_WITHOUT_TITLE_BOTH and bool(
        in_either_title
    )
    single_title_anchor_ok = (
        bool(in_both_titles)
        and len(corroborating) >= MIN_CORROBORATING_TERMS_FOR_SINGLE_TITLE_ANCHOR
    )

    if not (multi_anchor_ok or single_title_anchor_ok):
        return ConnectionEvaluation(connected=False, reason="insufficient_corroboration")

    ordered_keys = sorted(
        bounded_keys,
        key=lambda key: (
            0 if key in in_both_titles else (1 if key in in_either_title else 2),
            display_by_key[key].lower(),
        ),
    )
    shared_terms = tuple(display_by_key[key] for key in ordered_keys)
    return ConnectionEvaluation(
        connected=True,
        basis="inferred_30d_thread",
        epistemic_label=EPISTEMIC_LABELS["inferred_30d_thread"],
        days_apart=days_apart,
        shared_terms=shared_terms,
        corroborating_terms=corroborating,
    )
