"""Source eligibility: feed records that are promotions, not reporting.

SentryDigest tags virtual-event promotions with a bracketed ``[Virtual Event]``
marker. A tagged record is excluded before enrichment and analysis. Ordinary
reporting about events, without the marker, is kept.
"""

from collections.abc import Mapping
from html import unescape
from html.parser import HTMLParser
import re

_MARKER = re.compile(r"\[\s*virtual\s+event\s*\]", re.IGNORECASE)
_MARKDOWN_ESCAPE = re.compile(r"\\([\\\[\]])")
_NEWLINE_ESCAPE = re.compile(r"\\\r?\n")
_EMPHASIS_CHARS = re.compile(r"[*_`]+")
_MIN_MARKER_LEN = len("[virtual event]")
_ORDERED_MARKER_CHARS = "[virtualevent]"


def _has_ordered_marker_subsequence(text: str) -> bool:
    """Sound necessary condition when HTML entities are absent."""
    lower = text.lower().replace("\u0131", "i")
    pos = -1
    for char in _ORDERED_MARKER_CHARS:
        pos = lower.find(char, pos + 1)
        if pos == -1:
            return False
    return True


def _strip_markdown_and_match(text: str) -> bool:
    text = _NEWLINE_ESCAPE.sub("\n", text)
    while True:
        decoded = _MARKDOWN_ESCAPE.sub(r"\1", text)
        if decoded == text:
            break
        text = decoded
    # Ignore inline emphasis and code markers around the label.
    return _MARKER.search(_EMPHASIS_CHARS.sub("", text)) is not None


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"br", "p", "div", "li", "tr", "td", "h1", "h2", "h3"}:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        self.handle_starttag(tag, [])


def contains_virtual_event(value: object) -> bool:
    """Recognize the bracketed promotion marker without changing source content."""
    if isinstance(value, Mapping):
        return any(contains_virtual_event(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(contains_virtual_event(item) for item in value)
    if not isinstance(value, str):
        return False
    if len(value) < _MIN_MARKER_LEN:
        return False
    has_entity = "&" in value
    if not has_entity:
        if "[" not in value or "]" not in value:
            return False
        if not _has_ordered_marker_subsequence(value):
            return False
        if "<" not in value:
            if not any(ch in value for ch in ("\\", "*", "_", "`")):
                return _MARKER.search(value) is not None
            return _strip_markdown_and_match(value)
    parser = _VisibleText()
    # Feed content may have both XML/HTML entity encoding and Markdown escapes.
    parser.feed(unescape(value))
    parser.close()
    text = unescape("".join(parser.parts))
    return _strip_markdown_and_match(text)
