from datetime import timedelta
from pathlib import Path
import runpy

REPO_ROOT = Path(__file__).resolve().parents[2]
SITE_BUILDER = REPO_ROOT / "scripts" / "build_site.py"
STYLE_CSS = REPO_ROOT / "site" / "static" / "style.css"
APP_JS = REPO_ROOT / "site" / "static" / "app.js"


def builder_namespace() -> dict:
    return runpy.run_path(str(SITE_BUILDER))


def report_tuple(namespace: dict, generated) -> tuple[str, str, str, str]:
    return (
        namespace["archive_slug"](generated),
        "GRC Intelligence Report",
        generated.isoformat().replace("+00:00", "Z"),
        namespace["display_timestamp"](generated),
    )


def test_archive_index_discloses_pre_pin_context_links():
    namespace = builder_namespace()
    boundary = namespace["DATED_DIGEST_HANDOFF_BOUNDARY"]

    html = namespace["archive_index_html"](
        [
            report_tuple(namespace, boundary),
            report_tuple(namespace, boundary - timedelta(seconds=1)),
        ]
    )

    assert 'aria-label="Historical context links"' in html
    assert "Reports published before" in html
    assert 'datetime="2026-08-14T04:49:12.035399Z"' in html
    assert "publication-era rolling SentryDigest links" in html
    assert "archived reports remain unchanged" in html


def test_archive_index_omits_note_when_all_reports_use_dated_handoffs():
    namespace = builder_namespace()
    boundary = namespace["DATED_DIGEST_HANDOFF_BOUNDARY"]

    html = namespace["archive_index_html"]([report_tuple(namespace, boundary)])

    assert "Historical context note" not in html
    assert "publication-era rolling SentryDigest links" not in html


def test_archive_detail_page_discloses_pre_pin_context_in_chrome():
    namespace = builder_namespace()
    markdown = """# GRC Intelligence Report
**Generated:** 2026-08-14T03:10:14Z

## Executive Summary
Historical publication content.
"""

    html = namespace["archive_detail_html"](markdown)

    assert "Historical context note" in html
    assert "publication-era rolling SentryDigest links" in html
    assert 'href="../">Read the archive history</a>' in html
    assert html.index("Historical context note") < html.index(
        '<main class="container archive-report">'
    )


def test_archive_detail_page_omits_context_at_the_pin_boundary():
    namespace = builder_namespace()
    boundary = namespace["DATED_DIGEST_HANDOFF_BOUNDARY"]
    html = """<body>
    <main class="container archive-report"><p>Preserved report.</p></main>
    </body>"""

    built = namespace["with_archive_detail_chrome"](html, boundary)

    assert built == html
    assert "Historical context note" not in built


def test_archive_detail_chrome_preserves_report_body_bytes_and_is_idempotent():
    namespace = builder_namespace()
    generated = namespace["DATED_DIGEST_HANDOFF_BOUNDARY"] - timedelta(seconds=1)
    report_body = (
        '<main class="container archive-report">'
        '<section data-era="original">Publication-era body.</section>'
        "</main>"
    )
    html = f"<body>\n    {report_body}\n</body>"

    first = namespace["with_archive_detail_chrome"](html, generated)
    second = namespace["with_archive_detail_chrome"](first, generated)

    assert first == second
    assert report_body in first
    assert first.count(namespace["ARCHIVE_CONTEXT_START"]) == 1
    assert first.count(namespace["ARCHIVE_CONTEXT_END"]) == 1


def test_publication_notice_is_silent_when_report_published():
    namespace = builder_namespace()

    assert namespace["publication_notice_html"](None) == ""
    assert namespace["publication_notice_html"]({"outcome": "published"}) == ""


def test_publication_notice_names_safe_retention_context():
    namespace = builder_namespace()

    html = namespace["publication_notice_html"](
        {
            "outcome": "retained",
            "attempted_at": "2026-08-14T14:07:22Z",
            "report_generated_at": "2026-08-14T13:00:00Z",
            "refusal_category": "provider_quota",
        },
        {"schedule": {"cadence": "daily", "time_utc": "13:00"}},
    )

    assert "Publication update" in html
    assert "August 14, 2026 at 14:07:22 UTC" in html
    assert "August 14, 2026 at 13:00:00 UTC" in html
    assert "Showing the report generated on" in html
    assert "refresh failed" in html
    assert "provider quota refusal" in html
    assert "next regular attempt runs daily at 13:00 UTC" in html
    assert 'href="publication-history/"' in html
    assert 'href="publication-state.json"' in html


def test_publication_history_page_is_bounded_honest_and_newest_first():
    namespace = builder_namespace()
    history = {
        "schema_version": 1,
        "max_entries": 30,
        "history_started_at": "2026-08-14T14:07:22Z",
        "schedule": {"cadence": "daily", "time_utc": "13:00"},
        "events": [
            {
                "event_at": "2026-08-14T16:00:00Z",
                "outcome": "published",
                "report_generated_at": "2026-08-14T15:00:00Z",
                "evidence_manifest_sha256": "a" * 64,
            },
            {
                "event_at": "2026-08-14T14:07:22Z",
                "outcome": "retained",
                "report_generated_at": "2026-08-14T10:12:05Z",
                "evidence_manifest_sha256": "b" * 64,
                "refusal_category": "provider_quota",
            },
        ],
    }

    html = namespace["publication_history_html"](history)

    assert "Earlier outcomes were not reconstructed" in html
    assert "newest 30 terminal outcomes" in html
    assert "next regular attempt runs daily at 13:00 UTC" in html
    list_start = html.index('class="publication-history-list"')
    assert html.index("2026-08-14T16:00:00Z", list_start) < html.index(
        "2026-08-14T14:07:22Z", list_start
    )
    assert html.count('class="publication-history-entry"') == 2
    assert 'href="../publication-history.json"' in html


def test_reader_shell_is_light_and_fully_expanded_without_javascript():
    style = STYLE_CSS.read_text()
    app = APP_JS.read_text()

    root_tokens = style.split(":root {", 1)[1].split("}", 1)[0]
    assert "--paper: #f7f3ea" in root_tokens
    assert "body.dark" in style
    assert "body.light" not in style
    assert ".card.collapsed" not in style
    assert "prefers-color-scheme" not in app


def test_batch_rendering_matches_isolated_rendering():
    namespace = builder_namespace()
    first = "# Report\n\n## Summary\n\nSee [one](https://example.com/a?x=$&y=1).\n"
    second = "# Report\n\n## Summary\n\n- [two](/b) and [three](#c)\n"
    batched = namespace["render_reports"]([(first, None), (second, None)])
    assert batched == [namespace["render_report"](first), namespace["render_report"](second)]
    assert namespace["render_reports"]([]) == []
    # Link destinations are inserted literally, never as replacement patterns.
    assert 'href="https://example.com/a?x=$&amp;y=1"' in batched[0]


def track_node_batches(namespace: dict, monkeypatch, batch_size: int) -> list[int]:
    """Set the batch size and record how many reports each Node process receives."""
    monkeypatch.setitem(namespace["render_reports"].__globals__, "RENDER_BATCH_SIZE", batch_size)
    real_run = namespace["subprocess"].run
    batches = []

    def tracking_run(*args, **kwargs):
        batches.append(len(json.loads(kwargs["input"])["reports"]))
        return real_run(*args, **kwargs)

    monkeypatch.setattr(namespace["subprocess"], "run", tracking_run)
    return batches


def test_render_batches_keep_order_and_review_maps(monkeypatch):
    namespace = builder_namespace()
    reports = [(f"# Report {n}\n\n## Summary\n\nBody {n}.\n", None) for n in range(5)]
    whole = namespace["render_reports"](reports)
    batches = track_node_batches(namespace, monkeypatch, 2)

    assert namespace["render_reports"](reports) == whole
    assert batches == [2, 2, 1]
    assert [f"Body {n}." in html for n, html in enumerate(whole)] == [True] * 5

    # Each report keeps its own review map across the batch boundary.
    received = []
    globals_ = namespace["render_reports"].__globals__

    def capture(_origins, batch, maps, first_index):
        received.append((first_index, list(maps)))
        return ["" for _ in batch]

    monkeypatch.setitem(globals_, "_render_batch", capture)
    maps = [[{"focus": str(n)}] for n in range(5)]
    namespace["render_reports"](reports, maps)
    assert received == [(0, maps[0:2]), (2, maps[2:4]), (4, maps[4:5])]


def test_a_failure_in_a_later_batch_names_the_report_by_its_overall_index(tmp_path, monkeypatch):
    namespace = builder_namespace()
    batches = track_node_batches(namespace, monkeypatch, 2)
    renderer = tmp_path / "renderer.js"
    renderer.write_text(
        "window.GRCInsightRenderer = { renderReportDocument(markdown) {\n"
        "  if (markdown === 'bad') throw new Error('cannot render');\n"
        "  return markdown;\n"
        "} };\n"
    )
    monkeypatch.setitem(namespace["render_reports"].__globals__, "RENDERER_JS", renderer)
    reports = [("one", None), ("two", None), ("three", None), ("bad", None), ("five", None)]

    with pytest.raises(SystemExit, match="report 3: cannot render"):
        namespace["render_reports"](reports)
    # The failed batch stops the build; no later batch starts.
    assert batches == [2, 2]


# ----- Source history: earlier coverage and sources by control -----

import json  # noqa: E402
import re  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

import pytest  # noqa: E402

V5_FIXTURE = REPO_ROOT / "agent" / "tests" / "fixtures" / "report-v5-2026-10-29"
UTC = timezone.utc


def history_module():
    # The builder imports its helper module; reuse that exact module object.
    return builder_namespace()["source_history"]


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def report(sh, generated: str, *findings):
    when = at(generated)
    built = tuple(
        sh.Finding(
            number=n,
            control_id=control,
            label=f"Finding {n}",
            sources=tuple(sh.Source(url=url, title=title) for url, title in sources),
        )
        for n, (control, sources) in enumerate(findings, start=1)
    )
    return sh.Report(
        key=when.strftime("%Y-%m-%dT%H-%M-%SZ"),
        generated=when,
        findings=built,
        anchors=frozenset(f.number for f in built),
    )


A = ("https://news.example.test/a", "Article A")
B = ("https://news.example.test/b", "Article B")
C = ("https://news.example.test/c", "Article C")


def test_one_url_cited_by_three_reports_is_one_source_first_cited_earliest():
    sh = history_module()
    reports = [
        report(sh, "2026-11-01T10:00:00", ("third_party_risk", [A])),
        report(sh, "2026-11-02T10:00:00", ("third_party_risk", [A])),
        report(sh, "2026-11-03T10:00:00", ("third_party_risk", [A])),
    ]
    by_url, by_control = sh.first_citations(reports)
    assert set(by_url) == {A[0]}
    assert by_url[A[0]].report.key == "2026-11-01T10-00-00Z"
    assert by_url[A[0]].finding.number == 1
    view = sh.window_view(reports[-1].generated, reports, [])
    (entry,) = [e for group in view.groups for e in group.entries]
    assert entry.first.report.key == "2026-11-01T10-00-00Z"
    html = sh.sources_by_control_html(view)
    assert 'href="2026-11-01T10-00-00Z/#finding-1"' in html


def test_one_url_under_two_controls_is_listed_under_each_at_its_own_first_citation():
    sh = history_module()
    reports = [
        report(sh, "2026-11-01T10:00:00", ("vulnerability_management", [A])),
        report(sh, "2026-11-02T10:00:00", ("third_party_risk", [A])),
    ]
    view = sh.window_view(reports[-1].generated, reports, [])
    firsts = {g.control_id: [e.first.report.key for e in g.entries] for g in view.groups}
    assert firsts["vulnerability_management"] == ["2026-11-01T10-00-00Z"]
    assert firsts["third_party_risk"] == ["2026-11-02T10-00-00Z"]
    current_html = sh.earlier_coverage_html(reports[-1], reports)
    assert "under Vulnerability management" in current_html
    assert 'href="archive/2026-11-01T10-00-00Z/#finding-1"' in current_html


def test_new_and_previously_cited_sources_in_one_finding_are_attributed_separately():
    sh = history_module()
    earlier = report(sh, "2026-11-01T10:00:00", ("monitoring", [A]))
    current = report(sh, "2026-11-02T10:00:00", ("monitoring", [A, B]), ("governance", [A]))
    coverage = sh.current_coverage(current, [earlier, current])
    assert coverage.new_findings == 1
    first, second = coverage.findings
    assert first.finding.number == 1  # the finding with a new source leads
    assert [(s.source.url, s.earlier is None) for s in first.sources] == [
        (A[0], False),
        (B[0], True),
    ]
    assert all(s.earlier is not None for s in second.sources)
    html = sh.earlier_coverage_html(current, [earlier, current])
    assert "1 of this report's 2 findings" in html


def test_ineligible_reports_count_as_not_included_with_their_reason():
    sh = history_module()
    reasons = {
        sh.exclusion_reason(None),
        sh.exclusion_reason({"schema_version": 3, "sources": []}),
        sh.exclusion_reason({"report_contract_version": 3, "report_plan": {}, "sources": []}),
        sh.exclusion_reason({"report_contract_version": 4, "report_plan": {}, "sources": []}),
        sh.exclusion_reason({"report_contract_version": 5, "report_plan": {}, "sources": []}),
    }
    assert reasons == {"manifest_unavailable", "no_plan", "older_version", "not_reproduced"}
    current = report(sh, "2026-11-02T10:00:00", ("monitoring", [A]))
    excluded = [
        sh.Excluded(
            key="2026-10-01T00-00-00Z", generated=at("2026-10-01T00:00:00"), reason="no_plan"
        ),
        sh.Excluded(
            key="2026-10-02T00-00-00Z", generated=at("2026-10-02T00:00:00"), reason="older_version"
        ),
    ]
    view = sh.window_view(current.generated, [current], excluded)
    assert view.excluded_by_reason == {"no_plan": 1, "older_version": 1}
    html = sh.sources_by_control_html(view)
    assert "1 report predates the structured plan" in html
    assert "1 report uses an older plan version" in html


def test_v5_report_whose_plan_does_not_reproduce_its_body_is_not_eligible():
    namespace = builder_namespace()
    markdown = (V5_FIXTURE / "report.md").read_text(encoding="utf-8")
    manifest = json.loads((V5_FIXTURE / "evidence-manifest.json").read_text(encoding="utf-8"))
    assert namespace["eligible_plan"](markdown, manifest) is not None
    tampered = markdown.replace(
        "## Evidence and Decisions", "## Evidence and Decisions\n\nEdited.", 1
    )
    assert namespace["eligible_plan"](tampered, manifest) is None
    legacy = {key: value for key, value in manifest.items() if key != "report_plan"}
    assert namespace["eligible_plan"](markdown, legacy) is None


def test_window_edges_are_inclusive_at_thirty_days_and_independent_of_local_time(monkeypatch):
    import time

    sh = history_module()
    anchor = at("2026-11-10T15:22:31.954351")
    edge = report(sh, "2026-10-11T15:22:31.954351", ("monitoring", [A]))
    before = report(sh, "2026-10-11T15:22:30.954351", ("monitoring", [B]))
    current = report(sh, "2026-11-10T15:22:31.954351", ("monitoring", [C]))
    reports = [before, edge, current]
    results = []
    for zone in ("UTC", "America/Chicago", "Asia/Kolkata"):
        monkeypatch.setenv("TZ", zone)
        time.tzset()
        view = sh.window_view(anchor, reports, [])
        results.append(
            ([e.url for g in view.groups for e in g.entries], sh.sources_by_control_html(view))
        )
    time.tzset()
    urls, html = results[0]
    assert A[0] in urls and B[0] not in urls and C[0] in urls
    assert all(r == results[0] for r in results)
    assert "2026-10-11T15:22:31.954351Z" in html and "2026-11-10T15:22:31.954351Z" in html


def test_uncovered_dates_are_reported_as_intervals_not_as_no_activity():
    sh = history_module()
    reports = [
        report(sh, "2026-11-06T12:00:00", ("monitoring", [A])),
        report(sh, "2026-11-10T09:00:00", ("monitoring", [B])),
    ]
    view = sh.window_view(at("2026-11-10T09:00:00"), reports, [])
    html = sh.sources_by_control_html(view)
    assert "November 7–9" in html
    assert "October 11 from 09:00 UTC" in html  # partial boundary day, not the whole day
    assert "nothing is known" in html
    for word in ("recurring", "trend", "again", "increase", "escalat"):
        assert word not in html.lower()


def test_single_eligible_report_reads_first_cited_in_this_report_and_nothing_empty():
    sh = history_module()
    current = report(sh, "2026-11-10T09:00:00", ("monitoring", [A]), ("governance", [B]))
    html = sh.earlier_coverage_html(current, [current])
    assert html.count("first cited in this report") == 2
    assert "2 of this report's 2 findings" in html
    assert "<ul></ul>" not in html and "<ol></ol>" not in html
    archive_html = sh.sources_by_control_html(sh.window_view(current.generated, [current], []))
    assert "<ol></ol>" not in archive_html


def test_history_text_is_escaped_and_only_http_urls_become_links():
    sh = history_module()
    hostile = ("javascript:alert(1)", 'Tom & Jerry <script>"quoted"</script>')
    current = report(sh, "2026-11-10T09:00:00", ("monitoring", [hostile, A]))
    html = sh.earlier_coverage_html(current, [current]) + sh.sources_by_control_html(
        sh.window_view(current.generated, [current], [])
    )
    assert "<script>" not in html and "Tom &amp; Jerry &lt;script&gt;&quot;quoted&quot;" in html
    assert 'href="javascript:' not in html
    assert f'href="{A[0]}"' in html


def test_the_archive_statement_makes_no_regulatory_claim():
    sh = history_module()
    one = report(sh, "2026-11-10T09:00:00", ("monitoring", [A]))
    html = sh.sources_by_control_html(sh.window_view(one.generated, [one], []))
    statement = html.split('<p class="history-scope">')[1].split("</p>")[0]
    assert "regulatory" not in statement
    assert statement.endswith("A control is a topic: sources under one control are not one event.")


# Real-archive checks share one build of the committed site.


@pytest.fixture(scope="module")
def real_build():
    namespace = builder_namespace()
    markdown = namespace["read_text"](namespace["INDEX_MD"])
    template = namespace["read_text"](namespace["INDEX_HTML"])
    manifest_bytes = namespace["EVIDENCE_MANIFEST"].read_bytes()
    state, history = namespace["load_publication_artifacts"](manifest_bytes)
    outputs = namespace["expected_outputs"](markdown, template, state, history)
    return namespace, outputs, (markdown, template, state, history)


def test_real_build_is_deterministic(real_build):
    namespace, outputs, inputs = real_build
    assert namespace["expected_outputs"](*inputs) == outputs


def test_real_build_leaves_every_archived_page_and_secondary_page_unchanged(real_build):
    namespace, outputs, _ = real_build
    archive_dir = namespace["ARCHIVE_DIR"]
    assert archive_dir / "index.html" in outputs
    for path, content in outputs.items():
        if path == namespace["INDEX_HTML"]:
            continue
        assert path.read_text(encoding="utf-8") == content, path


def history_links(html: str, prefix: str) -> list[tuple[str, int]]:
    return [
        (slug, int(n))
        for slug, n in re.findall(
            rf'href="{re.escape(prefix)}(\d{{4}}-\d{{2}}-\d{{2}}T\d{{2}}-\d{{2}}-\d{{2}}Z)/#finding-(\d+)"',
            html,
        )
    ]


def test_every_real_history_link_targets_an_existing_finding(real_build):
    namespace, outputs, _ = real_build
    archive_dir = namespace["ARCHIVE_DIR"]
    current = outputs[namespace["INDEX_HTML"]]
    archive = outputs[archive_dir / "index.html"]
    links = history_links(current, "archive/") + history_links(archive, "")
    assert links, "expected history links in the real build"
    for slug, n in links:
        page = outputs[archive_dir / slug / "index.html"]
        assert f'id="finding-{n}"' in page, (slug, n)
    block = current.split('aria-labelledby="earlier-coverage-title"')[1].split(PROVENANCE)[0]
    in_page = re.findall(r'<a href="#finding-(\d+)"', block)
    assert in_page
    for n in in_page:
        assert f'id="finding-{n}"' in current


def test_real_sources_by_control_counts_equal_a_recount(real_build):
    namespace, outputs, (markdown, *_rest) = real_build
    archive_dir = namespace["ARCHIVE_DIR"]
    archive = outputs[archive_dir / "index.html"]
    section = archive.split('id="sources-by-control"')[1].split("</section>")[0]
    shown = {
        label: int(count)
        for label, count in re.findall(r"<summary>([^<]+?) · (\d+) sources?</summary>", section)
    }
    anchor = namespace["parse_generated"](namespace["report_fields"](markdown)["generated"])
    start = anchor - timedelta(days=30)
    from core.report_plan import CONTROLS, report_finding_groups

    pairs = set()
    for report_md in sorted(archive_dir.glob("????-??-??T??-??-??Z/report.md")):
        body = report_md.read_text(encoding="utf-8")
        generated = namespace["parse_generated"](namespace["report_fields"](body)["generated"])
        if not start <= generated <= anchor:
            continue
        manifest = json.loads((report_md.parent / "evidence-manifest.json").read_text())
        plan = namespace["eligible_plan"](body, manifest)
        if plan is None:
            continue
        for group in report_finding_groups(plan):
            for source_id in dict.fromkeys(i for row in group for i in row.source_ids):
                pairs.add((group[0].control_id, manifest["sources"][source_id - 1]["url"]))
    recount = {}
    for control_id, _url in pairs:
        label = CONTROLS[control_id][0]
        recount[label] = recount.get(label, 0) + 1
    assert shown and shown == recount


def test_a_projection_error_yields_exactly_the_no_history_pages(real_build, monkeypatch, capsys):
    namespace, outputs, inputs = real_build
    sh = history_module()

    def boom(*_args, **_kwargs):
        raise RuntimeError("forced")

    monkeypatch.setattr(sh, "build_views", boom)
    degraded = namespace["expected_outputs"](*inputs)
    archive_index = namespace["ARCHIVE_DIR"] / "index.html"
    assert 'id="sources-by-control"' not in degraded[archive_index]
    assert 'id="earlier-coverage-title"' not in degraded[namespace["INDEX_HTML"]]
    assert {p for p in degraded} == {p for p in outputs}
    for path in degraded:
        if path not in (namespace["INDEX_HTML"], archive_index):
            assert degraded[path] == outputs[path]
    assert "optional source history omitted" in capsys.readouterr().err


def test_empty_window_and_window_without_finding_sources_are_stated_differently():
    sh = history_module()
    # Nothing comparable inside the window: the only report is older than 30 days.
    old = report(sh, "2026-09-01T10:00:00", ("monitoring", [A]))
    empty = sh.sources_by_control_html(sh.window_view(at("2026-11-10T09:00:00"), [old], []))
    assert "No comparable report falls in this window." in empty
    assert "<details" not in empty
    # A comparable report with no control findings has no finding sources.
    regulatory_only = report(sh, "2026-11-10T09:00:00")
    view = sh.window_view(regulatory_only.generated, [regulatory_only], [])
    html = sh.sources_by_control_html(view)
    assert view.reports_in_window == 1 and view.groups == ()
    assert "Sources cited by the 1 report published" in html
    assert "regulatory" not in html
    assert "No comparable report falls in this window" not in html
    assert "The 1 report in this window cites no finding sources to group by control." in html
    assert "<details" not in html


PROVENANCE = '<section class="card report-provenance"><h2>About this report</h2>'
REPORT_WITH_BOUNDARY = (
    '<section class="card executive-summary"><h2>Executive Summary</h2><p>Lead.</p></section>'
    '<section class="card"><h2>Source Highlights</h2><p>Sources.</p></section>'
    f"{PROVENANCE}<dl></dl></section>"
)
MINIMAL_TEMPLATE = (
    '<time class="subtitle" id="generated">Loading</time>'
    "<!-- PUBLICATION_NOTICE_START --><!-- PUBLICATION_NOTICE_END -->"
    "<!-- REPORT_CONTENT_START --><!-- REPORT_CONTENT_END -->"
)
MINIMAL_MARKDOWN = (
    "# GRC Intelligence Report\n**Generated:** 2026-08-13T13:00:00Z\n\n## Risk\nText."
)


def report_container(built: str) -> str:
    return built.split('<div id="report"')[1].split("<!-- REPORT_CONTENT_END -->")[0]


def test_block_leads_with_the_result_and_ends_with_the_method():
    sh = history_module()
    earlier = report(sh, "2026-11-01T10:00:00", ("monitoring", [A]))
    current = report(sh, "2026-11-02T10:00:00", ("monitoring", [A, B]))
    html = sh.earlier_coverage_html(current, [earlier, current])
    summary = html.index("of this report's")
    findings = html.index('<ol class="history-findings">')
    scope = html.index("Compared with the")
    archive = html.index('href="archive/#sources-by-control"')
    assert summary < findings < scope < archive
    assert (
        "Older reports are not compared, so “first cited” means first in that comparable retained history."
        in html
    )


@pytest.mark.parametrize("copies", [0, 2])
def test_missing_or_duplicated_boundary_puts_the_block_after_the_report(copies, capsys):
    namespace = builder_namespace()
    sh = history_module()
    current = report(sh, "2026-11-10T09:00:00", ("monitoring", [A]))
    block = sh.earlier_coverage_html(current, [current])
    body = '<section class="card executive-summary"><h2>Executive Summary</h2></section>' + (
        f"{PROVENANCE}</section>" * copies
    )
    built = namespace["current_index_html"](
        MINIMAL_TEMPLATE, MINIMAL_MARKDOWN, report_html=body, history_html=block
    )
    assert built.count('id="earlier-coverage-title"') == 1
    assert "earlier-coverage-title" not in report_container(built).split("</div>")[0]
    assert built.index("earlier-coverage-title") > built.index('<div id="report"')
    assert built.index("earlier-coverage-title") > built.index("<h2>Executive Summary</h2>")
    assert "earlier coverage placed after the report" in capsys.readouterr().err


def test_without_history_the_report_html_is_unchanged():
    namespace = builder_namespace()
    built = namespace["current_index_html"](
        MINIMAL_TEMPLATE, MINIMAL_MARKDOWN, report_html=REPORT_WITH_BOUNDARY, history_html=""
    )
    assert REPORT_WITH_BOUNDARY in built and "earlier-coverage" not in built


def test_non_history_template_failures_still_fail():
    namespace = builder_namespace()
    broken = MINIMAL_TEMPLATE.replace("<!-- REPORT_CONTENT_END -->", "")
    with pytest.raises(SystemExit, match="report content marker pair"):
        namespace["current_index_html"](
            broken, MINIMAL_MARKDOWN, report_html=REPORT_WITH_BOUNDARY, history_html="<p>H</p>"
        )


def test_real_page_leads_with_the_summary_and_lists_coverage_before_about(real_build):
    namespace, outputs, _ = real_build
    page = outputs[namespace["INDEX_HTML"]]
    inside = report_container(page)
    headings = re.findall(r'<section class="card[^"]*"[^>]*><h2[^>]*>([^<]+)</h2>', inside)
    assert headings[0] == "Executive Summary"
    assert headings[-2:] == ["Earlier coverage", "About this report"]
    assert headings.count("Earlier coverage") == 1
    assert "Earlier coverage" not in page.split('<div id="report"')[0]


# ----- Content-addressed archive build cache -----


def _mini_site_fixture(tmp_path: Path):
    """Build a self-contained two-archive site workspace using real v5 fixture bytes."""
    import shutil

    namespace = builder_namespace()
    site_dir = tmp_path / "site"
    archive_dir = site_dir / "archive"
    static_dir = site_dir / "static"
    static_dir.mkdir(parents=True)
    shutil.copyfile(REPO_ROOT / "site" / "static" / "renderer.js", static_dir / "renderer.js")

    v5_md = (V5_FIXTURE / "report.md").read_text(encoding="utf-8")
    v5_manifest = (V5_FIXTURE / "evidence-manifest.json").read_text(encoding="utf-8")
    v5_slug = namespace["archive_slug"](
        namespace["parse_generated"](namespace["report_fields"](v5_md)["generated"])
    )

    arch1 = archive_dir / v5_slug
    arch1.mkdir(parents=True)
    (arch1 / "report.md").write_text(v5_md, encoding="utf-8")
    (arch1 / "evidence-manifest.json").write_text(v5_manifest, encoding="utf-8")

    arch2_md = (
        "# GRC Intelligence Report\n"
        "**Generated:** 2026-08-14T03:10:14Z\n\n"
        "## Executive Summary\n"
        "Older legacy report without a structured plan.\n\n"
        "## Source Highlights\n"
        "- [Legacy Source](https://example.test/legacy)\n"
    )
    arch2 = archive_dir / "2026-08-14T03-10-14Z"
    arch2.mkdir(parents=True)
    (arch2 / "report.md").write_text(arch2_md, encoding="utf-8")
    (arch2 / "evidence-manifest.json").write_text('{"schema_version": 1}\n', encoding="utf-8")

    (site_dir / "index.md").write_text(v5_md, encoding="utf-8")
    (site_dir / "evidence-manifest.json").write_text(v5_manifest, encoding="utf-8")
    template = (REPO_ROOT / "site" / "index.html").read_text(encoding="utf-8")
    history = {
        "schema_version": 1,
        "max_entries": 30,
        "history_started_at": "2026-08-14T14:07:22Z",
        "schedule": {"cadence": "daily", "time_utc": "13:00"},
        "events": [],
    }
    state = {"outcome": "published"}

    globals_dict = namespace["expected_outputs"].__globals__
    globals_dict["SITE_DIR"] = site_dir
    globals_dict["INDEX_MD"] = site_dir / "index.md"
    globals_dict["INDEX_HTML"] = site_dir / "index.html"
    globals_dict["EVIDENCE_MANIFEST"] = site_dir / "evidence-manifest.json"
    globals_dict["PUBLICATION_HISTORY_INDEX"] = site_dir / "publication-history" / "index.html"
    globals_dict["ARCHIVE_DIR"] = archive_dir
    globals_dict["RENDERER_JS"] = static_dir / "renderer.js"

    return (
        namespace,
        site_dir,
        archive_dir,
        static_dir,
        (v5_md, template, state, history),
        arch1,
        arch2,
    )


def test_build_cache_warm_matches_cold_and_spawns_zero_node_processes(tmp_path, monkeypatch):
    namespace, _site_dir, _archive_dir, _static_dir, inputs, _arch1, _arch2 = _mini_site_fixture(
        tmp_path
    )
    cache_path = tmp_path / ".cache" / "site-build-v1.json"
    monkeypatch.setenv("GRCINSIGHT_SITE_CACHE_PATH", str(cache_path))

    real_run = namespace["subprocess"].run
    node_calls = []

    def tracking_run(*args, **kwargs):
        node_calls.append(args[0])
        return real_run(*args, **kwargs)

    monkeypatch.setattr(namespace["subprocess"], "run", tracking_run)

    # Cold run without cache for ground truth.
    uncached = namespace["expected_outputs"](*inputs, cache_path=None)
    assert len(node_calls) == 1
    assert not cache_path.exists()

    # Cold run populating the cache.
    node_calls.clear()
    cold = namespace["expected_outputs"](*inputs)
    assert cold == uncached
    assert len(node_calls) == 1
    assert cache_path.exists()

    # Warm run must be byte-for-byte identical with zero Node subprocesses.
    node_calls.clear()
    warm = namespace["expected_outputs"](*inputs)
    assert warm == uncached
    assert node_calls == []


@pytest.mark.parametrize("dependency", ["agent/core/report_plan_types.py", "scripts/site_cache.py"])
def test_build_cache_invalidates_when_plan_or_cache_code_changes(dependency, monkeypatch):
    namespace = builder_namespace()
    base_hasher = namespace["_cache_base_hasher"]
    original = base_hasher().digest()
    read_bytes = Path.read_bytes

    def changed_source(path):
        content = read_bytes(path)
        return content + b"\n# new implementation" if path == REPO_ROOT / dependency else content

    monkeypatch.setattr(Path, "read_bytes", changed_source)
    assert base_hasher().digest() != original


def test_build_cache_invalidates_on_renderer_report_and_manifest_changes(tmp_path, monkeypatch):
    namespace, _site_dir, archive_dir, static_dir, inputs, _arch1, arch2 = _mini_site_fixture(
        tmp_path
    )
    cache_path = tmp_path / ".cache" / "site-build-v1.json"
    monkeypatch.setenv("GRCINSIGHT_SITE_CACHE_PATH", str(cache_path))

    # Populate cache.
    baseline = namespace["expected_outputs"](*inputs)

    real_render_reports = namespace["render_reports"]
    rendered_batches = []

    def tracking_render(reports, review_maps=None):
        rendered_batches.append(len(reports))
        return real_render_reports(reports, review_maps)

    monkeypatch.setitem(
        namespace["expected_outputs"].__globals__, "render_reports", tracking_render
    )

    # 1. Modifying one archived report.md re-renders only that archive.
    (arch2 / "report.md").write_text(
        (arch2 / "report.md").read_text(encoding="utf-8").replace("Older legacy", "Updated legacy"),
        encoding="utf-8",
    )
    after_md = namespace["expected_outputs"](*inputs)
    assert rendered_batches == [1]
    assert "Updated legacy" in after_md[arch2 / "index.html"]
    assert after_md == namespace["expected_outputs"](*inputs, cache_path=None)

    # 2. Corrupting an archive's evidence-manifest.json invalidates its cache entry.
    rendered_batches.clear()
    (arch2 / "evidence-manifest.json").write_text("{broken json", encoding="utf-8")
    after_invalid_manifest = namespace["expected_outputs"](*inputs)
    assert rendered_batches == [1]
    assert after_invalid_manifest == namespace["expected_outputs"](*inputs, cache_path=None)
    assert "no readable evidence manifest" in after_invalid_manifest[archive_dir / "index.html"]

    # 3. Deleting an archive's evidence-manifest.json produces a distinct key from invalid JSON.
    rendered_batches.clear()
    (arch2 / "evidence-manifest.json").unlink()
    after_missing_manifest = namespace["expected_outputs"](*inputs)
    assert rendered_batches == [1]
    assert after_missing_manifest == namespace["expected_outputs"](*inputs, cache_path=None)
    assert "no readable evidence manifest" in after_missing_manifest[archive_dir / "index.html"]

    # 4. Modifying renderer.js invalidates every cached entry.
    rendered_batches.clear()
    renderer_path = static_dir / "renderer.js"
    renderer_path.write_text(
        renderer_path.read_text(encoding="utf-8") + "\n// cache-invalidation-marker\n",
        encoding="utf-8",
    )
    after_renderer = namespace["expected_outputs"](*inputs)
    assert len(rendered_batches) == 1 and rendered_batches[0] >= 2
    assert after_renderer == namespace["expected_outputs"](*inputs, cache_path=None)
    assert baseline != after_md


def test_build_cache_recovers_from_corrupt_file_unwritable_path_and_prunes_stale_entries(
    tmp_path, monkeypatch
):
    namespace, _site_dir, _archive_dir, _static_dir, inputs, _arch1, arch2 = _mini_site_fixture(
        tmp_path
    )
    cache_path = tmp_path / ".cache" / "site-build-v1.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text("{not valid json", encoding="utf-8")
    monkeypatch.setenv("GRCINSIGHT_SITE_CACHE_PATH", str(cache_path))

    uncached = namespace["expected_outputs"](*inputs, cache_path=None)
    recovered = namespace["expected_outputs"](*inputs)
    assert recovered == uncached

    saved = json.loads(cache_path.read_text(encoding="utf-8"))
    assert len(saved["entries"]) == 2

    # An unwritable cache location degrades silently without failing the build.
    blocker = tmp_path / "not-a-directory"
    blocker.write_text("file", encoding="utf-8")
    unwritable = blocker / "site-build-v1.json"
    assert namespace["expected_outputs"](*inputs, cache_path=unwritable) == uncached

    # Removing an archived report prunes its entry from the persisted cache.
    import shutil

    shutil.rmtree(arch2)
    pruned_outputs = namespace["expected_outputs"](*inputs)
    assert pruned_outputs == namespace["expected_outputs"](*inputs, cache_path=None)
    pruned_cache = json.loads(cache_path.read_text(encoding="utf-8"))
    assert len(pruned_cache["entries"]) == 1


# ----- 30-day cross-control related coverage -----


def test_earlier_coverage_connects_cross_control_30d_glinet_thread_across_distinct_urls():
    sh = history_module()
    nov_report = sh.Report(
        key="2026-11-23T12-23-12Z",
        generated=at("2026-11-23T12:23:12"),
        findings=(
            sh.Finding(
                number=3,
                control_id="third_party_risk",
                label="GL.iNet GoodCloud remote management service compromise installs malware",
                summary=(
                    "Hackers exploited a vulnerability in GL.iNet's GoodCloud remote management "
                    "service to install malware on some customer routers and KVM devices."
                ),
                sources=(
                    sh.Source(
                        url="https://thehackernews.com/2026/11/hackers-exploited-glinet-cloud-flaw-to.html",
                        title="Hackers Exploited GL.iNet Cloud Flaw to Install Malware on Routers and KVM Devices",
                        summary=(
                            "Hackers exploited a vulnerability in GL.iNet's GoodCloud remote "
                            "management service to install malware on some customer routers and KVM devices."
                        ),
                    ),
                ),
            ),
        ),
        anchors=frozenset({3}),
    )
    dec_same_url_report = sh.Report(
        key="2026-12-05T18-21-37Z",
        generated=at("2026-12-05T18:21:37"),
        findings=(
            sh.Finding(
                number=4,
                control_id="incident_response",
                label="GL.iNet initiated reverse-shell connections during breach response",
                summary=(
                    "GL.iNet has confirmed it initiated reverse-shell connections to customer "
                    "routers while responding to a November security breach."
                ),
                sources=(
                    sh.Source(
                        url="https://www.bleepingcomputer.com/news/security/glinet-admits-using-reverse-shells-on-routers-during-breach-response/",
                        title="GL.iNet admits using reverse shells on routers during breach response",
                    ),
                ),
            ),
        ),
        anchors=frozenset({4}),
    )
    current_report = sh.Report(
        key="2026-12-06T13-13-03Z",
        generated=at("2026-12-06T13:13:03"),
        findings=(
            sh.Finding(
                number=6,
                control_id="incident_response",
                label="GL.iNet reverse-shell connections initiated during breach response",
                summary=(
                    "GL.iNet has confirmed it initiated reverse-shell connections to customer "
                    "routers while responding to a November security breach."
                ),
                sources=(
                    sh.Source(
                        url="https://www.bleepingcomputer.com/news/security/glinet-admits-using-reverse-shells-on-routers-during-breach-response/",
                        title="GL.iNet admits using reverse shells on routers during breach response",
                        summary=(
                            "GL.iNet has confirmed it initiated reverse-shell connections to customer "
                            "routers while responding to a November security breach."
                        ),
                    ),
                ),
            ),
        ),
        anchors=frozenset({6}),
    )

    coverage = sh.current_coverage(
        current_report, [nov_report, dec_same_url_report, current_report]
    )
    assert coverage.new_findings == 0
    (finding_cov,) = coverage.findings
    assert finding_cov.sources[0].earlier.report.key == "2026-12-05T18-21-37Z"
    assert len(finding_cov.related) == 1
    rel = finding_cov.related[0]
    assert rel.report.key == "2026-11-23T12-23-12Z"
    assert rel.finding.number == 3
    assert rel.finding.control_id == "third_party_risk"
    assert rel.basis == "inferred_30d_thread"
    assert rel.days_apart == 13
    assert rel.shared_terms == ("GL.iNet",)

    html = sh.earlier_coverage_html(
        current_report, [nov_report, dec_same_url_report, current_report]
    )
    assert "Related earlier coverage within 30 days" in html
    assert 'href="archive/2026-11-23T12-23-12Z/#finding-3"' in html
    assert "GL.iNet GoodCloud remote management service compromise installs malware" in html
    assert "Third-party risk" in html and "Incident response" in html
    assert "13 days earlier" in html
    assert "distinct source" in html
    assert "GL.iNet" in html
    assert "Past 30 days" not in html
    # Exact same-URL citation remains intact and separated from related coverage.
    assert 'href="archive/2026-12-05T18-21-37Z/#finding-4"' in html
    assert (
        html.index('<ol class="history-findings">')
        < html.index("Related earlier coverage within 30 days")
        < html.index("Compared with the")
    )


def test_earlier_coverage_abstains_past_30_days_and_on_generic_security_terms():
    sh = history_module()
    too_old = sh.Report(
        key="2026-11-05T12-00-00Z",
        generated=at("2026-11-05T12:00:00"),
        findings=(
            sh.Finding(
                number=1,
                control_id="third_party_risk",
                label="GL.iNet cloud flaw affects customer routers",
                summary="GL.iNet confirmed hackers exploited routers.",
                sources=(
                    sh.Source(
                        url="https://news.example.test/old-glinet",
                        title="Hackers exploit GL.iNet cloud flaw on routers",
                    ),
                ),
            ),
        ),
        anchors=frozenset({1}),
    )
    generic_recent = sh.Report(
        key="2026-11-25T12-00-00Z",
        generated=at("2026-11-25T12:00:00"),
        findings=(
            sh.Finding(
                number=2,
                control_id="vulnerability_management",
                label="Hackers exploit cloud flaw to install malware on routers and devices",
                summary="Critical vulnerability in cloud remote management service during active breach.",
                sources=(
                    sh.Source(
                        url="https://news.example.test/generic-router",
                        title="Hackers exploit cloud flaw to install malware on routers and devices",
                    ),
                ),
            ),
        ),
        anchors=frozenset({2}),
    )
    current = sh.Report(
        key="2026-12-06T12-00-00Z",
        generated=at("2026-12-06T12:00:00"),
        findings=(
            sh.Finding(
                number=1,
                control_id="incident_response",
                label="GL.iNet reverse-shell connections initiated during breach response",
                summary="GL.iNet initiated reverse-shell connections to customer routers during breach response.",
                sources=(
                    sh.Source(
                        url="https://news.example.test/current-glinet",
                        title="GL.iNet admits using reverse shells on routers during breach response",
                    ),
                ),
            ),
            sh.Finding(
                number=2,
                control_id="monitoring",
                label="Hackers exploit cloud flaw in critical router devices during breach response",
                summary="Security users warned as active attacks confirm critical vulnerability.",
                sources=(
                    sh.Source(
                        url="https://news.example.test/generic-followup",
                        title="Hackers exploit cloud flaw in critical router devices during breach response",
                    ),
                ),
            ),
        ),
        anchors=frozenset({1, 2}),
    )
    coverage = sh.current_coverage(current, [too_old, generic_recent, current])
    assert all(row.related == () for row in coverage.findings)
    html = sh.earlier_coverage_html(current, [too_old, generic_recent, current])
    assert "Related earlier coverage within 30 days" not in html


def test_earlier_coverage_supports_same_cve_and_cites_prior_source_bases():
    sh = history_module()
    prior = sh.Report(
        key="2026-12-01T12-00-00Z",
        generated=at("2026-12-01T12:00:00"),
        findings=(
            sh.Finding(
                number=1,
                control_id="vulnerability_management",
                label="TeamCity server exposes build agents",
                sources=(
                    sh.Source(
                        url="https://news.example.test/teamcity-initial",
                        title="Initial TeamCity advisory",
                        cves=("CVE-2026-136858",),
                    ),
                ),
            ),
            sh.Finding(
                number=2,
                control_id="governance",
                label="Initial infrastructure disruption notice",
                sources=(
                    sh.Source(
                        url="https://news.example.test/disruption-initial",
                        title="Initial disruption report",
                    ),
                ),
            ),
        ),
        anchors=frozenset({1, 2}),
    )
    current = sh.Report(
        key="2026-12-05T12-00-00Z",
        generated=at("2026-12-05T12:00:00"),
        findings=(
            sh.Finding(
                number=1,
                control_id="change_management",
                label="TeamCity build agents hijacked",
                sources=(
                    sh.Source(
                        url="https://example.com/teamcity-followup",
                        title="Follow-up TeamCity exploitation",
                        cves=("CVE-2026-136858",),
                    ),
                ),
            ),
            sh.Finding(
                number=2,
                control_id="incident_response",
                label="Root-cause update for infrastructure disruption",
                sources=(
                    sh.Source(
                        url="https://example.com/disruption-followup",
                        title="Root-cause update",
                        referenced_urls=("https://news.example.test/disruption-initial#details",),
                    ),
                ),
            ),
        ),
        anchors=frozenset({1, 2}),
    )
    coverage = sh.current_coverage(current, [prior, current])
    by_num = {row.finding.number: row.related for row in coverage.findings}
    assert by_num[1][0].basis == "same_cve"
    assert by_num[1][0].shared_terms == ("CVE-2026-136858",)
    assert by_num[2][0].basis == "cites_prior_source"
    assert by_num[2][0].shared_terms == ("https://news.example.test/disruption-initial",)
    html = sh.earlier_coverage_html(current, [prior, current])
    assert "Shared CVE coverage (30d)" in html
    assert "Cited prior coverage (30d)" in html


def test_real_dec6_build_connects_glinet_finding_to_nov23_third_party_risk(monkeypatch):
    namespace = builder_namespace()
    dec6_dir = namespace["ARCHIVE_DIR"] / "2026-12-06T13-13-03Z"
    markdown = namespace["read_text"](dec6_dir / "report.md")
    template = namespace["read_text"](namespace["INDEX_HTML"])
    monkeypatch.setitem(
        namespace["expected_outputs"].__globals__,
        "EVIDENCE_MANIFEST",
        dec6_dir / "evidence-manifest.json",
    )
    history = json.loads(namespace["PUBLICATION_HISTORY"].read_text(encoding="utf-8"))
    outputs = namespace["expected_outputs"](markdown, template, None, history)
    page = outputs[namespace["INDEX_HTML"]]
    block = page.split('aria-labelledby="earlier-coverage-title"')[1].split(PROVENANCE)[0]

    assert "Related earlier coverage within 30 days" in block
    assert 'href="archive/2026-11-23T12-23-12Z/#finding-3"' in block
    assert "GL.iNet GoodCloud remote management service compromise installs malware" in block
    assert "Third-party risk" in block
    assert "Incident response" in block
    assert "13 days earlier" in block
    # Unrelated findings must not receive spurious related-thread matches.
    related_part = block.split("Related earlier coverage within 30 days", 1)[1]
    assert "Cryptography weaknesses confirmed by AI researchers" not in related_part
    assert "Autonomous artificial intelligence" not in related_part
    assert "Ping Identity PingIDM added to CISA KEV catalog" not in related_part
    assert "ForgeRock" not in related_part
    assert "OpenEMR" not in related_part
    assert "Azure" not in related_part
