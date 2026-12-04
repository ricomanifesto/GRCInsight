# Developer Guide

This guide summarizes local environment setup, direct report generation, FastAPI development, and verification commands.

## Prerequisites
- Python 3.11 and [`uv`](https://docs.astral.sh/uv/)
- Node.js 24+ (for generated-site renderer validation and `publication/` tests)
- `jq` and `curl` (for the local FastAPI smoke check)

## Environment Variables

- `OPENROUTER_API_KEY`: required for model-backed analysis and report generation.
- `LLM_MODEL`: server-owned OpenRouter model route (default `openrouter/nvidia/nemotron-3-ultra-550b-a55b:free`).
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
  --model "${LLM_MODEL:-openrouter/nvidia/nemotron-3-ultra-550b-a55b:free}" \
  --max-tokens 8000 \
  --focus-areas governance compliance risk \
  --output report-data.json
```

## Run the FastAPI Service Locally

```bash
cd agent
uv sync --locked
uv run uvicorn main:app --reload --host 127.0.0.1 --port 8081
```

## Tests and Checks

A `Makefile` provides the standard verification commands:

```bash
# Full repository validation (Python tests, ruff, black, ty, and site checks)
make check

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
- Default model is `openrouter/nvidia/nemotron-3-ultra-550b-a55b:free`.
- Scheduled and event-driven report generation runs directly inside `.github/workflows/generate-report.yml` via `scripts/generate_report.py`.
