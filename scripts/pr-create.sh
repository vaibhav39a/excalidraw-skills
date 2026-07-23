#!/usr/bin/env bash
# Wraps `gh pr create` so every AI-raised PR automatically carries the effort block
# (harness.md Conventions: "Every PR the AI raises includes an effort block"). Attaching the
# block stops being a step to remember -- it's part of the tool.
#
# Usage: identical to `gh pr create`, e.g.:
#   scripts/pr-create.sh --base main --head my-branch --title "..." --body-file body.md
set -euo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
base="main"

args=("$@")
for ((i = 0; i < ${#args[@]}; i++)); do
  case "${args[$i]}" in
    --base=*) base="${args[$i]#--base=}" ;;
    --base) base="${args[$((i + 1))]:-main}" ;;
  esac
done

url="$(gh pr create "$@")"
echo "$url"

num="$(printf '%s' "$url" | grep -oE '[0-9]+$' || true)"
if [ -z "$num" ]; then
  echo "warning: could not parse a PR number from '$url' -- skipping effort block" >&2
  exit 0
fi

bash "$ROOT/scripts/pr-append-effort.sh" "$num" "$base"
