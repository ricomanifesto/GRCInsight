"""One-shot feed parser. Only stdin and stdout carry feed data."""

import io
import json
import resource
import sys

import feedparser

EXIT_INVALID_FEED = 10
EXIT_MISSING_METADATA = 11
EXIT_OUTPUT_LIMIT = 12


def parse_feed(raw: bytes, max_entries: int) -> dict:
    # Passing a stream prevents the parser from treating text as a URL or file.
    feed = feedparser.parse(io.BytesIO(raw))
    if feed.bozo and not feed.entries:
        raise ValueError("Invalid feed")
    if not feed.entries and not any(
        str(feed.feed.get(field, "")).strip()
        for field in ("title", "link", "subtitle", "updated", "id")
    ):
        raise ValueError("Missing feed metadata")
    entries = []
    for entry in feed.entries[:max_entries]:
        content = entry.get("content")
        entries.append(
            {
                "title": entry.get("title", ""),
                "link": entry.get("link", ""),
                "description": entry.get("description", ""),
                "published": entry.get("published", ""),
                "source": entry.get("source", {}).get("title", "Unknown Source"),
                "content": content[0].value if content else entry.get("summary", ""),
            }
        )
    return {
        "title": feed.feed.get("title", "Unknown Feed"),
        "description": feed.feed.get("description", ""),
        "link": feed.feed.get("link", ""),
        "last_updated": feed.feed.get("updated", ""),
        "entry_count": len(entries),
        "entries": entries,
    }


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    if sys.platform.startswith("linux"):
        limit = 256 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    try:
        parsed = parse_feed(sys.stdin.buffer.read(), int(sys.argv[1]))
    except ValueError as error:
        message = str(error)
        if message == "Invalid feed":
            raise SystemExit(EXIT_INVALID_FEED) from None
        if message == "Missing feed metadata":
            raise SystemExit(EXIT_MISSING_METADATA) from None
        raise
    encoded = json.dumps(parsed, ensure_ascii=False)
    if len(encoded.encode()) > 8 * 1024 * 1024:
        raise SystemExit(EXIT_OUTPUT_LIMIT)
    print(encoded)
