#!/usr/bin/env bash
set +x
set -euo pipefail

# Minimal end-to-end integration script against the Python FastAPI service.
# Prereqs: Python agent running (PYTHON_URL), jq installed, and API_KEY set.

PYTHON_URL=${PYTHON_URL:-http://127.0.0.1:8081}
FEED_URL=${FEED_URL:-}

if ! command -v jq >/dev/null 2>&1; then
  echo "[ERROR] jq is required for this script" >&2
  exit 1
fi

if [[ -z "$FEED_URL" ]]; then
  echo "[ERROR] FEED_URL env var must be set to a valid RSS URL" >&2
  exit 1
fi

if [[ -z "${API_KEY:-}" ]]; then
  echo "[ERROR] API_KEY env var must be set before running sensitive checks" >&2
  exit 1
fi
if [[ "$API_KEY" == *$'\n'* || "$API_KEY" == *$'\r'* ]]; then
  echo "[ERROR] API_KEY must not contain line breaks" >&2
  exit 1
fi

# Header bytes enter curl over stdin and redirects are never followed. Ignore
# user curl configuration so it cannot enable redirection or verbose tracing.
authenticated_curl() {
  printf '%s' "$API_KEY" | jq -Rrs '"header = " + (("X-API-Key: " + .) | @json)' | \
    curl -q --config - -fsS --proto '=http,https' "$@"
}

echo "[INFO] PYTHON_URL=$PYTHON_URL"
echo "[INFO] FEED_URL=$FEED_URL"

echo "[STEP] Deep health check"
authenticated_curl --url "$PYTHON_URL/api/v1/health?deep=true" | jq .

echo "[STEP] Run GRC analysis workflow"
GEN_PAYLOAD=$(printf '%s' "$FEED_URL" | jq -Rs '{
  feed_url: ., config: {max_tokens: 4000, focus_areas: ["governance", "compliance", "risk"]}
}')

GEN_RESP=$(authenticated_curl -X POST --url "$PYTHON_URL/api/v1/workflow/run" \
  -H 'content-type: application/json' \
  --data "$GEN_PAYLOAD")

STATUS=$(printf '%s' "$GEN_RESP" | jq -r '.status // empty')
ANALYSIS_MODE=$(printf '%s' "$GEN_RESP" | jq -r '.metadata.analysis_mode // empty')
COUNT=$(printf '%s' "$GEN_RESP" | jq -r '(.articles // []) | length')
echo "[INFO] Workflow status: ${STATUS:-unknown} (analysis_mode: ${ANALYSIS_MODE:-unknown})"

if [[ "$STATUS" != "completed" ]]; then
  echo "[ERROR] Workflow did not complete successfully" >&2
  exit 1
fi

echo "[SUCCESS] Completed GRC workflow with $COUNT analyzed articles"
