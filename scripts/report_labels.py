"""Detect internal distribution labels in public Markdown reports."""

import re

FORBIDDEN_METADATA_FIELDS = {"distribution approval", "prepared by"}
PRIVATE_VALUE_FIELDS = {"audience", "classification", "confidentiality", "distribution"}
REPORT_METADATA_TABLE_FIELDS = {
    "analysis period",
    "date",
    "date of issue",
    "detail",
    "field",
    "grc relevant articles",
    "grc-relevant articles",
    "report date",
    "source",
    "total articles analyzed",
}
PRIVATE_VALUE_TERMS = {
    "confidential",
    "internal",
    "non-public",
    "nonpublic",
    "private",
    "proprietary",
    "restricted",
}
AFFIRMATIVE_LABEL_VALUES = {"true", "yes"}
MARKDOWN_LABEL_PREFIX = re.compile(r"^\s*(?:>\s*|(?:\d+[\).]|[-*])\s*|#{1,6}\s*)")


def normalize_label_text(text: str) -> str:
    normalized = text.replace("–", "-").replace("—", "-")
    while True:
        stripped = MARKDOWN_LABEL_PREFIX.sub("", normalized)
        if stripped == normalized:
            break
        normalized = stripped
    normalized = normalized.strip().strip("|").strip()
    normalized = re.sub(r"[*_`]+", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized.strip(" .;:").lower()


def table_cells(line: str) -> list[str]:
    stripped = line.strip()
    if "|" not in stripped:
        return []

    return [normalize_label_text(cell) for cell in stripped.strip("|").split("|")]


def table_row_is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(
        cell == "" or re.fullmatch(r":?-{3,}:?", cell) for cell in cells
    )


def field_matches_any(
    field: str, candidates: set[str], *, allow_prefixed_field: bool = False
) -> bool:
    field = field.replace("-", " ")
    return any(
        field == candidate
        or field.startswith(f"{candidate} ")
        or (allow_prefixed_field and field.endswith(f" {candidate}"))
        for candidate in candidates
    )


def table_row_has_metadata_header(cells: list[str]) -> bool:
    return any(
        field_matches_any(cell, PRIVATE_VALUE_FIELDS, allow_prefixed_field=True)
        or field_matches_any(cell, FORBIDDEN_METADATA_FIELDS, allow_prefixed_field=True)
        for cell in cells
    )


def table_row_has_report_metadata_context(cells: list[str]) -> bool:
    normalized = {cell.replace("-", " ") for cell in cells}
    if "field" in normalized and "detail" in normalized:
        return True

    if normalized & REPORT_METADATA_TABLE_FIELDS:
        return True

    return {"date", "classification"} <= normalized or {
        "classification",
        "distribution",
    } <= normalized


def table_field_and_value(line: str) -> tuple[str, str] | None:
    stripped = line.strip()
    if "|" not in stripped:
        return None

    cells = [
        normalize_label_text(cell) for cell in stripped.strip("|").split("|") if cell
    ]
    if len(cells) < 2:
        return None

    return cells[0], cells[1]


def line_field_and_value(line: str) -> tuple[str, str] | None:
    normalized = normalize_label_text(line)
    match = re.match(r"^([a-z][a-z -]{1,40}?):\s*(.+)$", normalized)
    if not match:
        match = re.match(r"^([a-z][a-z -]{1,40}?)\s+-\s+(.+)$", normalized)
    if not match:
        return None

    return match.group(1).strip(), match.group(2).strip()


def is_private_footer_label(line: str) -> bool:
    normalized = normalize_label_text(line)
    exact_labels = {
        "internal use only",
        "internal-only",
        "for internal use only",
        "for internal-only use",
        "for internal distribution only",
        "internal distribution only",
        "this report is intended for internal use only",
        "this report is intended for internal distribution only",
    }
    footer_prefixes = (
        "internal use only",
        "internal-only",
        "for internal use only",
        "for internal-only use",
        "for internal distribution only",
        "internal distribution only",
        "this report is intended for internal use only",
        "this report is intended for internal distribution only",
    )
    return normalized in exact_labels or any(
        re.match(rf"^{re.escape(prefix)}(?:[.;:-]|\s)", normalized)
        for prefix in footer_prefixes
    )


def is_private_standalone_banner(line: str) -> bool:
    normalized = normalize_label_text(line)
    return (
        normalized == "confidential"
        or normalized
        in {"non-public", "nonpublic", "private", "proprietary", "restricted"}
        or normalized.startswith("confidential:")
        or normalized.startswith("confidential - ")
        or re.match(
            r"^(company|highly|internal|private|proprietary|sensitive|strictly)(?:\s*&\s*|\s+and\s+|\s+)confidential$",
            normalized,
        )
        is not None
        or re.match(
            r"^confidential(?:\s*&\s*|\s+and\s+)proprietary$",
            normalized,
        )
        is not None
        or re.match(
            r"^internal(?:\s*-\s*|\s+)(?:executive\s+)?distribution$", normalized
        )
        is not None
    )


def is_private_prose_footer(line: str) -> bool:
    normalized = normalize_label_text(line)
    return bool(
        re.match(r"^this report contains\b.*\b(confidential|proprietary)\b", normalized)
        or re.match(
            r"^unauthorized distribution\b.*\b(prohibited|forbidden)\b", normalized
        )
    )


def field_value_is_forbidden(field: str, value: str) -> bool:
    field = field.replace("-", " ")
    if field_matches_any(field, FORBIDDEN_METADATA_FIELDS, allow_prefixed_field=True):
        return True

    if not field_matches_any(field, PRIVATE_VALUE_FIELDS, allow_prefixed_field=True):
        return False

    value_text = value.replace("-", " ")
    value_words = set(re.findall(r"[a-z]+", value_text))
    if (
        field_matches_any(field, {"confidentiality"}, allow_prefixed_field=True)
        and value_words & AFFIRMATIVE_LABEL_VALUES
    ):
        return True

    if "non public" in value_text:
        return True

    if value_words & (PRIVATE_VALUE_TERMS - {"internal", "non-public"}):
        return True

    return "internal" in value_words and "internal control" not in value_text


def is_distribution_approval_label(line: str) -> bool:
    normalized = normalize_label_text(line)
    if not (
        normalized.startswith("distribution outside")
        or normalized.startswith("for distribution outside")
        or normalized.startswith("external distribution")
        or normalized.startswith("for external distribution")
    ):
        return False

    return bool(re.search(r"\b(requires?|required|approval|approved)\b", normalized))


def horizontal_table_forbidden_label(lines: list[str], index: int) -> str | None:
    headers = table_cells(lines[index])
    if (
        not table_row_has_metadata_header(headers)
        or not table_row_has_report_metadata_context(headers)
        or table_row_is_separator(headers)
    ):
        return None

    value_index = index + 1
    while value_index < len(lines):
        values = table_cells(lines[value_index])
        if not values:
            return None
        if table_row_is_separator(values):
            value_index += 1
            continue
        for field, value in zip(headers, values):
            if field_value_is_forbidden(field, value):
                return f"{field} metadata label"
        value_index += 1

    return None


def find_public_report_forbidden_label(markdown: str) -> str | None:
    lowered = markdown.lower()
    if "intended for internal executive use" in lowered:
        return "internal executive use note"

    lines = markdown.splitlines()
    for index, line in enumerate(lines):
        if label := horizontal_table_forbidden_label(lines, index):
            return label
        if is_private_footer_label(line):
            return "internal footer label"
        if is_private_standalone_banner(line):
            return "confidential banner"
        if is_private_prose_footer(line):
            return "confidential footer"
        if is_distribution_approval_label(line):
            return "distribution approval note"

        for parsed in (table_field_and_value(line), line_field_and_value(line)):
            if parsed is None:
                continue
            field, value = parsed
            if field_value_is_forbidden(field, value):
                return f"{field} metadata label"

    return None
