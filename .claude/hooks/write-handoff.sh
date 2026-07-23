#!/usr/bin/env bash
# Handoff writer — harness rule #5. Writes a DETERMINISTIC snapshot (git + openspec +
# prompt log) so work resumes after context loss. A shell hook cannot summarize reasoning;
# reconstruct intent from the openspec changes on resume.
# Invoked from THREE places (all optional-stdin):
#   - PreCompact hook  (stdin .trigger in manual|auto)   — context filling
#   - SessionEnd hook  (stdin .reason  in clear|logout|…) — e.g. before /clear
#   - /handoff command (no stdin)                         — on demand
set -euo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
cd "$ROOT" 2>/dev/null || true
HANDOFF="$ROOT/HANDOFF.md"

input="$(cat 2>/dev/null || true)"
if command -v jq >/dev/null 2>&1 && [ -n "${input:-}" ]; then
  reason="$(printf '%s' "$input" | jq -r '.trigger // .reason // .source // "manual"')"
  event="$(printf '%s' "$input" | jq -r '.hook_event_name // "manual-invocation"')"
  session="$(printf '%s' "$input" | jq -r '.session_id // "unknown"')"
else
  reason="manual"; event="manual-invocation"; session="unknown"
fi
ts="$(date '+%Y-%m-%d %H:%M:%S')"

{
  echo "# Session Handoff"
  echo ""
  echo "> Generated for harness rule #5 at ${ts} (event: ${event}, reason: ${reason})."
  echo "> Session: ${session}"
  echo "> This is a DETERMINISTIC snapshot (git + openspec + prompt log), NOT an AI summary."
  echo "> Context was about to be compacted — reconstruct intent from the OpenSpec changes below."
  echo ""
  echo "## Git state"
  echo '```'
  echo "branch: $(git branch --show-current 2>/dev/null || echo n/a)"
  echo ""
  echo "recent commits:"
  git log -8 --oneline 2>/dev/null || echo "(no commits)"
  echo ""
  echo "uncommitted changes:"
  git status --short 2>/dev/null || echo "(clean or not a repo)"
  echo '```'
  echo ""
  echo "## OpenSpec changes"
  echo '```'
  openspec list 2>/dev/null || echo "(openspec unavailable)"
  echo '```'
  echo ""
  echo "## Recent user prompts (tail of user-prompts.md)"
  echo '```'
  tail -n 30 "$ROOT/user-prompts.md" 2>/dev/null || echo "(none)"
  echo '```'
  echo ""
  echo "## Resume instructions"
  echo "1. Read this file end to end."
  echo "2. Run \`openspec list\`; read the active change under \`openspec/changes/<name>/\`."
  echo "3. Read \`user-prompts.md\` and \`harness.md\` for the full request history and rules."
  echo "4. Continue the current task from where the commits / task checkboxes left off."
} > "$HANDOFF"

exit 0
