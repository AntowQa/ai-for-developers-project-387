#!/bin/bash
set -euo pipefail

limit=$1
shift
# Only GNU timeout's own diagnostics can confirm that it sent a signal.
# Keep the agent's stderr on the runner and its JSON on stdout.
log=$(mktemp)
trap 'rm -f "$log"' EXIT
LC_MESSAGES=C timeout --verbose --kill-after=20s "$limit" \
  bash -c 'exec "$@" 2>&3 3>&-' _ "$@" 3>&2 2>"$log" || {
  code=$?
  cat "$log" >&2
  if grep -q '^timeout: sending signal ' "$log"; then
    echo 'reason=timeout' >> "$GITHUB_OUTPUT"
  fi
  exit "$code"
}
