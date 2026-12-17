#!/bin/bash
set -euo pipefail

# The agent can write finding.md, but cannot change the command or its destination.
test "$STATUS" = missing
test -z "$PREVIOUS"
grep -q '[^[:space:]]' finding.md
# A second invocation in this run must fail before contacting GitHub.
mkdir publication
{
  printf '%s\n\n' "$MARKER"
  printf 'Календарь звонков — %s. HTTP 200, проверка `meta-description` вернула `missing`.\n\n' "$APP_URL"
  cat finding.md
  printf '\n\n[Запуск аудита](%s), артефакт `booking-audit-%s`.\n' "$RUN_URL" "$GITHUB_RUN_ATTEMPT"
} > publication/body.md
gh issue create --label needs-triage --title 'На странице записи нет непустого meta description' \
  --body-file publication/body.md
