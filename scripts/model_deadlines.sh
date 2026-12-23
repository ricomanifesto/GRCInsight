#!/usr/bin/env bash
# Keep generation state outside site/. Stage it only as part of an existing update.
set -euo pipefail
state=.github/model-deadlines.json
base="$RUNNER_TEMP/model-deadlines.json"
next="$RUNNER_TEMP/next-model-deadlines.json"

case "$1" in
  read)
    # A queued workflow's event checkout may predate the previous publication.
    git fetch --quiet origin main
    if ! git show "origin/main:$state" > "$base"; then
      # No trusted starting state. Do not divert or replace a missing file.
      rm -f "$base"
    fi
    ;;
  stage)
    [[ -f "$base" && -f "$next" ]] || exit 0
    # Run after every rebase, including automatic conflict resolution. Never
    # carry an older generation's decision across an intervening state change.
    if git show "origin/main:$state" | cmp -s - "$base"; then
      cp "$next" "$state"
      git add -- "$state"
    else
      git restore --source=origin/main --staged --worktree -- "$state"
    fi
    ;;
  *) exit 2 ;;
esac
