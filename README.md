# GRCInsight

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/images/logo-lockup-dark.png">
    <img src="assets/images/logo-lockup-light.png" alt="GRCInsight" width="440">
  </picture>
</div>

GRCInsight reads security news and publishes a report for governance, risk, and compliance review.

**[Read the latest GRC report](https://grcinsight.ricomanifesto.com/)**

## What the Report Shows

- The source event and why it may matter for control assurance, accountability, and audit evidence.
- The control area, inferred review priority, accountable owner, and ISO/IEC 27001:2022 and NIST CSF 2.0 reference controls for each finding.
- Evidence links back to the original article and the dated [SentryDigest](https://github.com/ricomanifesto/SentryDigest) issue.
- Suggested review triggers, evidence requests, and follow-up actions.
- The model, source receipts, and machine-readable metadata (`/index.md`, `/llms.txt`, `/current-findings.json`, `/evidence-manifest.json`) used to create the report.

The site keeps dated reports and a [publication history](https://grcinsight.ricomanifesto.com/publication-history/) of recorded publication and retention outcomes. Runs that fail before either outcome is recorded do not appear in that history.

The reading view renders a review map below the executive summary whenever a contract v5 or v6 plan reproduces the report, grouping deduplicated findings by control area and linking each row to its supporting evidence and decision trigger. Root HTML also advertises `<link rel="alternate">` discovery to `/index.md` (the Markdown twin) and `/llms.txt` (the concise machine-context index for agents and sibling portfolio consumers).

**Earlier coverage** on the current report shows which findings cite a source that no earlier comparable report cited, and links every other source to the archived finding that first cited it, with the control it was filed under there. The [archive](https://grcinsight.ricomanifesto.com/archive/#sources-by-control) lists **sources by control** for the 30 days up to the current report: each distinct source URL cited under a control is listed once, linked to its first citation. Only archived reports whose contract v5 or v6 plan reproduces their published text are compared, so "first cited" means first in that comparable history, not first anywhere. Older reports are listed but not compared, and the archive states which UTC intervals have no comparable report; nothing is known about those intervals from the site, and a control is a topic, not one event.

## How It Works

Trace a finding through the [report architecture](docs/architecture.md) or see the [design decisions](docs/decisions.md) behind citations and archive comparisons. To report a vulnerability, follow the [security policy](SECURITY.md).

1. After generation admission, `.github/workflows/generate-report.yml` runs `scripts/generate_report.py` directly inside the GitHub Actions runner to fetch RSS articles, filter for GRC relevance, look up bounded prior-archive context (`--archive-dir site/archive`), and ask the configured OpenRouter model to compose a structured `report_plan` v6 report.
2. Article analysis follows the [TEXT row contract](docs/analysis-text-contract.md) (with an optional Jev relevance selection pilot in production) while keeping local entity and risk signals active.
3. Report generation uses direct-quote grounding against retained article receipts, publisher-metadata effective dates for supported FederalRegister.gov rules, and deterministic whole-report rendering from `agent/core/report_plan.py`.
4. The workflow evaluates `report-data.json` for model identity, source issue provenance, citations, and analysis mode. Only a model-backed report with complete source and model records is published; a completed fallback-mode report keeps the last verified report and records a short refusal category.
5. `scripts/build_site.py` builds the pre-rendered current page, `site/llms.txt`, `site/current-findings.json`, dated archive views, and publication-history page. The publication workflow then releases that committed `site/` tree to the production origin served by Vercel.

For full details on the Jev relevance selection policy, `report_plan` v6 grounding checks, article-evidence receipts, bounded 30-report prior-archive orientation, and static-artifact admission rules, see [Verification and Contracts](docs/verification-and-contracts.md). Stable article links shared with SentryDigest and SentryInsight follow SentryDigest's [reporting identity contract](https://github.com/ricomanifesto/SentryDigest/blob/main/contracts/README.md).

## Run It Locally

Use Python 3.11, [uv](https://docs.astral.sh/uv/), Node.js 24 with npm, Git and Make. From the repository root, install the locked dependencies and run the [checks](#checks) without model credentials.

```bash
make setup
make check
```

### Generate a report or run the API

Report generation fetches live sources and can incur inference charges. See the [Python workflow](agent/README.md) and [developer guide](docs/DEVELOPER.md) for configuration. For the local FastAPI service below, copy `.env.example` to `agent/.env` and set `API_KEY` to a random value.

For model-backed analysis, set:

```bash
export OPENROUTER_API_KEY=...
export LLM_MODEL=openrouter/nvidia/nemotron-3.5-lightning:free
```

Run the direct report generation CLI from the repository root:

```bash
uv sync --locked --project agent
uv run --project agent python scripts/generate_report.py \
  --feed-url https://sentrydigest.ricomanifesto.com/feed.xml \
  --model "$LLM_MODEL" \
  --max-tokens 8000 \
  --archive-dir site/archive \
  --output report-data.json
```

**The production workflow normally pays for the first report plan.** With the default Lightning configuration, analysis starts on free Lightning and the initial plan goes directly to DeepSeek. The standalone command retains Lightning first for both stages. Set the repository variable `GRC_STAGE_ROUTING=off` to restore that behavior in the workflow. Explicit stage controls take precedence.

Two consecutive saved primary timeouts on distinct admissions within 24 hours divert that stage for six hours. Analysis then uses the paid route, or report planning uses free Lightning. The next ordinary attempt after cooldown tests the original route once. The workflow never retries an ambiguous paid failure. [Routing limits and state persistence](docs/verification-and-contracts.md#provider-price-controls-model-profiles-and-generation-admission) describe when these observations can be incomplete.

The paid route is `deepseek/deepseek-v4.1-flash-1214` through OpenRouter, restricted to DigitalOcean with zero data retention required and data collection denied. The paid budget is $0.17 per stage, up to $0.34 across both stages per run. The separate relevance pilot has its own costs.

- `GRC_ANALYSIS_FALLBACK_MODEL` controls article analysis.
- `GRC_REPORT_FALLBACK_MODEL` controls the initial report plan. A correction stays on Lightning.

Set these independently in the environment or the matching GitHub repository variables. An unset or blank value permits the paid route for that stage. To keep both stages on free models, set **both** variables to `openrouter/z-ai/glm-5.3:free`, `openrouter/nvidia/nemotron-3-ultra-550b-a55b:free` or `off` for primary-only retries. Other primary models have no automatic backup and reject explicit alternate models.

When Lightning starts a stage with a configured backup, the backup replaces the retry only when HTTP 429 or 503 matches the integer code in a single error object. A second field alongside the error, unrecognized error metadata, conflicting signals, usage or partial output disqualifies the response. Timeouts and ambiguous failures stop the stage without a retry. Only Lightning can use the extended 32,000-token report allowance. All alternates use the base limit (at most 16,000 tokens), must return their exact model identity and must pass the same evidence checks.

Inspect `metadata.route_provenance.attempts` in `report-data.json` for the selected model and outcome by purpose. A confirmed rejection records `provider_rate_limit` or `provider_unavailable`. If the alternate fails, the workflow retains the last verified report.

Or start the local Python FastAPI service:

```bash
cd agent
uv sync --locked
uv run uvicorn main:app --host 127.0.0.1 --port 8081 --reload
```

Protected FastAPI routes require the `X-API-Key` header matching `API_KEY`. Direct CLI runs, shallow health checks, and the static public site do not require `API_KEY`.

RSS feeds and optional publisher-page enrichment accept HTTP or HTTPS on their default ports with no URL credentials, public unicast DNS/redirect targets only, at most three redirects, and uncompressed responses (up to 2 MiB per feed and 64 KiB per enriched page, 50 articles max, 30-second total enrichment budget). Scheduled generation in `.github/workflows/generate-report.yml` passes the public SentryDigest feed (`https://sentrydigest.ricomanifesto.com/feed.xml`) via `--feed-url` to `scripts/generate_report.py`.

## Agentic Evaluations

Self-contained offline task packages under `evals/tasks/` verify GRCInsight's direct-quote grounding, metadata-only effective dates, batch retention discipline, and machine-surface archive comprehension using a zero-dependency standard-library harness (`evals/task_harness.py`) with separate `no-network` verifiers.

- `evals/tasks/grc-quote-and-effective-date-grounding/`: Tests HTML-tokenized quote extraction, `"Unknown"` effective dates whenever primary publisher metadata `effective_on` is `null`, ISO/IEC 27001:2022 and NIST CSF 2.0 control catalog conformance, `keep-uncertain-v2` zero-drop handling on all-uncertain batches, promotional virtual-event exclusion, and fail-closed `not-published` retention on noise-only batches.
- `evals/tasks/grc-archive-coverage-agent/`: Consumer-agent comprehension task over frozen `llms.txt`, `current-findings.json`, `evidence-manifest.json`, and 30-day archive history checking sources-by-control first citations across comparable v5/v6 reports, conditional review-aid framing for reference controls, and explicit reporting of unmeasured UTC interval gaps.

```bash
python3 -m evals.task_harness lint evals/tasks/grc-quote-and-effective-date-grounding
python3 -m evals.task_harness oracle evals/tasks/grc-quote-and-effective-date-grounding --output /tmp/grc-grounding-trial
python3 -m evals.task_harness regrade evals/tasks/grc-quote-and-effective-date-grounding --trial /tmp/grc-grounding-trial --output /tmp/grc-grounding-regrade
python3 -m evals.task_harness lint evals/tasks/grc-archive-coverage-agent
python3 -m evals.task_harness oracle evals/tasks/grc-archive-coverage-agent --output /tmp/grc-archive-trial
```

The harness also supports blind A/B preference capture (`pair`, `prefer`, `tune-rubric`) and single-lever assembly ablation checks (`ablation`). All files under `evals/` remain outside `site/` and are excluded from the published static artifact.

## Checks

`make check` runs the Python and Node tests, lint, formatting, type checks and static artifact checks. It enforces coverage thresholds for the Python report service and the Node schedule preflight. Site checks verify generated files against their inputs, trace citations to the analyzed sources and check archive and publication state.

To narrow a failure, run the relevant target.

| Command | Scope |
| --- | --- |
| `make test-agent` | Python report workflow and API |
| `make check-site` | Committed site, evidence, renderer and publication kit parity |
| `make test-static-artifact` | Script tests including artifact assembly and serving |
| `make check-node` | Static analysis and schedule preflight coverage |
| `npm test` | Publication and schedule preflight tests |

CI runs `make audit` separately. It needs network access for npm dependency advisories.

Offline relevance replay, sample-size design (`scripts/evaluation_design.py`), and static-artifact build acceptance (`scripts/build_static_artifact.py`) are documented in [docs/verification-and-contracts.md](docs/verification-and-contracts.md).

## Deployment and Publishing

- [Verification and contracts](docs/verification-and-contracts.md)
- [Developer guide](docs/DEVELOPER.md)
- [Article analysis TEXT contract](docs/analysis-text-contract.md)
- [Static-site contract](site/README.md)
- [Publication kit](publication/README.md)

`.github/workflows/generate-report.yml` runs after a SentryDigest dispatch, daily at 13:00 UTC, or by manual trigger. A zero-token `preflight` job (`scripts/check_schedule_preflight.mjs`) runs first so scheduled backup triggers skip Python setup and model execution whenever SentryDigest's live release digest has already settled in `publication-admission`, failing open on any uncertainty or unresolved invocation. When generation runs, after validating `OPENROUTER_API_KEY` and runtime settings and passing generation admission via `publication/cli.js admit`, it executes `scripts/generate_report.py` directly inside the GitHub Actions runner with `--archive-dir site/archive` and `--current-manifest site/evidence-manifest.json` (when present) and a 16,000-token allowance for analysis. Free Lightning allows 32,000 tokens for the report plan, including reasoning. Other routes retain the 16,000-token limit. Generative report synthesis is skipped cleanly when no GRC-relevant articles or primary regulatory sources survive analysis (recording a `report_quality` retention) or when the selected GRC evidence canonically matches `site/evidence-manifest.json` (recording an `unchanged` completion without churn). Unowned OpenRouter routes disable provider fallbacks and enforce zero-price ceilings (rejecting `:online` and `@preset/` modifiers); the Argon profile remains restricted to offline rehearsal.

`.github/workflows/publish-production.yml` releases the committed `site/` tree to the production origin, https://grcinsight.ricomanifesto.com/, served by Vercel through the shared publication kit described in [publication/README.md](publication/README.md). The generation workflow calls it after a report commit; it can also be run manually. The legacy GitHub Pages workflow has been removed, and the legacy Pages address does not serve the site.
