import re
from typing import List, Dict, Any

from core.report_catalog import CATALOG

RISK_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    category: tuple(keywords) for category, keywords in CATALOG["risk_category_keywords"].items()
}

_EXACT_RISK_KEYWORDS = frozenset(
    {
        "cisa",
        "fbi",
        "nsa",
        "ofac",
        "mfa",
        "msp",
        "mcp",
        "rce",
        "ddos",
        "saas",
        "ml-kem",
        "ml-dsa",
        "slh-dsa",
        "ca/browser forum",
    }
)


def _risk_keyword_pattern(keyword: str) -> re.Pattern[str]:
    """Compile a boundary-aware pattern so short acronyms and IDs do not match inside words."""
    escaped = r"[ \t]+".join(re.escape(part) for part in keyword.split())
    trailing = r"(?!\w)" if keyword[-1].isdigit() or keyword in _EXACT_RISK_KEYWORDS else ""
    return re.compile(rf"(?<!\w){escaped}{trailing}", re.IGNORECASE)


_RISK_CATEGORY_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    category: tuple(_risk_keyword_pattern(keyword) for keyword in keywords)
    for category, keywords in RISK_CATEGORY_KEYWORDS.items()
}


def detect_risk_categories(text: str) -> List[str]:
    """Infer coarse risk themes from article text without using an LLM."""
    return [
        category
        for category, patterns in _RISK_CATEGORY_PATTERNS.items()
        if any(pattern.search(text) for pattern in patterns)
    ]


def extract_entities(text: str) -> Dict[str, Any]:
    """
    Extract GRC-related entities from text

    Args:
        text: Input text

    Returns:
        Dictionary with extracted entities
    """
    result = {
        "regulations": extract_regulations(text),
        "frameworks": extract_frameworks(text),
        "compliance_requirements": extract_compliance_requirements(text),
        "industries": extract_industries(text),
        "regulatory_bodies": extract_regulatory_bodies(text),
    }

    return result


_REGULATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    # Common regulation patterns
    re.compile(r"SOX\s+(?:Section\s+)?(\d+)", re.IGNORECASE),
    re.compile(r"Sarbanes[-\s]?Oxley\s+(?:Section\s+)?(\d+)", re.IGNORECASE),
    re.compile(r"GDPR\s+(?:Article\s+)?(\d+)", re.IGNORECASE),
    re.compile(r"CCPA\s+(?:Section\s+)?(\d+)", re.IGNORECASE),
    re.compile(r"HIPAA\s+(?:Section\s+)?(\d+)", re.IGNORECASE),
    re.compile(r"PCI\s+DSS\s+(?:v)?(\d+\.\d+)", re.IGNORECASE),
    re.compile(r"SOC\s+(\d+)\s+Type\s+([I|II])", re.IGNORECASE),
    # General regulation pattern
    re.compile(r"([A-Z]{2,})\s+(?:Section|Article|Rule)\s+(\d+(?:\.\d+)?)", re.IGNORECASE),
)

_FRAMEWORK_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"ISO\s+27001(?::\d{4})?",
        r"ISO\s+27002(?::\d{4})?",
        r"NIST\s+(?:CSF|Cybersecurity\s+Framework)",
        r"\b(?:NIST[ \t]+)?SP[ \t]+800-\d+\b",
        r"\bCNSA[ \t]+(?:Suite[ \t]+)?2\.0\b",
        r"\bFIPS[ \t]+(?:PUB[ \t]+)?\d{3}(?:-\d+)?\b",
        r"\bML-KEM(?:-\d+)?\b",
        r"\bML-DSA(?:-\d+)?\b",
        r"\bSLH-DSA(?:-(?:SHA2|SHAKE)-\d+[sf])?\b",
        r"COBIT\s+(?:\d+(?:\.\d+)?)?",
        r"COSO\s+(?:ERM|Internal\s+Control)?",
        r"ITIL\s+(?:v?\d+)?",
        r"SOC\s+\d+\s+Type\s+[I|II]",
        r"PCI\s+DSS\s+v?\d+\.\d+",
        r"FFIEC",
        r"BASEL\s+[I|II|III]",
        r"MiFID\s+[I|II]",
    )
)

_REQUIREMENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (keyword.title(), re.compile(keyword, re.IGNORECASE))
    for keyword in (
        "audit requirement",
        "compliance obligation",
        "regulatory requirement",
        "mandatory disclosure",
        "risk assessment",
        "internal controls",
        "data protection",
        "privacy policy",
        "incident response",
        "business continuity",
        "disaster recovery",
        "access controls",
        "segregation of duties",
        "documentation requirements",
        "retention policy",
        "monitoring controls",
        "reporting requirements",
    )
)

_INDUSTRY_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"financial\s+services",
        r"banking",
        r"healthcare",
        r"pharmaceuticals",
        r"energy\s+sector",
        r"utilities",
        r"telecommunications",
        r"manufacturing",
        r"retail",
        r"technology",
        r"government",
        r"public\s+sector",
        r"education",
        r"insurance",
        r"real\s+estate",
    )
)

_REGULATORY_BODY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (body, re.compile(r"\b" + re.escape(body) + r"\b", re.IGNORECASE))
    for body in (
        "SEC",
        "PCAOB",
        "FINRA",
        "CFTC",
        "OCC",
        "FDIC",
        "Fed",
        "Federal Reserve",
        "FCA",
        "PRA",
        "ECB",
        "ESMA",
        "EBA",
        "EIOPA",
        "FDA",
        "CDC",
        "CMS",
        "HHS",
        "FTC",
        "DOJ",
        "CFPB",
        "NIST",
        "CISA",
        "DHS",
        "NSA",
        "CA/Browser Forum",
        "GDPR Authority",
        "ICO",
        "CNIL",
    )
)

_RISK_LEVEL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(high|medium|low|critical)\s+risk", re.IGNORECASE),
    re.compile(r"risk\s+(?:level|rating):\s*(high|medium|low|critical)", re.IGNORECASE),
    re.compile(r"(significant|material|immaterial)\s+(?:risk|impact)", re.IGNORECASE),
)

_GRC_KEYWORDS_LOWER: tuple[str, ...] = tuple(
    keyword.lower()
    for keyword in (
        "governance",
        "risk",
        "compliance",
        "audit",
        "regulatory",
        "framework",
        "policy",
        "control",
        "oversight",
        "accountability",
        "transparency",
        "ethics",
        "internal controls",
        "risk management",
        "compliance program",
        "regulatory compliance",
        "corporate governance",
        "board oversight",
        "risk assessment",
        "control environment",
        "monitoring",
        "reporting",
        "disclosure",
        "documentation",
        "procedures",
        "standards",
        "guidelines",
        "certification",
        "accreditation",
        "validation",
        "verification",
        "SOX",
        "GDPR",
        "HIPAA",
        "PCI",
        "ISO",
        "NIST",
        "COBIT",
        "COSO",
        "audit committee",
        "risk committee",
        "compliance officer",
        "chief risk officer",
        "chief compliance officer",
        "internal audit",
        "external audit",
        "regulatory examination",
        "supervisory review",
    )
)

_GOVERNANCE_TERMS: tuple[str, ...] = (
    "board",
    "director",
    "executive",
    "officer",
    "committee",
    "oversight",
)


def extract_regulations(text: str) -> List[str]:
    """Extract regulation references from text"""
    regulations = []

    for pattern in _REGULATION_PATTERNS:
        for match in pattern.finditer(text):
            if len(match.groups()) == 1:
                regulations.append(f"{match.group(0)}")
            elif len(match.groups()) == 2:
                regulations.append(f"{match.group(1)} {match.group(2)}")

    # Remove duplicates while preserving order
    seen = set()
    unique_regulations = []
    for item in regulations:
        if item not in seen:
            seen.add(item)
            unique_regulations.append(item)

    return unique_regulations


def extract_frameworks(text: str) -> List[str]:
    """Extract compliance framework references from text"""
    frameworks = []

    for pattern in _FRAMEWORK_PATTERNS:
        matches = pattern.findall(text)
        frameworks.extend(matches)

    # Remove duplicates while preserving order
    seen = set()
    unique_frameworks = []
    for item in frameworks:
        if item not in seen:
            seen.add(item)
            unique_frameworks.append(item)

    return unique_frameworks


def extract_compliance_requirements(text: str) -> List[str]:
    """Extract compliance requirement keywords from text"""
    requirements = []

    for label, pattern in _REQUIREMENT_PATTERNS:
        if pattern.search(text):
            requirements.append(label)

    return list(set(requirements))


def extract_industries(text: str) -> List[str]:
    """Extract industry references from text"""
    industries = []

    for pattern in _INDUSTRY_PATTERNS:
        matches = pattern.findall(text)
        industries.extend([match.title() for match in matches])

    return list(set(industries))


def extract_regulatory_bodies(text: str) -> List[str]:
    """Extract regulatory body references from text"""
    found_bodies = []

    for body, pattern in _REGULATORY_BODY_PATTERNS:
        if pattern.search(text):
            found_bodies.append(body)

    return found_bodies


def extract_risk_levels(text: str) -> List[Dict[str, Any]]:
    """Extract risk level assessments from text"""
    risks = []

    for pattern in _RISK_LEVEL_PATTERNS:
        for match in pattern.finditer(text):
            risk_level = match.group(1).lower()
            risks.append({"level": risk_level.title(), "context": match.group(0)})

    return risks


def analyze_article_grc_content(article: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze an article to identify GRC-related content

    Args:
        article: Article dictionary

    Returns:
        Dictionary with GRC analysis
    """
    result = {
        "has_grc_content": False,
        "regulations": [],
        "frameworks": [],
        "compliance_requirements": [],
        "industries": [],
        "regulatory_bodies": [],
        "risk_levels": [],
    }

    # Construct the text to analyze
    text = article.get("title", "") + "\n" + article.get("summary", "")
    if "content" in article and article["content"]:
        text += "\n" + article["content"]

    # Extract GRC entities
    entities = extract_entities(text)
    result.update(entities)

    # Extract risk levels
    result["risk_levels"] = extract_risk_levels(text)

    # Check for GRC keywords
    title_lower = article.get("title", "").lower()
    content_lower = text.lower()

    for keyword in _GRC_KEYWORDS_LOWER:
        if keyword in title_lower or keyword in content_lower:
            result["has_grc_content"] = True
            break

    # Additional checks for GRC content
    if result["regulations"] or result["frameworks"] or result["regulatory_bodies"]:
        result["has_grc_content"] = True

    if result["compliance_requirements"]:
        result["has_grc_content"] = True

    # Check for governance-related terms
    if any(term in content_lower for term in _GOVERNANCE_TERMS):
        result["has_grc_content"] = True

    return result
