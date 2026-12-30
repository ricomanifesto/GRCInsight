"""Theme preference and theme-color metadata apply before visible page content arrives."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

import pytest

SITE = Path(__file__).resolve().parents[2] / "site"
APP_JS = SITE / "static" / "app.js"


def _latest_archive_detail_page() -> str:
    archive_dir = SITE / "archive"
    snapshots = sorted(
        path.name
        for path in archive_dir.iterdir()
        if path.is_dir() and (path / "index.html").is_file()
    )
    assert snapshots, "expected at least one built archive detail page"
    return f"archive/{snapshots[-1]}/index.html"


@pytest.mark.parametrize(
    "page",
    [
        "index.html",
        "archive/index.html",
        "publication-history/index.html",
        _latest_archive_detail_page(),
    ],
)
def test_saved_theme_applies_before_the_page_content_arrives(page):
    html = (SITE / page).read_text(encoding="utf-8")
    head = html[: html.index("</head>")]
    assert '<meta name="color-scheme" content="light dark">' in head
    assert '<meta name="theme-color" content="#f7f3ea">' in head
    assert "#31513e" not in head

    # What a browser has parsed when the header, the first visible content, arrives.
    before_header = html[html.index("<body>") : html.index("<header")]
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", before_header, re.DOTALL)
    assert scripts, f"{page} is missing its pre-header saved-theme script"

    program = f"""
      const runCase = ({{ saved, prefersDark, throwStorage = false }}) => {{
        const classes = new Set();
        let themeColor = '#f7f3ea';
        const meta = {{
          setAttribute: (name, value) => {{
            if (name === 'content') themeColor = String(value);
          }},
        }};
        const document = {{
          body: {{
            classList: {{
              toggle: (name, on) => on ? classes.add(name) : classes.delete(name),
            }},
          }},
          querySelector: (selector) => selector === 'meta[name="theme-color"]' ? meta : null,
        }};
        const localStorage = {{
          getItem: (key) => {{
            if (throwStorage) throw new Error('storage blocked');
            return key === 'theme' ? saved : null;
          }},
        }};
        const window = {{
          matchMedia: (query) => ({{
            matches: query === '(prefers-color-scheme: dark)' ? Boolean(prefersDark) : false,
          }}),
        }};
        for (const script of {json.dumps(scripts)}) {{
          new Function('window', 'document', 'localStorage', script)(window, document, localStorage);
        }}
        return {{ dark: classes.has('dark'), themeColor }};
      }};
      console.log(JSON.stringify([
        runCase({{ saved: null, prefersDark: true }}),
        runCase({{ saved: null, prefersDark: false }}),
        runCase({{ saved: 'light', prefersDark: true }}),
        runCase({{ saved: 'dark', prefersDark: false }}),
        runCase({{ saved: 'invalid', prefersDark: true }}),
        runCase({{ saved: null, prefersDark: true, throwStorage: true }}),
        runCase({{ saved: null, prefersDark: false, throwStorage: true }}),
      ]));
    """
    result = subprocess.run(
        ["node", "-e", program], capture_output=True, text=True, check=True, timeout=30
    )
    assert json.loads(result.stdout) == [
        {"dark": True, "themeColor": "#171a18"},
        {"dark": False, "themeColor": "#f7f3ea"},
        {"dark": False, "themeColor": "#f7f3ea"},
        {"dark": True, "themeColor": "#171a18"},
        {"dark": True, "themeColor": "#171a18"},
        {"dark": True, "themeColor": "#171a18"},
        {"dark": False, "themeColor": "#f7f3ea"},
    ]


def test_app_js_theme_parity_meta_sync_and_toggle_controls():
    script = r"""
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[1], 'utf8');

function runThemeScenario({ initialStored, prefersDark, throwStorage = false }) {
  const store = {};
  if (initialStored !== undefined && initialStored !== null) {
    store.theme = initialStored;
  }
  const classes = new Set();
  const attrs = {};
  const listeners = {};
  const themeBtn = {
    textContent: '',
    title: '',
    setAttribute(name, value) { attrs[name] = String(value); },
    getAttribute(name) { return name in attrs ? attrs[name] : null; },
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    click() { (listeners.click || []).forEach(fn => fn()); },
  };
  let themeColor = '#f7f3ea';
  const meta = {
    setAttribute(name, value) {
      if (name === 'content') themeColor = String(value);
    },
  };
  const body = {
    classList: {
      toggle(name, force) {
        const active = force === undefined ? !classes.has(name) : Boolean(force);
        if (active) classes.add(name); else classes.delete(name);
        return active;
      },
      contains(name) { return classes.has(name); },
    },
  };
  const ctx = {
    URLSearchParams,
    window: {
      addEventListener() {},
      matchMedia: query => ({
        matches: query === '(prefers-color-scheme: dark)' ? Boolean(prefersDark) : false,
      }),
    },
    document: {
      body,
      getElementById: id => (id === 'themeToggle' ? themeBtn : null),
      querySelector: sel => (sel === 'meta[name="theme-color"]' ? meta : null),
    },
    localStorage: {
      getItem(key) {
        if (throwStorage) throw new Error('storage blocked');
        return key in store ? store[key] : null;
      },
      setItem(key, value) {
        if (throwStorage) throw new Error('storage blocked');
        store[key] = String(value);
      },
    },
    fetch: () => { throw new Error('unexpected fetch'); },
  };

  vm.runInNewContext(source, ctx);

  const snapshot = () => ({
    dark: body.classList.contains('dark'),
    themeColor,
    text: themeBtn.textContent,
    ariaLabel: themeBtn.getAttribute('aria-label'),
    title: themeBtn.title,
    stored: 'theme' in store ? store.theme : null,
  });

  const initial = snapshot();
  themeBtn.click();
  const afterFirstClick = snapshot();
  themeBtn.click();
  const afterSecondClick = snapshot();
  return { initial, afterFirstClick, afterSecondClick };
}

console.log(JSON.stringify({
  unsetOsDark: runThemeScenario({ initialStored: null, prefersDark: true }),
  unsetOsLight: runThemeScenario({ initialStored: null, prefersDark: false }),
  storedLightOsDark: runThemeScenario({ initialStored: 'light', prefersDark: true }),
  storedDarkOsLight: runThemeScenario({ initialStored: 'dark', prefersDark: false }),
  invalidOsDark: runThemeScenario({ initialStored: 'system', prefersDark: true }),
  blockedStorageOsDark: runThemeScenario({ initialStored: null, prefersDark: true, throwStorage: true }),
}));
"""
    result = subprocess.run(
        ["node", "-e", script, str(APP_JS)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    outcomes = json.loads(result.stdout)

    dark_state = {
        "dark": True,
        "themeColor": "#171a18",
        "text": "Light mode",
        "ariaLabel": "Switch to light theme",
        "title": "Switch to light theme",
    }
    light_state = {
        "dark": False,
        "themeColor": "#f7f3ea",
        "text": "Dark mode",
        "ariaLabel": "Switch to dark theme",
        "title": "Switch to dark theme",
    }

    assert outcomes["unsetOsDark"]["initial"] == {**dark_state, "stored": None}
    assert outcomes["unsetOsDark"]["afterFirstClick"] == {**light_state, "stored": "light"}
    assert outcomes["unsetOsDark"]["afterSecondClick"] == {**dark_state, "stored": "dark"}

    assert outcomes["unsetOsLight"]["initial"] == {**light_state, "stored": None}
    assert outcomes["unsetOsLight"]["afterFirstClick"] == {**dark_state, "stored": "dark"}

    assert outcomes["storedLightOsDark"]["initial"] == {**light_state, "stored": "light"}
    assert outcomes["storedLightOsDark"]["afterFirstClick"] == {**dark_state, "stored": "dark"}

    assert outcomes["storedDarkOsLight"]["initial"] == {**dark_state, "stored": "dark"}
    assert outcomes["storedDarkOsLight"]["afterFirstClick"] == {**light_state, "stored": "light"}

    assert outcomes["invalidOsDark"]["initial"] == {**dark_state, "stored": "system"}
    assert outcomes["invalidOsDark"]["afterFirstClick"] == {**light_state, "stored": "light"}

    assert outcomes["blockedStorageOsDark"]["initial"] == {**dark_state, "stored": None}
    assert outcomes["blockedStorageOsDark"]["afterFirstClick"] == {**light_state, "stored": None}
    assert outcomes["blockedStorageOsDark"]["afterSecondClick"] == {**dark_state, "stored": None}
