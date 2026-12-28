"""Tests for deterministic archive enrichment and local client-side archive filtering."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "agent"))

from core.report_plan import CONTROLS  # noqa: E402

BUILDER_PATH = ROOT / "scripts" / "build_site.py"
APP_JS_PATH = ROOT / "site" / "static" / "app.js"
STYLE_CSS_PATH = ROOT / "site" / "static" / "style.css"
V5_FIXTURE = ROOT / "agent" / "tests" / "fixtures" / "report-v5-2026-10-29"


def _builder() -> dict:
    return runpy.run_path(str(BUILDER_PATH))


def test_archive_index_html_backward_compatible_with_four_tuples():
    ns = _builder()
    generated = datetime(2026, 12, 16, 15, 18, 48, tzinfo=timezone.utc)
    slug = ns["archive_slug"](generated)
    html = ns["archive_index_html"](
        [
            (
                slug,
                "GRC Intelligence Report - 2026-12-16",
                "2026-12-16T15:18:48Z",
                ns["display_timestamp"](generated),
            )
        ]
    )

    assert '<div class="brand-line">' in html
    assert '<span class="brand-kicker">GRCInsight</span>' in html
    assert 'id="themeToggle"' in html
    assert '<a href="../">Latest report</a><a href="../publication-history/">Publication history</a>' in html
    assert '<script src="../static/app.js"></script>' in html
    assert '<section class="archive-controls" aria-label="Filter archived reports">' in html
    assert 'id="archive-search"' in html
    assert 'id="archive-control"' in html
    assert '<option value="">All control areas</option>' in html
    assert 'id="archive-filter-reset"' in html
    assert 'id="archive-filter-status"' in html
    assert 'role="status"' in html
    assert 'aria-live="polite"' in html
    assert "Showing 1 of 1 archived reports." in html
    assert 'id="archive-filter-empty"' in html
    assert re.search(r'id="archive-filter-empty"[^>]*\bhidden\b', html)
    assert f'data-report-key="{slug}"' in html
    assert 'data-controls=""' in html
    assert 'data-search="' in html
    assert 'class="archive-item-controls"' not in html
    assert "Sourced Regulatory Changes" not in html


def test_archive_entry_extraction_enriches_controls_focus_sources_and_excludes_regulatory():
    ns = _builder()
    manifest = {
        "schema_version": 3,
        "report_contract_version": 6,
        "sources": [
            {
                "title": "CISA Flags Critical VMware vCenter Flaw",
                "url": "https://thehackernews.com/2026/12/vmware-vcenter.html",
            },
            {
                "title": "SEC Rulemaking Notice Should Not Appear Via Regulatory Row",
                "url": "https://sec.gov/rules/final/example",
            },
            {
                "title": 'Hostile <script>alert("x")</script> & Advisory',
                "url": "javascript:alert(1)",
            },
        ],
        "report_plan": {
            "regulatory_changes": [
                {
                    "source_id": 2,
                    "change": "Sourced Regulatory Changes exclusive row",
                    "jurisdiction": "US",
                    "evidence_excerpt": "Rulemaking excerpt.",
                }
            ],
            "control_implications": [
                {
                    "control_id": "vulnerability_management",
                    "priority": "high",
                    "source_ids": [1, 3],
                    "focus": "VMware vCenter Server",
                    "headline": "VMware vCenter added to CISA KEV catalog",
                },
                {
                    "control_id": "access_management",
                    "priority": "medium",
                    "source_ids": [1],
                    "focus": "Privileged vCenter admin accounts",
                    "headline": "",
                },
                {
                    "control_id": "unknown_fake_control",
                    "priority": "low",
                    "source_ids": [2],
                    "focus": "Should be ignored",
                },
            ],
        },
    }
    entry = ns["archive_report_entry"](
        "2026-12-16T15-18-48Z",
        "GRC Intelligence Report - 2026-12-16",
        "2026-12-16T15:18:48Z",
        "December 16, 2026 at 3:18:48 PM UTC",
        "# GRC Intelligence Report\n",
        manifest,
    )

    assert entry.controls == ("access_management", "vulnerability_management")
    for token in (
        "vmware",
        "vcenter",
        "added",
        "cisa",
        "kev",
        "catalog",
        "privileged",
        "admin",
        "accounts",
        "thehackernews.com",
        "access_management",
    ):
        assert token in entry.search_text
    assert "https://" not in entry.search_text
    assert "vmware-vcenter.html" not in entry.search_text
    tokens = entry.search_text.split()
    assert len(tokens) == len(set(tokens))
    vuln_tokens = CONTROLS["vulnerability_management"][0].lower().split()
    assert len(vuln_tokens) >= 2
    for token in vuln_tokens:
        assert token in entry.search_text
    assert "sec.gov" not in entry.search_text
    assert "rulemaking" not in entry.search_text
    assert "javascript:" not in entry.search_text
    assert "unknown_fake_control" not in entry.search_text

    html = ns["archive_index_html"]([entry])
    assert "<script>" not in html
    assert 'data-controls="access_management,vulnerability_management"' in html
    assert '<option value="access_management">Access management</option>' in html
    assert '<option value="vulnerability_management">Vulnerability management</option>' in html
    assert '<option value="monitoring">' not in html
    assert '<span class="archive-control-chip">Access management</span>' in html
    assert '<span class="archive-control-chip">Vulnerability management</span>' in html
    assert "Sourced Regulatory Changes" not in html


def test_expected_outputs_enriches_archive_deterministically_cold_and_warm(tmp_path, monkeypatch):
    ns = _builder()
    site_dir = tmp_path / "site"
    archive_dir = site_dir / "archive"
    static_dir = site_dir / "static"
    static_dir.mkdir(parents=True)
    shutil.copyfile(ROOT / "site" / "static" / "renderer.js", static_dir / "renderer.js")

    v5_md = (V5_FIXTURE / "report.md").read_text(encoding="utf-8")
    v5_manifest = (V5_FIXTURE / "evidence-manifest.json").read_text(encoding="utf-8")
    v5_slug = ns["archive_slug"](ns["parse_generated"](ns["report_fields"](v5_md)["generated"]))

    arch1 = archive_dir / v5_slug
    arch1.mkdir(parents=True)
    (arch1 / "report.md").write_text(v5_md, encoding="utf-8")
    (arch1 / "evidence-manifest.json").write_text(v5_manifest, encoding="utf-8")

    legacy_md = (
        "# GRC Intelligence Report - 2026-08-14\n"
        "**Generated:** 2026-08-14T03:10:14Z\n\n"
        "## Executive Summary\n"
        "Legacy report citing [Bleeping Advisory](https://www.bleepingcomputer.com/news/security/legacy-item/).\n\n"
        "## Source Highlights\n"
        "- [Bleeping Advisory](https://www.bleepingcomputer.com/news/security/legacy-item/)\n"
    )
    legacy_manifest = json.dumps(
        {
            "schema_version": 2,
            "sources": [
                {
                    "title": "Bleeping Advisory",
                    "url": "https://www.bleepingcomputer.com/news/security/legacy-item/",
                }
            ],
        }
    )
    arch2 = archive_dir / "2026-08-14T03-10-14Z"
    arch2.mkdir(parents=True)
    (arch2 / "report.md").write_text(legacy_md, encoding="utf-8")
    (arch2 / "evidence-manifest.json").write_text(legacy_manifest, encoding="utf-8")

    (site_dir / "index.md").write_text(v5_md, encoding="utf-8")
    (site_dir / "evidence-manifest.json").write_text(v5_manifest, encoding="utf-8")
    template = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    history = {
        "schema_version": 1,
        "max_entries": 30,
        "history_started_at": "2026-08-14T14:07:22Z",
        "schedule": {"cadence": "daily", "time_utc": "13:00"},
        "events": [],
    }
    state = {"outcome": "published"}

    globals_dict = ns["expected_outputs"].__globals__
    globals_dict["SITE_DIR"] = site_dir
    globals_dict["INDEX_MD"] = site_dir / "index.md"
    globals_dict["INDEX_HTML"] = site_dir / "index.html"
    globals_dict["EVIDENCE_MANIFEST"] = site_dir / "evidence-manifest.json"
    globals_dict["PUBLICATION_HISTORY_INDEX"] = site_dir / "publication-history" / "index.html"
    globals_dict["ARCHIVE_DIR"] = archive_dir
    globals_dict["RENDERER_JS"] = static_dir / "renderer.js"

    cache_path = tmp_path / ".cache" / "site-build-v1.json"
    monkeypatch.setenv("GRCINSIGHT_SITE_CACHE_PATH", str(cache_path))

    uncached = ns["expected_outputs"](v5_md, template, state, history, cache_path=None)
    cold = ns["expected_outputs"](v5_md, template, state, history)

    parse_calls = 0
    real_parse = globals_dict["_parse_manifest_bytes"]

    def counting_parse(manifest_state: str, raw: bytes):
        nonlocal parse_calls
        parse_calls += 1
        return real_parse(manifest_state, raw)

    globals_dict["_parse_manifest_bytes"] = counting_parse
    try:
        warm = ns["expected_outputs"](v5_md, template, state, history)
    finally:
        globals_dict["_parse_manifest_bytes"] = real_parse

    assert cold == uncached
    assert warm == uncached
    # Warm cache hit must not re-parse archived manifests (at most 1 call for current manifest).
    assert parse_calls <= 1

    archive_html = warm[archive_dir / "index.html"]
    assert f'data-report-key="{v5_slug}"' in archive_html
    assert 'data-report-key="2026-08-14T03-10-14Z"' in archive_html
    assert "Showing 2 of 2 archived reports." in archive_html
    assert "bleeping advisory" in archive_html
    assert "bleepingcomputer.com" in archive_html
    assert 'class="archive-control-chip"' in archive_html


def test_app_js_null_safe_without_report_and_filters_archive_with_url_sync():
    script = r"""
const fs = require('fs');
const vm = require('vm');

function makeElement(id, props = {}) {
  const listeners = {};
  const attrs = {};
  const classes = new Set();
  const el = {
    id,
    value: '',
    textContent: '',
    title: '',
    hidden: false,
    dataset: {},
    options: [],
    focused: false,
    classList: {
      toggle(name, force) {
        const active = force === undefined ? !classes.has(name) : Boolean(force);
        if (active) classes.add(name); else classes.delete(name);
        return active;
      },
      contains(name) { return classes.has(name); },
      add(name) { classes.add(name); },
      remove(name) { classes.delete(name); },
    },
    setAttribute(name, val) { attrs[name] = String(val); },
    getAttribute(name) { return attrs[name] ?? null; },
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    dispatch(type) { (listeners[type] || []).forEach(fn => fn({ target: el })); },
    focus() { el.focused = true; },
    ...props,
  };
  return el;
}

const source = fs.readFileSync(process.argv[1], 'utf8');

// 1. Page without #report or archive filter (like /publication-history/): themeToggle works.
{
  const store = { theme: 'dark' };
  const themeBtn = makeElement('themeToggle');
  const body = makeElement('body');
  const ctx = {
    URLSearchParams,
    window: { addEventListener() {} },
    document: {
      body,
      getElementById: id => (id === 'themeToggle' ? themeBtn : null),
      querySelector: () => null,
    },
    localStorage: {
      getItem: k => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
    },
    fetch: () => { throw new Error('unexpected fetch without #report'); },
  };
  vm.runInNewContext(source, ctx);
  if (!body.classList.contains('dark')) throw new Error('expected initial dark theme');
  if (themeBtn.textContent !== 'Light mode') throw new Error('expected Light mode label');
  themeBtn.dispatch('click');
  if (body.classList.contains('dark')) throw new Error('expected light theme after toggle');
  if (store.theme !== 'light') throw new Error('expected persisted light theme');
}

// 2. Archive page without #report: URL hydration, 0ms filtering, hash preservation, empty state, focus-safe reset, popstate/pageshow.
{
  const store = {};
  const themeBtn = makeElement('themeToggle');
  const searchInput = makeElement('archive-search');
  const controlSelect = makeElement('archive-control', {
    options: [
      { value: '' },
      { value: 'access_management' },
      { value: 'vulnerability_management' },
    ],
  });
  const resetBtn = makeElement('archive-filter-reset');
  const statusEl = makeElement('archive-filter-status');
  const emptyEl = makeElement('archive-filter-empty', { hidden: true });
  const items = [
    makeElement('li-1', {
      dataset: {
        reportKey: '2026-12-16T15-18-48Z',
        controls: 'vulnerability_management',
        search: '2026-12-16 vmware vcenter cisa kev thehackernews.com vulnerability management',
      },
    }),
    makeElement('li-2', {
      dataset: {
        reportKey: '2026-12-15T15-20-46Z',
        controls: 'access_management,vulnerability_management',
        search: '2026-12-15 entra id mfa bleepingcomputer.com access management vulnerability management',
      },
    }),
    makeElement('li-3', {
      dataset: {
        reportKey: '2026-08-14T03-10-14Z',
        controls: '',
        search: '2026-08-14 legacy report bleepingcomputer.com',
      },
    }),
  ];
  const archiveList = {
    querySelectorAll(sel) {
      if (sel === 'li[data-report-key]') return items;
      return [];
    },
  };
  const byId = {
    themeToggle: themeBtn,
    'archive-search': searchInput,
    'archive-control': controlSelect,
    'archive-filter-reset': resetBtn,
    'archive-filter-status': statusEl,
    'archive-filter-empty': emptyEl,
  };
  const winListeners = {};
  const location = {
    pathname: '/archive/',
    search: '?q=vmware&control=vulnerability_management',
    hash: '#sources-by-control',
  };
  const replacedUrls = [];
  const history = {
    replaceState(_state, _title, url) {
      replacedUrls.push(url);
      const parsed = new URL(url, 'https://grcinsight.example');
      location.pathname = parsed.pathname;
      location.search = parsed.search;
      location.hash = parsed.hash;
    },
  };
  const body = makeElement('body');
  const ctx = {
    URLSearchParams,
    window: {
      location,
      history,
      addEventListener(type, fn) { (winListeners[type] = winListeners[type] || []).push(fn); },
    },
    document: {
      body,
      getElementById: id => byId[id] || null,
      querySelector: sel => (sel === '.archive-list' ? archiveList : null),
    },
    localStorage: {
      getItem: k => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
    },
    fetch: () => { throw new Error('unexpected fetch on archive page'); },
  };
  vm.runInNewContext(source, ctx);

  // Initial URL hydration
  if (searchInput.value !== 'vmware') throw new Error('expected search hydrated to vmware');
  if (controlSelect.value !== 'vulnerability_management') throw new Error('expected control hydrated');
  if (items.map(i => i.hidden).join(',') !== 'false,true,true') throw new Error('expected only item 1 visible on hydrate');
  if (statusEl.textContent !== 'Showing 1 of 3 archived reports.') throw new Error(`unexpected status: ${statusEl.textContent}`);
  if (!emptyEl.hidden) throw new Error('expected empty notice hidden');

  // Keyword + control change preserves #sources-by-control
  controlSelect.value = '';
  controlSelect.dispatch('change');
  searchInput.value = 'BLEEPINGCOMPUTER 2026-12';
  searchInput.dispatch('input');
  if (items.map(i => i.hidden).join(',') !== 'true,false,true') throw new Error('expected multi-token match on item 2');
  if (statusEl.textContent !== 'Showing 1 of 3 archived reports.') throw new Error(`unexpected status after input: ${statusEl.textContent}`);
  if (location.hash !== '#sources-by-control') throw new Error('expected hash preserved');
  if (!location.search.includes('q=BLEEPINGCOMPUTER+2026-12')) throw new Error(`unexpected search sync: ${location.search}`);

  // Zero match shows empty recovery notice
  searchInput.value = 'no-match-anywhere';
  searchInput.dispatch('input');
  if (items.some(i => !i.hidden)) throw new Error('expected all items hidden on zero match');
  if (statusEl.textContent !== 'Showing 0 of 3 archived reports.') throw new Error(`unexpected zero status: ${statusEl.textContent}`);
  if (emptyEl.hidden) throw new Error('expected empty notice visible on zero match');

  // Focus-safe reset clears filters, restores all items, preserves hash, moves focus to search input
  searchInput.focused = false;
  resetBtn.dispatch('click');
  if (searchInput.value !== '' || controlSelect.value !== '') throw new Error('expected cleared inputs on reset');
  if (items.some(i => i.hidden)) throw new Error('expected all items visible on reset');
  if (!emptyEl.hidden) throw new Error('expected empty notice hidden after reset');
  if (statusEl.textContent !== 'Showing 3 of 3 archived reports.') throw new Error(`unexpected reset status: ${statusEl.textContent}`);
  if (location.search !== '') throw new Error(`expected empty query after reset, got ${location.search}`);
  if (location.hash !== '#sources-by-control') throw new Error('expected hash preserved after reset');
  if (!searchInput.focused) throw new Error('expected reset to focus #archive-search');

  // popstate hydrates valid filter and ignores unknown control value
  location.search = '?q=legacy&control=invalid_control';
  (winListeners.popstate || []).forEach(fn => fn());
  if (controlSelect.value !== '') throw new Error('expected invalid control ignored on popstate');
  if (items.map(i => i.hidden).join(',') !== 'true,true,false') throw new Error('expected legacy item visible on popstate');

  // pageshow re-hydrates
  location.search = '?control=access_management';
  (winListeners.pageshow || []).forEach(fn => fn());
  if (controlSelect.value !== 'access_management') throw new Error('expected control hydrated on pageshow');
  if (items.map(i => i.hidden).join(',') !== 'true,false,true') throw new Error('expected access_management item visible on pageshow');
}
"""
    result = subprocess.run(
        ["node", "-e", script, str(APP_JS_PATH)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_archive_filter_styles_and_mobile_layout_contract():
    css = STYLE_CSS_PATH.read_text(encoding="utf-8")
    for token in (
        ".archive-controls",
        ".archive-controls-grid",
        ".archive-reset",
        ".archive-filter-status",
        ".archive-filter-empty",
        ".archive-item-controls",
        ".archive-control-chip",
        "input:focus-visible",
    ):
        assert token in css, f"missing CSS contract: {token}"


def test_committed_archive_index_exposes_enriched_controls_and_chrome():
    archive_html = (ROOT / "site" / "archive" / "index.html").read_text(encoding="utf-8")
    assert '<section class="archive-controls" aria-label="Filter archived reports">' in archive_html
    assert 'id="themeToggle"' in archive_html
    assert '<script src="../static/app.js"></script>' in archive_html
    assert "Sourced Regulatory Changes" not in archive_html

    item_keys = re.findall(r'<li data-report-key="([^"]+)"', archive_html)
    assert len(item_keys) > 100
    assert f"Showing {len(item_keys)} of {len(item_keys)} archived reports." in archive_html
    present_controls = {
        cid
        for attr in re.findall(r'data-controls="([^"]+)"', archive_html)
        for cid in attr.split(",")
        if cid
    }
    assert present_controls
    for control_id in sorted(present_controls):
        label = CONTROLS[control_id][0]
        assert f'<option value="{control_id}">{label}</option>' in archive_html
    option_values = [
        value for value in re.findall(r'<option value="([^"]+)">', archive_html) if value
    ]
    assert set(option_values) == present_controls

