# Count both comment channels and every re-run, including cancelled attempts.
[.[] | .workflow_runs[] | select(.display_title == ("OpenCode PR #" + env.NUMBER))] as $runs
| if any($runs[]; (.id | tostring) == env.GITHUB_RUN_ID and
                   (.run_attempt | tostring) == env.GITHUB_RUN_ATTEMPT)
  then $runs | map(.run_attempt) | add
  else error("Current attempt missing from Actions history")
  end
