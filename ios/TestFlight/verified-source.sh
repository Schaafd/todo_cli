#!/bin/bash
set -euo pipefail

# The release commit may add operator notes or packaging after device tests.
# Require the same app, CLI, tests, Xcode project and test workflow.
runs=$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows/task-zen.yml/runs?branch=codex%2Ftask-zen&event=push&status=success&per_page=50" \
  --jq '.workflow_runs[] | select(.head_branch == "codex/task-zen") | "\(.head_sha) \(.id)"')
while read -r sha run; do
  [[ "$sha" =~ ^[0-9a-f]{40}$ && "$run" =~ ^[0-9]+$ ]] || continue
  git merge-base --is-ancestor "$sha" HEAD || continue
  if git diff --quiet "$sha" HEAD -- . ':(exclude)ios/TestFlight/**' \
      ':(exclude).github/workflows/task-zen-testflight.yml' ':(exclude)ios/TaskZenGuide/**' \
      ':(exclude)ios/.gitignore' ':(exclude)ios/README.md' ':(exclude)README.md'; then
    echo "App and tests match $sha."
    echo "Verified against [iPhone and Duo run $run]($GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$run)." >> "$GITHUB_STEP_SUMMARY"
    exit 0
  fi
done <<< "$runs"
echo "::error::No matching successful Task Zen push run. Test this source on both iPhones first."
exit 1
