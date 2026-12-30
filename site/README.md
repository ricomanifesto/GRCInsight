# GRCInsight Static Site

`site/` is the exact static artifact the publication workflow releases to the Vercel-served production origin. The current report and every archive page are rendered before deployment, so the evidence remains readable when JavaScript is unavailable. Browser JavaScript adds the contents index and an optional dark theme. It preserves the pre-rendered report and only fetches Markdown when that report is absent. Reloading the page obtains a newer publication.

Generated report files should be changed through the publication scripts, not edited by hand.

Publication event times come from `python3 scripts/publication_state.py timestamp`, which emits UTC with six fractional digits and a `Z` suffix. The generation workflow captures this value once after successful composition and reuses it through push retries. The chronology guard still rejects an event earlier than its report; it never rounds report times or advances an older event to bypass a newer publication.

## Files

| Path | Purpose |
|---|---|
| `index.md` | Current generated report. |
| `index.html` | Pre-rendered current report, its earlier-coverage block, alternate discovery links (`/index.md`, `/llms.txt`), and page shell. |
| `llms.txt` | Concise machine-context index describing GRCInsight's control scope, `report_plan` v7 grounding boundaries, machine endpoints, latest 10 archived Markdown issues, and sibling portfolio `/llms.txt` endpoints. |
| `evidence-manifest.json` | Source titles and URLs, CVE coverage, model identity, and the dated SentryDigest issue for the current report. |
| `current-findings.json` | Machine-readable schema v1 summary of the current report's UTC date, active control areas, finding count, and canonical `reporting-identity-v1` fragments for cited sources. |
| `control-trends.json` | Machine-readable schema v1 30-day control-area source velocity, prior-window comparison, and UTC coverage disclosure across comparable v5/v6/v7 reports. |
| `archive/` | Dated Markdown, evidence manifests, pre-rendered report pages, and an index with 30-day control-area activity and sources by control. |
| `publication-state.json` | Latest publish or retention outcome. |
| `publication-history.json` | Newest-first journal of up to 30 terminal outcomes. |
| `publication-history/` | Human-readable version of that journal. |
| `robots.txt` | Crawler discovery rules allowing indexing and advertising the canonical `sitemap.xml` URL. |
| `sitemap.xml` | Sitemaps 0.9 index listing the canonical root routes and up to 30 rolling daily-representative archive editions (newest UTC timestamp per day). |
| `static/renderer.js` | Shared Markdown-to-report-card renderer and URL sanitizer. |
| `static/app.js` | Optional navigation, date, and theme enhancements. |
| `static/style.css` | Editorial report layout, responsive tables, and print styles. The build copies it into the home, archive index and publication history pages, so rebuild after editing it. |

## Publication Path

`scripts/compose_site_report.py` accepts a completed stored report and creates `index.md` plus `evidence-manifest.json`. It refuses fallback reports, mismatched source or model records, and citations that were not in the analyzed article set.

`scripts/build_site.py --archive-current` snapshots the current Markdown and evidence manifest, then rebuilds the current page, `llms.txt`, `robots.txt`, `sitemap.xml`, `current-findings.json`, `control-trends.json`, archive, publication history, and related navigation. `scripts/check_site_report.py` validates `llms.txt`, `robots.txt`, `sitemap.xml`, `current-findings.json`, and `control-trends.json`.

The build also derives the earlier-coverage block, the archive's 30-day control-area activity and sources-by-control section, and `control-trends.json` (`scripts/source_history.py`) from archived reports whose contract v5, v6, or v7 plan reproduces their published text. Sources are deduplicated by canonical URL with first-citation provenance across comparable history; older reports are not compared. If the optional HTML view projection fails during a build those HTML blocks are omitted, while `scripts/check_site_report.py` enforces `control-trends.json` schema and archive consistency on the published site. Archived Markdown and manifests are never rewritten.

`static/renderer.js` is used by both the build and the browser. The controller in `static/app.js` does not contain a second Markdown implementation.

## Review map

The builder validates each contract v5 report against its own manifest before projecting a review map. Finding grouping and order are shared with the report composer; labels and inferred priorities come from the existing catalog. The renderer groups these entries by control and assigns matching static anchors to their evidence headings. Identical findings retain one target with every source citation. Legacy, absent or mismatched plans omit the map; publication evidence checks remain independent and unchanged.

The map is rendered in HTML for current and eligible archived reports. No model request or browser manifest fetch is needed. Historical Markdown and manifests are unchanged. Counts describe displayed findings, and priorities remain inferences rather than quantified risk.

## Checks

```bash
make check-site
```

This runs three checks:

- `scripts/build_site.py --check` fails when committed HTML, `llms.txt`, `robots.txt`, `sitemap.xml`, `current-findings.json`, or `control-trends.json` differs from its Markdown and JSON inputs.
- `scripts/check_site_report.py` checks model and source provenance, `llms.txt` machine-context rules, `robots.txt` and `sitemap.xml` discovery rules, `current-findings.json` and `control-trends.json` schema and consistency, citations, archives, publication state, pre-rendering, prose rules, public identity, and interactions.
- `scripts/check_site_renderer.py` runs the shared renderer under Node and checks URL sanitization, report sections, provenance, and Markdown edge cases.

The legacy GitHub Pages workflow that ran this gate and deployed `site/` is disabled; production publication is described in [`../publication/README.md`](../publication/README.md).
