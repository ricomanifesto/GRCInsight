"""Entry pages carry their styles, so text does not wait for a second download."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "agent"), str(ROOT / "scripts")]

import build_site  # noqa: E402

SITE = ROOT / "site"


class Head(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.blocking: list[str | None] = []
        self.styles: list[str] = []
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.in_style = tag == "style"
        if tag == "link" and "stylesheet" in (values.get("rel") or "").split():
            self.blocking.append(values.get("href"))

    def handle_data(self, data):
        if self.in_style:
            self.styles.append(data)
            self.in_style = False


@pytest.mark.parametrize(
    "page", ["index.html", "archive/index.html", "publication-history/index.html"]
)
def test_entry_pages_carry_the_shared_styles(page):
    head = Head()
    head.feed((SITE / page).read_text(encoding="utf-8"))
    assert head.blocking == []
    assert [style.strip() for style in head.styles] == [
        (SITE / "static/style.css").read_text(encoding="utf-8").strip()
    ]


def test_a_rebuild_replaces_old_styles_on_the_home_page(tmp_path, monkeypatch):
    template = (SITE / "index.html").read_text(encoding="utf-8")
    styles = tmp_path / "style.css"
    monkeypatch.setattr(build_site, "STYLE_CSS", styles)
    # A backslash must survive: CSS uses it to escape characters.
    styles.write_text('body::before { content: "\\2014"; }\n', encoding="utf-8")
    rebuilt = build_site.with_root_styles(template)
    assert 'content: "\\2014"' in rebuilt and "--paper" not in rebuilt
    assert build_site.with_root_styles(rebuilt) == rebuilt

    # Text that would end the style element, or a path that only works from static/.
    for unsafe in ("/* </style> */", "body { background: URL(paper.png); }", '@import "x.css";'):
        styles.write_text(unsafe, encoding="utf-8")
        with pytest.raises(SystemExit):
            build_site.with_root_styles(template)


def test_the_home_page_carries_the_styles_exactly_once():
    page = (SITE / "index.html").read_text(encoding="utf-8")
    start = page.index("<style>")
    prefetch = page.index('<link rel="prefetch" href="static/style.css"')
    end = page.index(">", prefetch) + 1
    link = '<link rel="stylesheet" href="static/style.css">'
    linked = page[:start] + link + page[end:]
    assert build_site.with_root_styles(linked) == page

    for broken in (
        page[:start] + page[end:],
        page[:prefetch] + page[end:],
        page[:start] + link + page[start:],
        page[:start] + "<style>.x{}</style>" + page[start:],
        page[:start] + '<link href="static/style.css" rel="stylesheet">' + page[end:],
    ):
        with pytest.raises(SystemExit):
            build_site.with_root_styles(broken)
