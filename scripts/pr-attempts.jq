# Count both comment channels and every re-run, including cancelled attempts.
[.[] | .workflow_runs[] | select(.display_title == ("OpenCode PR #" + env.NUMBER))] as $runs
| if any($runs[]; (.id | tostring) == env.GITHUB_RUN_ID and
                   (.run_attempt | tostring) == env.GITHUB_RUN_ATTEMPT)
  then $runs | map(
    # A queued re-run still has earlier attempts that already spent budget.
    if (.id | tostring) != env.GITHUB_RUN_ID and
       (.status | IN("queued", "pending", "waiting", "requested"))
    then .run_attempt - 1
    else .run_attempt
    end
  ) | add
  else error("Current attempt missing from Actions history")
  end
