# Developer Guide

This guide summarizes local environment setup, direct report generation, FastAPI development, and verification commands.

## Prerequisites
- Python 3.11 and [`uv`](https://docs.astral.sh/uv/)
- Node.js 24 with npm, Git and Make
- `jq` and `curl` (for the local FastAPI smoke check)

## Environment Variables

- `OPENROUTER_API_KEY`: required for model-backed analysis and report generation.
- `LLM_MODEL`: server-owned OpenRouter model route (default `openrouter/nvidia/nemotron-3.5-lightning:free`).
- `GRC_ANALYSIS_FALLBACK_MODEL` and `GRC_REPORT_FALLBACK_MODEL` control the direct CLI and scheduled workflow independently per stage. With Lightning, an unset or blank value permits one paid DeepSeek request on DigitalOcean. The workflow selects it first for report plans and after a confirmed rejection for analysis. Set `GRC_STAGE_ROUTING=off` to restore rejection-only selection on both stages ($0.17 per stage, $0.34 per run across both stages). Set each to `openrouter/z-ai/glm-5.3:free`, `openrouter/nvidia/nemotron-3-ultra-550b-a55b:free` or `off` for primary-only retries to avoid paid chat backups. See [price controls](verification-and-contracts.md#provider-price-controls-model-profiles-and-generation-admission).
- `GRC_RELEVANCE_MODE`: optional article-relevance pilot (`off`, `shadow`, or `enabled`; application default `off`).
- `GRC_RELEVANCE_MIN_PROBABILITY`: finite float in `[0.5, 1.0]` (default `0.95`).
- `GRC_RELEVANCE_TIMEOUT_SECONDS`: finite float in `(0, 10.0]` (default `4`).
- `API_KEY`: required only when calling protected routes on the local FastAPI service via `X-API-Key` (including `/api/v1/health?deep=true` and `/api/v1/workflow/run`). Shallow health (`/api/v1/health`) remains public without it.
- `CORS_ALLOWED_ORIGINS`: optional comma-separated list of explicit HTTP(S) origins for the FastAPI service.

## Run Direct Report Generation

Generate `report-data.json` directly with the Python CLI:

```bash
uv sync --locked --project agent
uv run --project agent python scripts/generate_report.py \
  --feed-url "https://sentrydigest.ricomanifesto.com/feed.xml" \
  --model "${LLM_MODEL:-openrouter/nvidia/nemotron-3.5-lightning:free}" \
  --max-tokens 8000 \
  --output report-data.json
```

Add `--focus-areas "third-party assurance" "audit evidence"` to replace the configured
focus areas in the analysis prompt and the relevance request for one report. API requests
take the same list in `config.focus_areas`. Without it, or with an empty list, both use
`analysis_focus_areas` from the settings, as scheduled runs do. A list holds at most
16 areas, each one printable line of up to 128 characters.

## Run the FastAPI Service Locally

```bash
cd agent
uv sync --locked
uv run uvicorn main:app --reload --host 127.0.0.1 --port 8081
```

## Tests and Checks

A `Makefile` provides the standard verification commands:

```bash
# Install locked dependencies and run Python, Node, site and static artifact checks
make setup
make check

# The same checks side by side (GNU Make 4 or later)
make -j4 --output-sync=target check

# Focused checks
make test-agent
make check-site
make test-static-artifact
node --test --test-concurrency=1 publication/test/*.test.js
```

## End-to-End FastAPI Smoke Check

With the Python FastAPI service running and `API_KEY` exported in the shell:

```bash
FEED_URL="https://sentrydigest.ricomanifesto.com/feed.xml" \
PYTHON_URL="http://127.0.0.1:8081" \
make e2e
```

The script performs:
- `GET /api/v1/health?deep=true`
- `POST /api/v1/workflow/run`

## Notes
- Default model is `openrouter/nvidia/nemotron-3.5-lightning:free`.
- Scheduled and event-driven report generation runs directly inside `.github/workflows/generate-report.yml` via `scripts/generate_report.py`.
