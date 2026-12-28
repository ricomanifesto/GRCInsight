"""Validate report Markdown and its citations against the retained evidence."""

import json
import re
from urllib.parse import quote, urlparse

from core.report_evidence import REPORT_CONTRACT_VERSION, validate_regulatory_evidence
from core.report_plan import (
    ReportPlan,
    finding_evidence_context,
    load_report_plan,
    validate_rendered_report,
)
from core.reporting_identity import (
    ReportingIdentityError,
    legacy_sentrydigest_item_url as build_legacy_sentrydigest_item_url,
    normalize_reporting_url,
    reporting_fragment as build_reporting_fragment,
    sentrydigest_issue_url as build_sentrydigest_issue_url,
    sentrydigest_item_url as build_sentrydigest_item_url,
)

SUPERSCRIPT_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
# Generated identifier leaks have long lowercase prefixes joined to a title-case
# noun (for example, customerCredential or criticalCommerce). Requiring five
# lowercase characters avoids flagging established mixed-case brands such as
# ownCloud, openSUSE, and macOS. Exact evidence titles are excluded below.
SUSPICIOUS_CAMEL_CASE = re.compile(r"\b[a-z]{5,}[A-Z][a-z]{2,}\b")
DANGLING_SOURCE_REFERENCE_PATTERN = re.compile(
    r"\bSources?\s+#?\s*\d+(?:\s*(?:,|and|-)\s*#?\s*\d+)*\b",
    re.IGNORECASE,
)


def fail(message: str) -> None:
    raise SystemExit(f"site report check failed: {message}")


def report_metadata(markdown: str) -> dict[str, str]:
    metadata: dict[str, str] = {}
    for line in markdown.splitlines():
        if line.startswith("## "):
            break
        match = re.match(r"^\*\*([^*]+?):\*\*\s*(.+?)\s*$", line)
        if match is None:
            match = re.match(r"^\*\*([^*]+?):\s*(.+?)\*\*\s*$", line)
        if match:
            metadata[match.group(1).strip().lower()] = match.group(2).strip()
    if "total articles analyzed" in metadata and "articles analyzed" not in metadata:
        metadata["articles analyzed"] = metadata["total articles analyzed"]
    return metadata


_LINK_SYNTAX = re.compile(r"[\\\[\]()]")


def _closing_index(text: str, start: int, opener: str, closer: str) -> int:
    """Index of the closer that balances an already-open opener, or -1.

    Only brackets, parentheses and backslashes affect the scan, so jump between
    them instead of visiting every character. A backslash escapes whatever
    character follows it.
    """
    depth = 1
    escaped_index = -1
    for match in _LINK_SYNTAX.finditer(text, start):
        index = match.start()
        if index == escaped_index:
            continue
        character = match.group()
        if character == "\\":
            escaped_index = index + 1
        elif character == opener:
            depth += 1
        elif character == closer:
            depth -= 1
            if depth == 0:
                return index
    return -1


def markdown_links(markdown: str) -> list[tuple[int, int, str, str]]:
    links: list[tuple[int, int, str, str]] = []
    cursor = 0
    while cursor < len(markdown):
        label_start = markdown.find("[", cursor)
        if label_start < 0:
            break
        label_end = _closing_index(markdown, label_start + 1, "[", "]")
        if label_end < 0:
            break
        if label_end + 1 >= len(markdown) or markdown[label_end + 1] != "(":
            cursor = label_start + 1
            continue
        destination_marker = label_end
        destination_end = _closing_index(markdown, destination_marker + 2, "(", ")")
        if destination_end < 0:
            cursor = destination_marker + 2
            continue
        links.append(
            (
                label_start,
                destination_end + 1,
                markdown[label_start + 1 : destination_marker],
                markdown[destination_marker + 2 : destination_end],
            )
        )
        cursor = destination_end + 1
    return links


def prose_without_destinations(markdown: str) -> str:
    prose = re.sub(r"^```[\s\S]*?^```", "", markdown, flags=re.MULTILINE)
    prose = re.sub(r"`[^`]*`", "", prose)
    links = markdown_links(prose)
    for start, end, _label, _destination in reversed(links):
        prose = prose[:start] + " " + prose[end:]
    prose = re.sub(r"https?://\S+", "", prose)
    return prose


def stored_report_plan(
    manifest: dict | None,
) -> tuple[ReportPlan | None, ValueError | None]:
    """Validate a manifest's retained plan once, keeping the refusal for later."""
    manifest = manifest or {}
    try:
        plan = load_report_plan(
            manifest.get("report_plan"),
            manifest.get("sources", []),
            contract_version=manifest.get("report_contract_version", 1),
        )
    except ValueError as error:
        return None, error
    return plan, None


def find_reader_surface_defect(
    markdown: str, *, manifest: dict | None = None
) -> str | None:
    prose = prose_without_destinations(markdown)
    if re.search(rf"[{SUPERSCRIPT_DIGITS}]", prose):
        return "unresolved superscript citation marker"

    bare_reference = re.search(r"(?<!!)\[([^\]]+)\](?!\()", prose)
    if bare_reference:
        return f"unresolved bracketed reference [{bare_reference.group(1)}]"

    # Finding headings and significance share their rendered evidence line.
    # Recompute context from the exact plan/body, including for archived reports.
    sources = (manifest or {}).get("sources", [])
    body_start = markdown.find("\n## ")
    plan = (
        stored_report_plan(manifest)[0]
        if (manifest or {}).get("report_contract_version", 1)
        in {6, REPORT_CONTRACT_VERSION}
        else None
    )
    context = finding_evidence_context(
        markdown[body_start + 1 :] if body_start >= 0 else "",
        plan,
        sources,
        include_digest=True,
    )
    body_offset = markdown[: body_start + 1].count("\n") if body_start >= 0 else 0
    # Exact v6/v7 rendering verifies every Source evidence line against retained
    # article text. Preserve its spelling (for example watchTowr), but keep
    # generated prose and metadata subject to the identifier-leak heuristic.
    verified_quote_lines = set()
    in_findings = False
    if context:
        for index, line in enumerate(markdown.splitlines()):
            if index < body_offset:
                continue
            if line.startswith("## "):
                in_findings = line == "## Evidence and Decisions"
            elif in_findings and line.startswith("**Source evidence:** "):
                verified_quote_lines.add(index)
    camel_case_prose = prose_without_destinations(
        "\n".join(
            line
            for index, line in enumerate(markdown.splitlines())
            if index not in verified_quote_lines
        )
    )
    camel_case = SUSPICIOUS_CAMEL_CASE.search(camel_case_prose)
    if camel_case:
        return f"suspicious camelCase token {camel_case.group(0)}"

    dangling_source = DANGLING_SOURCE_REFERENCE_PATTERN.search(prose)
    if dangling_source:
        return f"unresolved source reference {dangling_source.group(0)}"

    if re.search(r"(?m)^\s*(?:-{3,}|_{3,}|\*{3,})\s*$", markdown):
        return "standalone section separator"

    for line_number, line in enumerate(markdown.splitlines()):
        normalized = line.replace("‑", "-").replace("–", "-").replace("—", "-")
        cited_cves = {
            match.group(0).upper()
            for match in re.finditer(r"\bCVE-\d{4}-\d{4,}\b", normalized, re.IGNORECASE)
        }
        if cited_cves:
            if not any(
                has_http_scheme(destination)
                for _, _, _, destination in markdown_links(normalized)
            ):
                supported_cves = set().union(
                    *(
                        {
                            str(cve).upper()
                            for cve in sources[source_id - 1].get("cves", [])
                        }
                        for source_id in context.get(line_number - body_offset, [])
                    )
                )
                if not cited_cves.issubset(supported_cves):
                    return "CVE claim without an inline source link"

    source_section = re.search(
        r"(?ms)^##\s+Source Highlights\s*$([\s\S]*?)(?=^##\s+|\Z)", markdown
    )
    if source_section is None:
        return "missing Source Highlights section"
    if not any(
        has_http_scheme(destination)
        for _, _, _, destination in markdown_links(source_section.group(1))
    ):
        return "Source Highlights section has no linked evidence"
    return None


def canonical_http_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        fail(f"invalid evidence URL: {url}")
    return quote(url, safe=":/?#[]@!$&*+,;=%")


def canonical_public_url(value: str, field: str) -> str:
    try:
        return normalize_reporting_url(value)
    except ReportingIdentityError as error:
        fail(f"{field}: {error}")


def sentrydigest_issue_url(feed_home_url: str, issue_date: str) -> str:
    try:
        return build_sentrydigest_issue_url(feed_home_url, issue_date)
    except ReportingIdentityError as error:
        fail(f"evidence manifest digest issue date: {error}")


def reporting_fragment(article_url: str) -> str:
    try:
        return build_reporting_fragment(article_url)
    except ReportingIdentityError as error:
        fail(f"evidence manifest source URL: {error}")


def sentrydigest_item_url(feed_home_url: str, issue_date: str, article_url: str) -> str:
    try:
        return build_sentrydigest_item_url(feed_home_url, issue_date, article_url)
    except ReportingIdentityError as error:
        fail(f"evidence manifest source URL: {error}")


def legacy_sentrydigest_item_url(feed_home_url: str, article_url: str) -> str:
    try:
        return build_legacy_sentrydigest_item_url(feed_home_url, article_url)
    except ReportingIdentityError as error:
        fail(f"evidence manifest source URL: {error}")


def usable_model_identity(value: object, field: str) -> str:
    identity = str(value or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{1,255}", identity):
        fail(f"{field} is not a usable provider model identity")
    return identity


def has_http_scheme(value: str) -> bool:
    return urlparse(value).scheme.lower() in {"http", "https"}


def markdown_inline_text(value: str) -> str:
    """Decode the escapes used to serialize a Markdown link label."""
    return re.sub(r"\\([\\[\]()|])", r"\1", value)


def parse_manifest_schema_version(manifest: dict) -> int:
    if "schema_version" not in manifest:
        return 1
    raw = manifest["schema_version"]
    if type(raw) is not int or raw not in {1, 2, 3}:
        fail("evidence-manifest.json has an unsupported schema version")
    return raw


def validate_evidence_manifest(
    markdown: str,
    metadata: dict[str, str],
    manifest_text: str,
    *,
    require_current_schema: bool = False,
    require_current_contract: bool = False,
) -> dict:
    try:
        manifest = json.loads(manifest_text)
    except json.JSONDecodeError as error:
        fail(f"evidence-manifest.json is invalid JSON: {error}")
    if not isinstance(manifest, dict):
        fail("evidence-manifest.json must be an object")
    schema_version = parse_manifest_schema_version(manifest)
    if require_current_schema and schema_version != 3:
        fail("current evidence manifest must include dated digest issue provenance")
    if manifest.get("generated_at") != metadata["generated"]:
        fail("evidence manifest timestamp does not match report provenance")

    source_links = markdown_links(metadata["source"])
    if len(source_links) != 1 or canonical_http_url(
        str(manifest.get("feed_url", ""))
    ) != canonical_http_url(markdown_inline_text(source_links[0][3])):
        fail("evidence manifest feed URL does not match report provenance")

    feed_home_url = ""
    digest_issue_date = ""
    digest_issue_url = ""
    if schema_version >= 2:
        feed_home_url = canonical_public_url(
            str(manifest.get("feed_home_url", "")),
            "evidence manifest feed home URL",
        )
        requested_model = usable_model_identity(
            manifest.get("requested_model"), "evidence manifest requested model"
        )
        resolved_model = usable_model_identity(
            manifest.get("resolved_model"), "evidence manifest resolved model"
        )
        if requested_model != metadata.get("requested route"):
            fail("evidence manifest requested model does not match report provenance")
        if resolved_model != metadata.get("authoring model"):
            fail("evidence manifest resolved model does not match report provenance")
        if resolved_model in {"openrouter/free", "openrouter/auto"}:
            fail("evidence manifest resolved model is still a routing alias")
    if schema_version == 3:
        digest_issue_date = str(manifest.get("digest_issue_date") or "").strip()
        digest_issue_url = canonical_http_url(
            str(manifest.get("digest_issue_url") or "")
        )
        expected_issue_url = sentrydigest_issue_url(feed_home_url, digest_issue_date)
        if digest_issue_url != expected_issue_url:
            fail("evidence manifest digest issue URL does not match its issue date")
        source_issue_links = markdown_links(metadata.get("source issue", ""))
        if len(source_issue_links) != 1 or canonical_http_url(
            markdown_inline_text(source_issue_links[0][3])
        ) != canonical_http_url(digest_issue_url):
            fail("report source issue does not match the evidence manifest")

    raw_sources = manifest.get("sources")
    if not isinstance(raw_sources, list) or not raw_sources:
        fail("evidence manifest must contain source articles")
    source_pairs: set[tuple[str, str]] = set()
    source_urls: set[str] = set()
    source_cves: dict[str, set[str]] = {}
    for index, source in enumerate(raw_sources):
        if not isinstance(source, dict):
            fail(f"evidence manifest source {index} must be an object")
        title = source.get("title")
        url = source.get("url")
        if not isinstance(title, str) or not title.strip():
            fail(f"evidence manifest source {index} has no title")
        if not isinstance(url, str) or not has_http_scheme(url):
            fail(f"evidence manifest source {index} has no HTTP URL")
        reporting_url = url
        url = canonical_http_url(url)
        if schema_version >= 2:
            digest_url = source.get("digest_url")
            if not isinstance(digest_url, str) or not has_http_scheme(digest_url):
                fail(f"evidence manifest source {index} has no SentryDigest item URL")
            expected_digest_url = canonical_http_url(
                sentrydigest_item_url(feed_home_url, digest_issue_date, reporting_url)
                if schema_version == 3
                else legacy_sentrydigest_item_url(feed_home_url, url)
            )
            if canonical_http_url(digest_url) != expected_digest_url:
                fail(
                    f"evidence manifest source {index} has an invalid "
                    "SentryDigest item URL"
                )
        raw_cves = source.get("cves", [])
        if not isinstance(raw_cves, list):
            fail(f"evidence manifest source {index} CVEs must be a list")
        cves: set[str] = set()
        for cve in raw_cves:
            if not isinstance(cve, str) or not re.fullmatch(
                r"CVE-\d{4}-\d{4,}", cve, re.IGNORECASE
            ):
                fail(f"evidence manifest source {index} has an invalid CVE")
            cves.add(cve.upper())
        if url in source_urls and manifest.get("report_contract_version", 1) not in {
            3,
            4,
            5,
            6,
            REPORT_CONTRACT_VERSION,
        }:
            fail(f"evidence manifest repeats source URL: {url}")
        source_urls.add(url)
        source_cves.setdefault(url, set()).update(cves)
        source_pairs.add((title, url))

    body_start = markdown.find("\n## ")
    body = markdown[body_start + 1 :] if body_start >= 0 else ""
    body_links = [
        (
            markdown_inline_text(label),
            canonical_http_url(markdown_inline_text(destination)),
        )
        for _, _, label, destination in markdown_links(body)
        if has_http_scheme(destination)
        and markdown_inline_text(label) != "View in SentryDigest"
    ]
    if not body_links:
        fail("report body has no evidence links")
    unknown_pairs = sorted(set(body_links) - source_pairs)
    if unknown_pairs:
        label, url = unknown_pairs[0]
        fail("report links evidence absent from source manifest: " f"{label} ({url})")

    plan, plan_error = stored_report_plan(manifest)
    finding_context = finding_evidence_context(
        body, plan, raw_sources, include_digest=True
    )
    for line_number, line in enumerate(body.splitlines()):
        normalized_line = line.replace("‑", "-").replace("–", "-").replace("—", "-")
        cited_cves = {
            match.group(0).upper()
            for match in re.finditer(
                r"\bCVE-\d{4}-\d{4,}\b", normalized_line, re.IGNORECASE
            )
        }
        if not cited_cves:
            continue
        linked_urls = {
            canonical_http_url(markdown_inline_text(destination))
            for _, _, _, destination in markdown_links(line)
            if has_http_scheme(destination)
        }
        supported_cves = set().union(
            *(source_cves.get(url, set()) for url in linked_urls),
            *(
                {str(cve).upper() for cve in raw_sources[source_id - 1].get("cves", [])}
                for source_id in finding_context.get(line_number, [])
            ),
        )
        unsupported = sorted(cited_cves - supported_cves)
        if unsupported:
            fail(f"report cites {unsupported[0]} without a linked source containing it")

    source_section = re.search(
        r"(?ms)^##\s+Source Highlights\s*$([\s\S]*?)(?=^##\s+|\Z)", body
    )
    if source_section is None:
        fail("report has no Source Highlights section")
    highlighted_pairs = {
        (
            markdown_inline_text(label),
            canonical_http_url(markdown_inline_text(destination)),
        )
        for _, _, label, destination in markdown_links(source_section.group(1))
        if markdown_inline_text(label) != "View in SentryDigest"
    }
    if not highlighted_pairs or not highlighted_pairs.issubset(source_pairs):
        fail("Source Highlights must use exact source title and URL pairs")
    if schema_version >= 2:
        expected_digest_urls = {
            canonical_http_url(str(source["digest_url"]))
            for source in raw_sources
            if (str(source["title"]), canonical_http_url(str(source["url"])))
            in highlighted_pairs
        }
        digest_urls = {
            canonical_http_url(markdown_inline_text(destination))
            for _, _, label, destination in markdown_links(source_section.group(1))
            if markdown_inline_text(label) == "View in SentryDigest"
        }
        if not digest_urls or digest_urls != expected_digest_urls:
            fail("Source Highlights must link each highlighted SentryDigest item")
    contract_version = manifest.get("report_contract_version", 1)
    if type(contract_version) is not int or contract_version not in {
        1,
        3,
        4,
        5,
        6,
        REPORT_CONTRACT_VERSION,
    }:
        fail("unsupported report evidence contract version")
    if require_current_contract and contract_version != REPORT_CONTRACT_VERSION:
        fail("new publication requires the current report contract")
    if "## Sourced Regulatory Changes" in body and contract_version not in {
        3,
        4,
        5,
        6,
        REPORT_CONTRACT_VERSION,
    }:
        fail("structured reports require the current report contract and retained plan")
    if contract_version in {3, 4, 5, 6, REPORT_CONTRACT_VERSION}:
        try:
            validate_regulatory_evidence(
                body, raw_sources, contract_version=contract_version
            )
            if plan is None:
                raise plan_error or ValueError("report plan is unavailable")
            validate_rendered_report(body, plan, raw_sources, include_digest=True)
        except ValueError as error:
            fail(str(error))
    return manifest
