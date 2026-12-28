"""Tests for progressive client-side Review Map matrix filtering in site/static/app.js."""

from __future__ import annotations

from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
APP_JS_PATH = ROOT / "site" / "static" / "app.js"
INDEX_HTML_PATH = ROOT / "site" / "index.html"


class _ReviewMapExtractor(HTMLParser):
    """Extract rendered findings-table and coverage-table rows from site/index.html."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_findings = False
        self.in_coverage = False
        self.in_tbody = False
        self.in_tr = False
        self.in_cell = False
        self.current_row_class = ""
        self.current_cells: list[str] = []
        self.current_cell_parts: list[str] = []
        self.current_href: str | None = None
        self.findings: list[dict[str, str]] = []
        self.coverage: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        cls = attr_map.get("class") or ""
        if tag == "table":
            if "findings-table" in cls:
                self.in_findings = True
            elif "coverage-table" in cls:
                self.in_coverage = True
        elif tag == "tbody" and (self.in_findings or self.in_coverage):
            self.in_tbody = True
        elif tag == "tr" and self.in_tbody:
            self.in_tr = True
            self.current_row_class = cls
            self.current_cells = []
            self.current_href = None
        elif tag in {"td", "th"} and self.in_tr:
            self.in_cell = True
            self.current_cell_parts = []
        elif tag == "a" and self.in_cell and self.current_href is None:
            href = attr_map.get("href") or ""
            if href.startswith("#finding-"):
                self.current_href = href

    def handle_endtag(self, tag: str) -> None:
        if tag == "table":
            self.in_findings = False
            self.in_coverage = False
            self.in_tbody = False
        elif tag == "tbody":
            self.in_tbody = False
        elif tag in {"td", "th"} and self.in_cell:
            self.in_cell = False
            self.current_cells.append("".join(self.current_cell_parts).strip())
        elif tag == "tr" and self.in_tr:
            self.in_tr = False
            if self.in_findings and len(self.current_cells) >= 4:
                self.findings.append(
                    {
                        "className": self.current_row_class,
                        "href": self.current_href or "",
                        "title": self.current_cells[1],
                        "control": self.current_cells[2],
                        "priorityCell": self.current_cells[3],
                    }
                )
            elif self.in_coverage and self.current_cells:
                self.coverage.append(
                    {
                        "className": self.current_row_class,
                        "control": self.current_cells[0],
                    }
                )

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.current_cell_parts.append(data)


def test_app_js_review_map_matrix_filtering_and_focus_preservation():
    extractor = _ReviewMapExtractor()
    extractor.feed(INDEX_HTML_PATH.read_text(encoding="utf-8"))
    extractor.close()
    assert len(extractor.findings) >= 2, "expected rendered findings in site/index.html"
    assert len(extractor.coverage) >= 4, "expected rendered coverage rows in site/index.html"

    fixture_payload = json.dumps(
        {
            "findings": extractor.findings,
            "coverage": extractor.coverage,
        }
    )

    script = r"""
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync(process.argv[1], 'utf8');
const fixture = JSON.parse(process.argv[2]);

function makeNode(tag, opts = {}) {
  const listeners = {};
  const attrs = {};
  const classes = new Set((opts.className || '').split(/\s+/).filter(Boolean));
  const children = [];
  const node = {
    tagName: tag.toUpperCase(),
    id: opts.id || '',
    value: opts.value || '',
    textContent: opts.textContent || '',
    hidden: Boolean(opts.hidden),
    dataset: { ...(opts.dataset || {}) },
    style: {},
    children,
    focused: false,
    focusOptions: null,
    get firstChild() { return children[0] || null; },
    get className() { return Array.from(classes).join(' '); },
    set className(val) {
      classes.clear();
      String(val || '').split(/\s+/).filter(Boolean).forEach(c => classes.add(c));
    },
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
    appendChild(child) {
      children.push(child);
      return child;
    },
    insertBefore(child, ref) {
      const idx = ref ? children.indexOf(ref) : -1;
      if (idx >= 0) children.splice(idx, 0, child);
      else children.push(child);
      return child;
    },
    setAttribute(name, val) {
      attrs[name] = String(val);
      if (name === 'id') node.id = String(val);
      if (name === 'class') node.className = String(val);
    },
    getAttribute(name) {
      if (name === 'id' && node.id) return node.id;
      return name in attrs ? attrs[name] : null;
    },
    addEventListener(type, fn) {
      (listeners[type] = listeners[type] || []).push(fn);
    },
    dispatch(type) {
      (listeners[type] || []).forEach(fn => fn({ target: node }));
    },
    focus(options) {
      node.focused = true;
      node.focusOptions = options || null;
    },
    querySelector(sel) {
      return node.querySelectorAll(sel)[0] || null;
    },
    querySelectorAll(sel) {
      const matches = [];
      function matchOne(el, selector) {
        if (selector === '.card') return el.classList.contains('card');
        if (selector === '.card h2') return el.tagName === 'H2';
        if (selector === 'nav.review-map') return el.tagName === 'NAV' && el.classList.contains('review-map');
        if (selector === '[data-review-map-filter="true"]') return el.getAttribute('data-review-map-filter') === 'true';
        if (selector === '.findings-table') return el.tagName === 'TABLE' && el.classList.contains('findings-table');
        if (selector === '.coverage-table') return el.tagName === 'TABLE' && el.classList.contains('coverage-table');
        if (selector === 'tbody tr') return el.tagName === 'TR' && el._inTbody;
        if (selector === 'td') return el.tagName === 'TD';
        if (selector === 'th') return el.tagName === 'TH';
        if (selector === 'a[href^="#finding-"]') return el.tagName === 'A' && (el.getAttribute('href') || '').startsWith('#finding-');
        if (selector === 'option') return el.tagName === 'OPTION';
        return false;
      }
      function walk(el) {
        for (const child of el.children) {
          if (matchOne(child, sel)) matches.push(child);
          walk(child);
        }
      }
      walk(node);
      return matches;
    },
  };
  if (opts.attrs) {
    Object.entries(opts.attrs).forEach(([k, v]) => node.setAttribute(k, v));
  }
  return node;
}

function assert(cond, msg) {
  if (!cond) throw new Error(msg);
}

// 1. Hydrate the live Review Map extracted from site/index.html.
{
  const root = makeNode('div', { id: 'report', dataset: { prerendered: 'true' } });
  const card = makeNode('section', { className: 'card briefing-overview' });
  const h2 = makeNode('h2', { textContent: 'Findings at a glance' });
  const reviewMap = makeNode('nav', { className: 'review-map', attrs: { 'aria-label': 'Review map' } });
  const findingsTable = makeNode('table', { className: 'findings-table' });
  const findingsBody = makeNode('tbody');
  const findingTargets = {};

  fixture.findings.forEach((item, idx) => {
    const tr = makeNode('tr', { className: item.className });
    tr._inTbody = true;
    const tdNum = makeNode('td', { textContent: String(idx + 1).padStart(2, '0') });
    const tdFind = makeNode('td', { className: 'finding-cell' });
    const link = makeNode('a', { textContent: item.title, attrs: { href: item.href } });
    tdFind.appendChild(link);
    const tdControl = makeNode('td', { textContent: item.control });
    const tdPriority = makeNode('td', { textContent: item.priorityCell });
    const tdOwner = makeNode('td', { textContent: 'Owner' });
    [tdNum, tdFind, tdControl, tdPriority, tdOwner].forEach(c => tr.appendChild(c));
    findingsBody.appendChild(tr);

    const targetId = item.href.slice(1);
    findingTargets[targetId] = makeNode('h3', { id: targetId, attrs: { tabindex: '-1' } });
  });
  findingsTable.appendChild(findingsBody);

  const coverageTable = makeNode('table', { className: 'coverage-table' });
  const coverageBody = makeNode('tbody');
  fixture.coverage.forEach(item => {
    const tr = makeNode('tr', { className: item.className });
    tr._inTbody = true;
    tr.appendChild(makeNode('th', { textContent: item.control }));
    coverageBody.appendChild(tr);
  });
  coverageTable.appendChild(coverageBody);

  reviewMap.appendChild(findingsTable);
  reviewMap.appendChild(coverageTable);
  card.appendChild(h2);
  card.appendChild(reviewMap);
  root.appendChild(card);

  const byId = { report: root, ...findingTargets };
  const body = makeNode('body');
  const store = {};
  const ctx = {
    URLSearchParams,
    IntersectionObserver: function () {
      return { observe() {}, disconnect() {} };
    },
    window: {
      GRCInsightRenderer: { escapeHtml: s => s, renderReportDocument: () => '' },
      addEventListener() {},
    },
    document: {
      body,
      createElement: tag => {
        const el = makeNode(tag);
        const origSetAttr = el.setAttribute.bind(el);
        el.setAttribute = (name, val) => {
          origSetAttr(name, val);
          if (name === 'id') byId[String(val)] = el;
        };
        return new Proxy(el, {
          set(target, prop, val) {
            target[prop] = val;
            if (prop === 'id' && val) byId[String(val)] = target;
            return true;
          },
        });
      },
      getElementById: id => byId[id] || null,
      querySelector: sel => root.querySelector(sel),
    },
    localStorage: {
      getItem: k => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
    },
    fetch: () => { throw new Error('unexpected fetch for prerendered report'); },
  };

  vm.runInNewContext(source, ctx);

  const controls = reviewMap.querySelector('[data-review-map-filter="true"]');
  assert(controls, 'expected injected review map filter controls');
  assert(controls.getAttribute('aria-label') === 'Filter review map', 'expected accessible aria-label');
  assert(controls.classList.contains('archive-controls'), 'expected reuse of .archive-controls');

  const controlSelect = byId['review-map-control'];
  const prioritySelect = byId['review-map-priority'];
  const resetBtn = byId['review-map-reset'];
  const statusEl = byId['review-map-status'];
  const emptyEl = byId['review-map-empty'];
  assert(controlSelect && prioritySelect && resetBtn && statusEl && emptyEl, 'missing expected filter elements');
  assert(resetBtn.textContent === 'All', 'expected "All" reset button label');
  assert(resetBtn.getAttribute('aria-label') === 'Show all findings', 'expected descriptive reset aria-label');
  assert(statusEl.getAttribute('role') === 'status' && statusEl.getAttribute('aria-live') === 'polite', 'expected polite status live region');
  assert(emptyEl.getAttribute('aria-live') === null && emptyEl.getAttribute('role') === null, 'expected no duplicate aria-live region on empty notice');

  const total = fixture.findings.length;
  assert(statusEl.textContent === `Showing ${total} of ${total} findings`, `unexpected initial status: ${statusEl.textContent}`);
  assert(emptyEl.hidden === true, 'expected empty notice initially hidden');

  const findingRows = findingsTable.querySelectorAll('tbody tr');
  const coverageRows = coverageTable.querySelectorAll('tbody tr');

  // Filter by Control Area
  const targetControl = fixture.findings[0].control;
  const expectedControlMatches = fixture.findings.filter(f => f.control === targetControl).length;
  controlSelect.value = targetControl;
  controlSelect.dispatch('change');
  const visibleAfterControl = findingRows.filter(r => !r.hidden);
  assert(visibleAfterControl.length === expectedControlMatches, 'control filter mismatch');
  const hiddenAfterControl = findingRows.filter(r => r.hidden);
  assert(hiddenAfterControl.length > 0, 'expected at least one hidden row when filtering by control');
  assert(hiddenAfterControl.every(r => r.style.display === 'none'), 'hidden rows must set style.display=none for mobile CSS');
  assert(statusEl.textContent === `Showing ${expectedControlMatches} of ${total} findings`, `unexpected control status: ${statusEl.textContent}`);
  assert(resetBtn.getAttribute('data-active') === 'true', 'expected active reset indicator');
  const visibleCoverage = coverageRows.filter(r => !r.hidden);
  assert(visibleCoverage.length === 1 && visibleCoverage[0].querySelector('th').textContent === targetControl, 'expected only selected control row visible in coverage table');

  // Filter by Priority = Low -> empty state (0 matches in current report or combined mismatch)
  controlSelect.value = targetControl;
  prioritySelect.value = 'Low';
  prioritySelect.dispatch('change');
  const expectedZero = fixture.findings.filter(
    f => f.control === targetControl && f.className.includes('priority-low'),
  ).length;
  if (expectedZero === 0) {
    assert(findingRows.length > 0, 'expected non-empty findingRows');
    assert(coverageRows.length > 0, 'expected non-empty coverageRows');
    assert(findingRows.every(r => r.hidden), 'expected all rows hidden on zero match');
    assert(coverageRows.every(r => r.hidden), 'expected all coverage rows hidden on zero match');
    assert(statusEl.textContent === `Showing 0 of ${total} findings`, `unexpected zero status: ${statusEl.textContent}`);
    assert(emptyEl.hidden === false && emptyEl.style.display === '', 'expected empty notice visible');
    assert(
      emptyEl.textContent.includes('No findings in this report match the selected control and priority filter'),
      `unexpected empty notice text: ${emptyEl.textContent}`,
    );
  }

  // Click "All" reset -> restores all findings & coverage rows and focuses controlSelect
  controlSelect.focused = false;
  resetBtn.dispatch('click');
  assert(controlSelect.value === '' && prioritySelect.value === '', 'expected selects cleared on reset');
  assert(findingRows.length > 0, 'expected non-empty findingRows on reset');
  assert(coverageRows.length > 0, 'expected non-empty coverageRows on reset');
  assert(findingRows.every(r => !r.hidden && r.style.display === ''), 'expected all findings restored');
  assert(coverageRows.every(r => !r.hidden && r.style.display === ''), 'expected all coverage rows restored');
  assert(emptyEl.hidden === true, 'expected empty notice hidden after reset');
  assert(statusEl.textContent === `Showing ${total} of ${total} findings`, 'expected full count after reset');
  assert(resetBtn.getAttribute('data-active') === 'false', 'expected reset inactive');
  assert(controlSelect.focused === true, 'expected reset to move keyboard focus to control select');

  // Evidence link jump preserves keyboard focus on the target finding heading
  const firstLink = findingRows[0].querySelector('a[href^="#finding-"]');
  const firstTargetId = firstLink.getAttribute('href').slice(1);
  const firstTarget = byId[firstTargetId];
  assert(firstTarget.focused === false, 'target should not be focused before click');
  firstLink.dispatch('click');
  assert(firstTarget.focused === true, 'expected evidence link click to focus target heading');
}

// 2. Single finding edge case uses singular noun ("Showing 1 of 1 finding").
{
  const root = makeNode('div', { id: 'report', dataset: { prerendered: 'true' } });
  const card = makeNode('section', { className: 'card briefing-overview' });
  const reviewMap = makeNode('nav', { className: 'review-map' });
  const table = makeNode('table', { className: 'findings-table' });
  const tbody = makeNode('tbody');
  const tr = makeNode('tr', { className: 'priority-high' });
  tr._inTbody = true;
  [
    makeNode('td', { textContent: '01' }),
    makeNode('td', { textContent: 'Single finding' }),
    makeNode('td', { textContent: 'Access management' }),
    makeNode('td', { textContent: 'Review priority: High' }),
  ].forEach(c => tr.appendChild(c));
  tbody.appendChild(tr);
  table.appendChild(tbody);
  reviewMap.appendChild(table);
  card.appendChild(reviewMap);
  root.appendChild(card);

  const byId = { report: root };
  const body = makeNode('body');
  const ctx = {
    URLSearchParams,
    IntersectionObserver: function () { return { observe() {}, disconnect() {} }; },
    window: { GRCInsightRenderer: { escapeHtml: s => s, renderReportDocument: () => '' }, addEventListener() {} },
    document: {
      body,
      createElement: tag => {
        const el = makeNode(tag);
        return new Proxy(el, {
          set(target, prop, val) {
            target[prop] = val;
            if (prop === 'id' && val) byId[String(val)] = target;
            return true;
          },
        });
      },
      getElementById: id => byId[id] || null,
      querySelector: sel => root.querySelector(sel),
    },
    localStorage: { getItem: () => null, setItem: () => {} },
    fetch: () => { throw new Error('unexpected fetch'); },
  };
  vm.runInNewContext(source, ctx);
  assert(byId['review-map-status'].textContent === 'Showing 1 of 1 finding', 'expected singular finding count');
}
"""

    result = subprocess.run(
        ["node", "-e", script, str(APP_JS_PATH), fixture_payload],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_site_index_prerenders_review_map_controls_and_lazy_loads_renderer():
    index_html = INDEX_HTML_PATH.read_text(encoding="utf-8")
    assert 'data-review-map-filter="true"' in index_html
    assert 'id="review-map-control"' in index_html
    assert 'id="review-map-priority"' in index_html
    assert 'id="review-map-status"' in index_html
    assert '<script src="static/renderer.js">' not in index_html
    assert '<script src="static/app.js"></script>' in index_html

    # Verify hydration of pre-rendered controls inserts 0 DOM nodes and works without renderer.js,
    # while unrendered pages lazy-load static/renderer.js dynamically.
    script = r"""
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[1], 'utf8');

function makeNode(tag, opts = {}) {
  const listeners = {};
  const attrs = {};
  const classes = new Set((opts.className || '').split(/\s+/).filter(Boolean));
  const children = [];
  const node = {
    tagName: tag.toUpperCase(),
    id: opts.id || '',
    value: opts.value || '',
    textContent: opts.textContent || '',
    innerHTML: '',
    hidden: Boolean(opts.hidden),
    dataset: { ...(opts.dataset || {}) },
    style: {},
    children,
    get firstChild() { return children[0] || null; },
    get className() { return Array.from(classes).join(' '); },
    set className(val) {
      classes.clear();
      String(val || '').split(/\s+/).filter(Boolean).forEach(c => classes.add(c));
    },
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
    appendChild(child) { children.push(child); return child; },
    insertBefore() { throw new Error('unexpected DOM insertion on pre-rendered controls'); },
    setAttribute(name, val) { attrs[name] = String(val); },
    getAttribute(name) { return name in attrs ? attrs[name] : null; },
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    dispatch(type) { (listeners[type] || []).forEach(fn => fn({ target: node })); },
    querySelector(sel) { return node.querySelectorAll(sel)[0] || null; },
    querySelectorAll(sel) {
      const matches = [];
      function matchOne(el, selector) {
        if (selector === '.card') return el.classList.contains('card');
        if (selector === '.card h2') return el.tagName === 'H2';
        if (selector === 'nav.review-map') return el.tagName === 'NAV' && el.classList.contains('review-map');
        if (selector === '[data-review-map-filter="true"]') return el.getAttribute('data-review-map-filter') === 'true';
        if (selector === '.findings-table') return el.tagName === 'TABLE' && el.classList.contains('findings-table');
        if (selector === '.coverage-table') return el.tagName === 'TABLE' && el.classList.contains('coverage-table');
        if (selector === 'tbody tr') return el.tagName === 'TR' && el._inTbody;
        if (selector === 'td') return el.tagName === 'TD';
        if (selector === 'th') return el.tagName === 'TH';
        if (selector === 'a') return el.tagName === 'A';
        if (selector === 'a[href^="#finding-"]') return el.tagName === 'A' && (el.getAttribute('href') || '').startsWith('#finding-');
        return false;
      }
      function walk(el) {
        for (const child of el.children) {
          if (matchOne(child, sel)) matches.push(child);
          walk(child);
        }
      }
      walk(node);
      return matches;
    },
  };
  if (opts.attrs) Object.entries(opts.attrs).forEach(([k, v]) => node.setAttribute(k, v));
  return node;
}

function assert(cond, msg) { if (!cond) throw new Error(msg); }

// A. Pre-rendered page: 0 script loads, 0 insertBefore calls, TOC escapes headings safely without renderer.js.
{
  const root = makeNode('div', { id: 'report', dataset: { prerendered: 'true' } });
  const toc = makeNode('nav', { id: 'toc' });
  const card = makeNode('section', { className: 'card briefing-overview' });
  const h2 = makeNode('h2', { textContent: 'Findings <at> & a glance' });
  const reviewMap = makeNode('nav', { className: 'review-map' });
  const preControls = makeNode('section', {
    className: 'archive-controls',
    attrs: { 'data-review-map-filter': 'true' },
  });
  const controlSelect = makeNode('select', { id: 'review-map-control' });
  const prioritySelect = makeNode('select', { id: 'review-map-priority' });
  const resetBtn = makeNode('button', { id: 'review-map-reset' });
  const statusEl = makeNode('p', { id: 'review-map-status' });
  const emptyEl = makeNode('p', { id: 'review-map-empty', hidden: true });
  [controlSelect, prioritySelect, resetBtn, statusEl, emptyEl].forEach(c => preControls.appendChild(c));

  const table = makeNode('table', { className: 'findings-table' });
  const tbody = makeNode('tbody');
  const rows = [
    ['01', 'A', 'Access management', 'High', 'priority-high'],
    ['02', 'B', 'Access management', 'Medium', 'priority-medium'],
    ['03', 'C', 'Vulnerability management', 'High', 'priority-high'],
  ].map(([num, title, control, prio, cls]) => {
    const tr = makeNode('tr', { className: cls });
    tr._inTbody = true;
    [num, title, control, prio].forEach(text => tr.appendChild(makeNode('td', { textContent: text })));
    tbody.appendChild(tr);
    return tr;
  });
  table.appendChild(tbody);
  reviewMap.appendChild(preControls);
  reviewMap.appendChild(table);
  card.appendChild(h2);
  card.appendChild(reviewMap);
  root.appendChild(card);

  const byId = {
    report: root,
    toc,
    'review-map-control': controlSelect,
    'review-map-priority': prioritySelect,
    'review-map-reset': resetBtn,
    'review-map-status': statusEl,
    'review-map-empty': emptyEl,
  };
  let scriptsCreated = 0;
  const ctx = {
    URLSearchParams,
    IntersectionObserver: function () { return { observe() {}, disconnect() {} }; },
    window: { addEventListener() {} },
    document: {
      head: makeNode('head'),
      body: makeNode('body'),
      createElement: tag => {
        if (tag === 'script') scriptsCreated += 1;
        return makeNode(tag);
      },
      getElementById: id => byId[id] || null,
      querySelector: sel => root.querySelector(sel),
    },
    localStorage: { getItem: () => null, setItem: () => {} },
    fetch: () => { throw new Error('unexpected fetch'); },
  };

  vm.runInNewContext(source, ctx);

  assert(scriptsCreated === 0, 'prerendered page must not load static/renderer.js');
  assert(toc.innerHTML.includes('Findings &lt;at&gt; &amp; a glance'), 'TOC must escape HTML without renderer.js');
  assert(statusEl.textContent === 'Showing 3 of 3 findings', 'initial hydrated status mismatch');

  // Metamorphic subset law: filter(control && priority) <= filter(control) intersect filter(priority).
  const visibleIds = () => rows.map((r, i) => (r.hidden ? null : i)).filter(i => i !== null);
  controlSelect.value = 'Access management';
  controlSelect.dispatch('change');
  const setControl = new Set(visibleIds());

  controlSelect.value = '';
  prioritySelect.value = 'High';
  prioritySelect.dispatch('change');
  const setPriority = new Set(visibleIds());

  controlSelect.value = 'Access management';
  prioritySelect.value = 'High';
  prioritySelect.dispatch('change');
  const setBoth = visibleIds();
  assert(setBoth.length === 1 && setBoth[0] === 0, 'expected exact intersection');
  assert(setBoth.every(id => setControl.has(id) && setPriority.has(id)), 'compound filter must be a subset of individual filters');
}

// B. Fallback unrendered page (data-prerendered="false") dynamically loads static/renderer.js.
(async () => {
  const root = makeNode('div', { id: 'report', dataset: { prerendered: 'false' } });
  const head = makeNode('head');
  const loadedScripts = [];
  let renderedMarkdown = null;
  const ctx = {
    URLSearchParams,
    IntersectionObserver: function () { return { observe() {}, disconnect() {} }; },
    window: { addEventListener() {} },
    document: {
      head,
      body: makeNode('body'),
      createElement: tag => {
        const el = makeNode(tag);
        if (tag === 'script') {
          const origAppend = head.appendChild.bind(head);
          head.appendChild = child => {
            origAppend(child);
            loadedScripts.push(child.src);
            ctx.window.GRCInsightRenderer = {
              escapeHtml: s => s,
              renderReportDocument: (md) => {
                renderedMarkdown = md;
                return '<section class="card"><h2>Recovered</h2></section>';
              },
            };
            if (typeof child.onload === 'function') child.onload();
            return child;
          };
        }
        return el;
      },
      getElementById: id => (id === 'report' ? root : null),
      querySelector: sel => root.querySelector(sel),
    },
    localStorage: { getItem: () => null, setItem: () => {} },
    fetch: async () => ({ ok: true, status: 200, text: async () => '# Recovered\n' }),
  };

  vm.runInNewContext(source, ctx);
  await new Promise(resolve => setImmediate(resolve));
  assert(loadedScripts.length === 1 && loadedScripts[0] === 'static/renderer.js', 'expected lazy load of static/renderer.js');
  assert(renderedMarkdown === '# Recovered\n', 'expected fetched markdown to render via lazy renderer');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
    result = subprocess.run(
        ["node", "-e", script, str(APP_JS_PATH)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
