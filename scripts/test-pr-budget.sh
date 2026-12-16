#!/bin/bash
set -euo pipefail
export NUMBER=7 GITHUB_RUN_ID=3 GITHUB_RUN_ATTEMPT=1
history='[{"workflow_runs":[
  {"id":3,"run_attempt":1,"display_title":"OpenCode PR #7","event":"pull_request_review_comment"},
  {"id":2,"run_attempt":4,"display_title":"OpenCode PR #70"},
  {"id":4,"run_attempt":1,"display_title":"OpenCode ignored"}
]},{"workflow_runs":[
  {"id":1,"run_attempt":1,"display_title":"OpenCode PR #7","event":"issue_comment","conclusion":"cancelled"}
]}]'
test "$(jq -ef scripts/pr-attempts.jq <<< "$history")" = 2
queued=$(jq '.[0].workflow_runs += [{"id":5,"run_attempt":1,"display_title":"OpenCode PR #7","status":"queued"}]' <<< "$history")
test "$(jq -ef scripts/pr-attempts.jq <<< "$queued")" = 2
pending=$(jq '.[0].workflow_runs[-1] |= (.status="pending" | .run_attempt=2)' <<< "$queued")
test "$(jq -ef scripts/pr-attempts.jq <<< "$pending")" = 3
rerun=$(jq '.[1].workflow_runs[0].run_attempt = 2' <<< "$history")
test "$(jq -ef scripts/pr-attempts.jq <<< "$rerun")" = 3
if GITHUB_RUN_ATTEMPT=2 jq -ef scripts/pr-attempts.jq <<< "$history" 2>/dev/null; then
  exit 1
fi
