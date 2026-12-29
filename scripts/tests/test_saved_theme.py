"""The saved theme applies before any page content can show."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[2] / "site"


@pytest.mark.parametrize(
    "page", ["index.html", "archive/index.html", "publication-history/index.html"]
)
def test_saved_theme_applies_before_the_page_content_arrives(page):
    html = (SITE / page).read_text(encoding="utf-8")
    # What a browser has parsed when the header, the first visible content, arrives.
    before_header = html[html.index("<body>") : html.index("<header")]
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", before_header, re.DOTALL)
    program = f"""
      const dark = (saved) => {{
        const classes = new Set();
        const document = {{ body: {{ classList: {{
          toggle: (name, on) => on ? classes.add(name) : classes.delete(name),
        }} }} }};
        const localStorage = {{ getItem: (key) => key === 'theme' ? saved : null }};
        for (const script of {json.dumps(scripts)}) {{
          new Function('document', 'localStorage', script)(document, localStorage);
        }}
        return classes.has('dark');
      }};
      console.log(JSON.stringify([dark('dark'), dark('light'), dark(null)]));
    """
    result = subprocess.run(
        ["node", "-e", program], capture_output=True, text=True, check=True, timeout=30
    )
    assert json.loads(result.stdout) == [True, False, False]
