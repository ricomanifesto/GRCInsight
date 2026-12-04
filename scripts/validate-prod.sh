#!/usr/bin/env bash
set -euo pipefail

# GRCInsight - Production Site Validation Script
# Verifies local committed site integrity and optionally checks the live static origin.

SITE_URL=${SITE_URL:-https://grcinsight.ricomanifesto.com}
CHECK_REMOTE=${CHECK_REMOTE:-false}

echo "[1/2] Running repository site checks (make check-site)..."
make check-site

if [[ "$CHECK_REMOTE" == "true" ]]; then
  for tool in curl jq; do
    if ! command -v "$tool" >/dev/null 2>&1; then
      echo "[ERROR] Missing tool: $tool" >&2
      exit 1
    fi
  done
  echo "[2/2] Checking published origin: $SITE_URL"
  for path in "/" "/index.md" "/evidence-manifest.json" "/publication-state.json" "/publication-history.json" "/archive/"; do
    url="${SITE_URL%/}${path}"
    code=$(curl -sS -o /dev/null -w '%{http_code}' "$url")
    echo "    $code $url"
    if [[ "$code" != "200" ]]; then
      echo "[ERROR] Expected HTTP 200 for $url, got $code" >&2
      exit 1
    fi
  done
else
  echo "[2/2] Skipping live origin check (set CHECK_REMOTE=true to verify $SITE_URL)"
fi

echo "[SUCCESS] Production validation passed."
