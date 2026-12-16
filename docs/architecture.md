# From a feed item to a control review

Each report ships with an evidence manifest.
To trace a finding, start with its source link in [the report](../site/index.md).
Find the matching source in [the manifest](../site/evidence-manifest.json).
The article URL identifies the source. The dated SentryDigest link identifies
the issue that supplied it. A control area can cover many unrelated events.

## Select evidence

[Generate Report](../.github/workflows/generate-report.yml) checks whether the
input is eligible for generation before calling [the CLI](../scripts/generate_report.py).
The CLI calls the [Python workflow](../agent/core/workflow.py) directly.
The [FastAPI app](../agent/main.py) can run separately for local development.

The workflow reads the feed, enriches articles and combines local entity and
risk signals with model selections. It builds a bounded list of sources.
A citation points to a position in this list, even when two articles share a URL.
[Article evidence](../agent/core/article_evidence.py) captures text for quote checks.
[Prior coverage](../agent/core/prior_coverage.py) supplies context for recurring topics.
Only current evidence can support a new citation.

## Decide whether to replace the report

The CLI writes the outcome to `report-data.json`. Check `status` first.
For a completed run, `metadata.analysis_mode` explains the next step.

| Mode | What happened | What to inspect |
| --- | --- | --- |
| `unchanged` | Selected evidence matched the current manifest. The workflow skipped report synthesis. | Evidence comparison in `_matches_current_manifest`. |
| `fallback` | The workflow kept the previous report. | The refusal category in [publication state](../site/publication-state.json) when retention was recorded. |
| `model` | A candidate reached the publication checks. | Requested and resolved model, source issue, plan and citations. |

The [plan renderer](../agent/core/report_plan.py) validates the structured
findings and renders the report text. The [composer](../scripts/compose_site_report.py)
checks the candidate and writes `site/index.md` and `site/evidence-manifest.json`.
See the [decision record](decisions.md) for why these files travel together.

## Build and release

[The site builder](../scripts/build_site.py) snapshots the pair with
`--archive-current` and renders the [public files](../site/README.md).
When the workflow retains an earlier report, it can still update the publication
history. Check the event outcome before treating a newer timestamp as a new report.

Run `make check-site` to reproduce the site and check provenance and rendering.
[Publish Production](../.github/workflows/publish-production.yml) releases
the committed site through the [publication kit](../publication/README.md).
Use the kit's origin checks to confirm what readers received.
