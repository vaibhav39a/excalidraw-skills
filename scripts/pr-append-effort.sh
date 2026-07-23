#!/usr/bin/env bash
# Append/refresh the "### 🤖 AI effort" block (harness.md Conventions) on an existing PR's
# body. Idempotent: replaces a previously-appended block rather than duplicating it, so it's
# safe to re-run after new commits land on the PR.
#
# Usage: scripts/pr-append-effort.sh <pr-number> [base-branch, default: main]
set -euo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
PR="${1:?usage: pr-append-effort.sh <pr-number> [base-branch]}"
BASE="${2:-main}"

TMP_BODY="$(mktemp)"
TMP_EFFORT="$(mktemp)"
trap 'rm -f "$TMP_BODY" "$TMP_EFFORT"' EXIT

gh pr view "$PR" --json body -q .body > "$TMP_BODY"
bash "$ROOT/.claude/hooks/pr-metrics.sh" "$BASE" > "$TMP_EFFORT"

python3 - "$TMP_BODY" "$TMP_EFFORT" <<'PY'
import sys
body_path, effort_path = sys.argv[1], sys.argv[2]
body = open(body_path, encoding="utf-8").read()
effort = open(effort_path, encoding="utf-8").read().strip()
# This script always appends the block last, so a prior run's block (if any) is
# everything from the heading onward -- strip it before re-appending the fresh one.
marker = "### 🤖 AI effort"
idx = body.find(marker)
if idx != -1:
    body = body[:idx].rstrip()
open(body_path, "w", encoding="utf-8").write(body + "\n\n" + effort + "\n")
PY

gh pr edit "$PR" --body-file "$TMP_BODY" >/dev/null
echo "Effort block refreshed on PR #$PR (base: $BASE)."
