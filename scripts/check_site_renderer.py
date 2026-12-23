#!/usr/bin/env python3
"""Exercise the canonical site renderer without a browser."""

from html.parser import HTMLParser
import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
RENDERER_JS = REPO_ROOT / "site" / "static" / "renderer.js"


def fail(message: str) -> None:
    raise SystemExit(f"site renderer check failed: {message}")


class EvidenceText(HTMLParser):
    """Record the tags and literal text produced by one HTML parsing pass."""

    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.text: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)

    def handle_data(self, data):
        self.text.append(data)


def main() -> None:
    if not RENDERER_JS.exists():
        fail("missing site/static/renderer.js")

    identity_title = r"Windows C:\[Temp] and C:\(Logs) advisory"
    serialized_identity_title = (
        identity_title.replace("\\", "\\\\")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )
    serialized_identity_markdown = (
        f"[{serialized_identity_title}](https://example.com/windows)"
    )

    script = f"""
const fs = require('fs');
const vm = require('vm');
const rendererSource = fs.readFileSync({json.dumps(str(RENDERER_JS))}, 'utf8');
const context = {{ window: {{}} }};
vm.createContext(context);
vm.runInContext(rendererSource, context, {{ filename: 'renderer.js' }});
const renderer = context.window.GRCInsightRenderer;
function assert(condition, message) {{
  if (!condition) throw new Error(message);
}}

assert(renderer, 'renderer object is not exported');
assert(typeof renderer.renderMarkdown === 'function', 'renderer should expose renderMarkdown');
assert(typeof renderer.renderReportDocument === 'function', 'renderer should expose renderReportDocument');
assert(typeof renderer.parseReportDocument === 'function', 'renderer should expose parseReportDocument');
assert(typeof renderer.sanitizeMarkdownUrl === 'function', 'renderer should expose sanitizeMarkdownUrl');
assert(typeof renderer.normalizeReportMarkdown === 'function', 'renderer should expose normalizeReportMarkdown');

// URL sanitization (security oracle): allow safe schemes, block the rest.
assert(renderer.sanitizeMarkdownUrl('https://example.com/a') === 'https://example.com/a', 'https links should be allowed');
assert(renderer.sanitizeMarkdownUrl('/reports/current') === '/reports/current', 'root-relative links should be allowed');
assert(renderer.sanitizeMarkdownUrl('controls/nist') === 'controls/nist', 'relative links should be allowed');
assert(renderer.sanitizeMarkdownUrl('#summary') === '#summary', 'hash links should be allowed');
assert(renderer.sanitizeMarkdownUrl('javascript:alert(1)') === null, 'javascript links should be blocked');
assert(renderer.sanitizeMarkdownUrl('data:text/html,test') === null, 'data links should be blocked');
assert(renderer.sanitizeMarkdownUrl('https://example.com/"bad') === null, 'quote-bearing links should be blocked');
assert(renderer.renderMarkdownLink('Safe', 'https://example.com') === '<a href="https://example.com" target="_blank" rel="noopener">Safe</a>', 'safe link should render as anchor');
assert(renderer.renderMarkdownLink('Unsafe', 'javascript:alert(1)') === 'Unsafe', 'unsafe link should render as text');

// Reject browser-ignored controls and ambiguous network destinations as policy.
// These inert fixtures never navigate or execute any rendered output.
for (const code of [...Array(32).keys(), 127]) {{
  const control = String.fromCharCode(code);
  for (const destination of [control + 'https://example.test/safe', 'docs/' + control + 'safe']) {{
    assert(renderer.sanitizeMarkdownUrl(destination) === null, 'control-bearing destination must be blocked: ' + code);
    assert(renderer.renderMarkdownLink('Blocked', destination) === 'Blocked', 'blocked destination must render as plain text');
  }}
}}
for (const destination of ['//example.test/path', String.fromCharCode(92) + String.fromCharCode(92) + 'example.test/path', '/'+String.fromCharCode(92)+'example.test/path', 'custom:opaque']) {{
  assert(renderer.sanitizeMarkdownUrl(destination) === null, 'ambiguous or unsupported destination must be blocked');
}}
for (const destination of ['./controls', '../controls', 'controls/nist', '#summary', '/controls', 'http://example.test/controls']) {{
  assert(renderer.sanitizeMarkdownUrl(destination) === destination, 'ordinary safe destination must remain available');
}}

// Numbered known section labels normalize to h2; numbered prose does not.
const normalized = renderer.normalizeReportMarkdown('1. Executive Summary\\n1. Review vendor contracts.');
assert(normalized.includes('## Executive Summary'), 'numbered known section labels should normalize to h2 headings');
assert(normalized.includes('1. Review vendor contracts.'), 'numbered prose must not be promoted to a heading');
assert(renderer.normalizeReportMarkdown('## Executive Summary').includes('## Executive Summary'), 'existing h2 headings should be preserved');
const reportSections = renderer.normalizeReportMarkdown('4. Risk Assessment\\n5. Recommendations for Action');
assert(reportSections.includes('## Risk Assessment'), 'risk section should normalize to h2');
assert(reportSections.includes('## Recommendations for Action'), 'recommendations section should normalize to h2');

// Markdown rendering: headings, tables, lists, code.
assert(renderer.renderMarkdown('## Risk Assessment').includes('<h2>Risk Assessment</h2>'), 'h2 markdown should render as an h2 element');
const tableHtml = renderer.renderMarkdown('| Field | Detail |\\n|-------|--------|\\n| Date | June 2026 |');
assert(tableHtml.includes('<table>') && tableHtml.includes('<th>Field</th>') && tableHtml.includes('<td>June 2026</td>'), 'pipe tables should render as HTML tables');
assert(renderer.renderMarkdown('- one\\n- two').includes('<ul><li>one</li><li>two</li></ul>'), 'dash lists should render as unordered lists');
assert(renderer.renderMarkdown('```\\ncode\\n```').includes('<pre><code>code</code></pre>'), 'fenced code should render as a pre block');
assert(renderer.renderMarkdown('---   ').trim() === '<hr>', 'rules with trailing whitespace should not leak as literal text');
const queryLinkHtml = renderer.renderMarkdown('[Evidence](https://example.com/feed?a=1&b=2)');
assert(queryLinkHtml.includes('href="https://example.com/feed?a=1&amp;b=2"'), 'query separators should be escaped exactly once in rendered links');
assert(!queryLinkHtml.includes('&amp;amp;'), 'rendered links must not double-escape query separators');
const apostropheLinkHtml = renderer.renderMarkdown("[Evidence](HTTPS://example.com/O'Reilly)");
assert(apostropheLinkHtml.includes('href="HTTPS://example.com/O\\'Reilly"'), 'RFC-valid apostrophes and case-insensitive HTTP schemes should remain clickable');
const parenthesizedLinkHtml = renderer.renderMarkdown('[Evidence](https://example.com/a_(b).html)');
assert(parenthesizedLinkHtml.includes('href="https://example.com/a_(b).html"'), 'balanced parentheses should remain part of a link destination');
assert(!parenthesizedLinkHtml.includes('.html)</p>'), 'balanced link destinations must not leak a trailing fragment into prose');
const escapedDestinationHtml = renderer.renderMarkdown('[Evidence](https://example.com/a\\\\)b)');
assert(escapedDestinationHtml.includes('href="https://example.com/a)b"'), 'escaped destination delimiters should be decoded before rendering');
assert(!escapedDestinationHtml.includes('a/)b') && !escapedDestinationHtml.includes('%5C'), 'Markdown URL escapes must not alter browser navigation');
const bareThenLinkedHtml = renderer.renderMarkdown('[Unresolved reference] then [Evidence](https://example.com/evidence)');
assert(bareThenLinkedHtml.includes('[Unresolved reference] then <a href="https://example.com/evidence"'), 'a bare bracketed reference must not consume the next Markdown link');
const nestedLabelHtml = renderer.renderMarkdown('[Microsoft [Update] advisory](https://example.com/advisory)');
assert(nestedLabelHtml.includes('<a href="https://example.com/advisory"'), 'balanced brackets should remain part of a link label');
assert(nestedLabelHtml.includes('Microsoft [Update] advisory</a>'), 'nested label text should render intact');
const escapedLabelHtml = renderer.renderMarkdown('[Example Feed\\\\\\\\](https://example.com/feed) and [Microsoft \\\\[Update\\\\]](https://example.com/update)');
assert(escapedLabelHtml.includes('Example Feed\\\\</a>'), 'escaped link-label backslashes should render once');
assert(escapedLabelHtml.includes('Microsoft [Update]</a>'), 'escaped link-label brackets should render without escape characters');
const literalLabelHtml = renderer.renderMarkdown('[Critical *BSD* advisory](https://example.com/bsd)');
assert(literalLabelHtml.includes('Critical *BSD* advisory</a>'), 'exact source-title asterisks should render literally');
assert(!literalLabelHtml.includes('<em>BSD</em>'), 'source-title identity must not be rewritten as emphasis');
const serializedIdentityHtml = renderer.renderMarkdown({json.dumps(serialized_identity_markdown)});
assert(serializedIdentityHtml.includes({json.dumps(identity_title + "</a>")}), 'serialized label escapes should restore the exact source identity');

// A complete report keeps provenance and section cards in the canonical
// renderer so build-time HTML and browser rendering are identical.
const reportDocument = '# GRC Intelligence Report - 2026-08-13\\n**Generated:** 2026-08-13T13:00:00Z\\n**Date of Issue:** August 2026\\n**Source:** [SentryDigest](https://example.com/feed.xml)\\n**Source Issue:** [SentryDigest 2026-08-13](https://digest.example/archive/2026-08-13/)\\n**Articles Analyzed:** 30\\n**Authoring Model:** google/example-model\\n**Requested Route:** openrouter/openrouter/free\\n**Analysis Mode:** Model-backed\\n\\n---   \\n\\n## Executive Summary\\nCareful analysis.\\n\\n---\\n\\n## Source Highlights\\n- [Evidence](https://example.com/evidence) · [View in SentryDigest](https://digest.example/archive/2026-08-13/#reporting-123456789abc)';
const parsedReport = renderer.parseReportDocument(reportDocument);
assert(parsedReport.title === 'GRC Intelligence Report - 2026-08-13', 'report title should be parsed from h1');
assert(parsedReport.metadata.generated === '2026-08-13T13:00:00Z', 'Generated metadata should be preserved');
assert(parsedReport.metadata['articles analyzed'] === '30', 'article-count provenance should be preserved');
const reportHtml = renderer.renderReportDocument(reportDocument);
assert(reportHtml.includes('<section class="card report-provenance"><h2>About this report</h2>'), 'report provenance should render as a card');
assert(reportHtml.includes('<time datetime="2026-08-13T13:00:00Z">August 13, 2026 at 1:00 PM UTC</time>'), 'generated provenance should use a precise human-readable timestamp');
assert(reportHtml.indexOf('<h2>Executive Summary</h2>') < reportHtml.indexOf('<h2>About this report</h2>'), 'the report should lead with reader value and keep provenance as supporting evidence');
assert(reportHtml.includes('<dt>Source</dt><dd><a href="https://example.com/feed.xml"'), 'source provenance should keep its safe link');
assert(reportHtml.includes('<dt>Source issue</dt><dd><a href="https://digest.example/archive/2026-08-13/"'), 'dated source issue should remain discoverable');
assert(reportHtml.includes('<dt>Authoring model</dt><dd>google/example-model</dd>'), 'resolved authoring-model provenance should be visible');
assert(reportHtml.includes('<dt>Requested route</dt><dd>openrouter/openrouter/free</dd>'), 'requested model route should remain distinct');
assert(reportHtml.includes('<a class="manifest-link" href="evidence-manifest.json"'), 'provenance should expose the machine-readable evidence manifest');
assert(reportHtml.includes('<p class="provenance-explanation">The requested route is the OpenRouter routing alias selected for the run;'), 'reader should understand an alias-routed model distinction');
assert(reportHtml.includes('<a class="digest-handoff" href="https://digest.example/archive/2026-08-13/#reporting-123456789abc"'), 'source highlights should expose the dated SentryDigest item handoff');
assert((reportHtml.match(/<section class="card">/g) || []).length === 2, 'each report section should render as a card');
assert(!reportHtml.includes('<hr>') && !reportHtml.includes('---'), 'section separators should not survive in report cards');
const pinnedRouteHtml = renderer.renderReportDocument(reportDocument.replace('openrouter/openrouter/free', 'openrouter/nvidia/nemotron-3-ultra-550b-a55b:free'));
assert(pinnedRouteHtml.includes('The requested route is the OpenRouter model route configured for the run;'), 'reader should understand a specifically configured model route');
const querySourceReport = reportDocument.replace('https://example.com/feed.xml', 'https://example.com/feed?a=1&b=2');
const querySourceHtml = renderer.renderReportDocument(querySourceReport);
assert(querySourceHtml.includes('href="https://example.com/feed?a=1&amp;b=2"'), 'provenance links should preserve query parameter separators');
assert(!querySourceHtml.includes('&amp;amp;'), 'provenance links must not double-escape query separators');
const parenthesizedSourceReport = reportDocument.replace('https://example.com/feed.xml', 'https://example.com/feed(1).xml');
const parenthesizedSourceHtml = renderer.renderReportDocument(parenthesizedSourceReport);
assert(parenthesizedSourceHtml.includes('href="https://example.com/feed(1).xml"'), 'provenance links should preserve balanced parentheses');

// Deterministically repaired citations remain on the validated Markdown line
// while the renderer integrates them into a visible evidence affordance.
const evidenceParagraph = renderer.renderMarkdown('Contain CVE-2026-12345 now. **Evidence:** [Advisory](https://example.com/advisory)');
assert(evidenceParagraph.includes('<aside class="evidence-note" aria-label="Evidence">'), 'repaired prose evidence should render as an evidence note');
assert(evidenceParagraph.includes('<span class="evidence-label">Evidence</span>'), 'evidence notes should have a textual label');
const evidenceList = renderer.renderMarkdown('- Contain CVE-2026-12345. **Evidence:** [Advisory](https://example.com/advisory)');
assert(evidenceList.includes('<li>Contain CVE-2026-12345.<aside class="evidence-note"'), 'repaired list evidence should remain attached to its claim');
const laterEvidenceList = renderer.renderMarkdown('- unaffected item\\n- Contain CVE-2026-12345. **Evidence:** [Advisory](https://example.com/advisory)');
assert(laterEvidenceList.includes('<li>unaffected item</li><li>Contain CVE-2026-12345.<aside'), 'evidence styling must not consume an earlier list item');
const evidenceTable = renderer.renderMarkdown('| Risk | Action |\\n|---|---|\\n| CVE-2026-12345 | Patch **Evidence:** [Advisory](https://example.com/advisory) |');
assert(evidenceTable.includes('<div class="evidence-inline"><span class="evidence-label">Evidence</span>'), 'repaired table evidence should render inside its cell');
assert(evidenceTable.includes('<td>CVE-2026-12345</td><td>Patch<div class="evidence-inline">'), 'evidence styling must not consume an earlier table cell');

// Regression: a paragraph that contains bold text must render as a single
// wrapped <p>, not as loose inline fragments. Loose fragments became separate
// grid rows in the card and broke paragraphs across lines.
const boldParagraph = renderer.renderMarkdown('Intro around **PCI-DSS enforcement**, **NIST adoption**, and **SOX modernization**—done.');
assert(boldParagraph.trim().startsWith('<p>') && boldParagraph.trim().endsWith('</p>'), 'a bold-bearing paragraph should be wrapped in a single <p>');
assert((boldParagraph.match(/<p>/g) || []).length === 1, 'a single source paragraph should produce exactly one <p>');
assert(!/^\\s*<strong>/.test(boldParagraph), 'bold paragraphs must not leak <strong> as a top-level node');

// Regression: paragraphs adjacent to lists keep their own <p>. Block constructs
// consume the newline that ended their last line, collapsing the blank-line
// separator and merging an adjacent paragraph into the block; that leaked the
// paragraph out unwrapped (lone-comma fragments in the card grid).
const paraThenList = renderer.renderMarkdown('Intro with commas, A, B, and C.\\n\\n- first item\\n- second item');
assert(paraThenList.includes('<p>Intro with commas, A, B, and C.</p>'), 'a paragraph before a list must stay wrapped in its own <p>');
assert(paraThenList.includes('<ul><li>first item</li><li>second item</li></ul>'), 'the following list must still render as a <ul>');
assert(!/,\\s*<\\/p>\\s*$/.test(paraThenList), 'the paragraph must not be truncated at a trailing comma');

const listThenPara = renderer.renderMarkdown('- first item\\n- second item\\n\\n**Takeaway:** a closing, comma-bearing paragraph.');
assert(listThenPara.includes('<ul><li>first item</li><li>second item</li></ul>'), 'the list before a paragraph must render as a <ul>');
assert(listThenPara.includes('<p><strong>Takeaway:</strong> a closing, comma-bearing paragraph.</p>'), 'a paragraph after a list must stay wrapped in its own <p>');

const orderedThenPara = renderer.renderMarkdown('1. step one\\n2. step two\\n\\nClosing paragraph with a, comma.');
assert(orderedThenPara.includes('<ol><li>step one</li><li>step two</li></ol>'), 'the ordered list before a paragraph must render as an <ol>');
assert(orderedThenPara.includes('<p>Closing paragraph with a, comma.</p>'), 'a paragraph after an ordered list must stay wrapped in its own <p>');

// Report generators often separate numbered recommendations with blank lines.
// Those items still belong to one semantic list and must not restart at 1.
const spacedOrderedList = renderer.renderMarkdown('1. first action\\n\\n2. second action\\n\\n3. third action');
assert((spacedOrderedList.match(/<ol>/g) || []).length === 1, 'blank-line-separated ordered items should render as one list');
assert(spacedOrderedList.includes('<ol><li>first action</li><li>second action</li><li>third action</li></ol>'), 'a spaced ordered list should preserve every item in sequence');

// A multi-line fenced code block survives paragraph assembly intact.
const withCode = renderer.renderMarkdown('Intro line.\\n\\n```\\nrow one\\nrow two\\n```\\n\\nAfter the block.');
assert(withCode.includes('<pre><code>row one\\nrow two</code></pre>'), 'multi-line code blocks must render as a single pre/code with their newlines intact');
assert(withCode.includes('<p>Intro line.</p>') && withCode.includes('<p>After the block.</p>'), 'paragraphs around a code block must each stay wrapped');

const evidenceHtml = renderer.renderMarkdown('Evidence &#60;notice&#62; &#38; &#x3c;notice&#x3e;');
assert(evidenceHtml === '<p>Evidence &lt;notice&gt; &amp; &amp;#x3c;notice&amp;#x3e;</p>', 'literal evidence must use named HTML escapes');
const punctuation = renderer.renderMarkdown('&#33;&#35;&#37;&#40;&#41;&#42;&#64;&#91;&#92;&#93;&#95;&#96;&#124;');
const evidenceLink = renderer.renderMarkdown('[Notice &#60;A&#62;](https://example.com/notice)');
assert(evidenceLink.includes('>Notice &amp;#60;A&amp;#62;</a>'), 'link labels must keep their exact text');
const evidenceCode = renderer.renderMarkdown('```\\nNotice &#60;A&#62;\\n```');
assert(evidenceCode === '<pre><code>Notice &amp;#60;A&amp;#62;</code></pre>', 'code must keep its exact text');
console.log(evidenceHtml + punctuation);
"""

    result = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        fail(detail or "node renderer assertions failed")

    evidence = EvidenceText()
    evidence.feed(result.stdout.strip())
    evidence.close()
    expected = "Evidence <notice> & &#x3c;notice&#x3e;" + r"!#%()*@[\]_`|"
    if evidence.tags != ["p", "p"] or "".join(evidence.text) != expected:
        fail("numeric references must remain literal evidence text")

    print("site renderer check passed")


if __name__ == "__main__":
    main()
