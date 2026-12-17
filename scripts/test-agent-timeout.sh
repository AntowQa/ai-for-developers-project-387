#!/bin/bash
set -euo pipefail

GITHUB_OUTPUT=$(mktemp)
export GITHUB_OUTPUT
trap 'rm -f "$GITHUB_OUTPUT"' EXIT

test "$(bash scripts/run-agent.sh 5s printf '%s' 'agent output')" = 'agent output'
for code in 124 137; do
  # A child can exit with the same status and even print a similar diagnostic.
  status=0
  bash scripts/run-agent.sh 5s bash -c 'echo "timeout: sending signal TERM" >&2; exit "$1"' _ "$code" 2>/dev/null || status=$?
  test "$status" = "$code"
  test ! -s "$GITHUB_OUTPUT"
done

status=0
bash scripts/run-agent.sh 0.1s sleep 5 2>/dev/null || status=$?
test "$status" = 124
test "$(cat "$GITHUB_OUTPUT")" = 'reason=timeout'
