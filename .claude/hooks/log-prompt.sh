#!/usr/bin/env bash
# UserPromptSubmit hook — harness rules #6 (prompt logging) and #4 (English policy).
#   #6: append every user prompt to user-prompts.md (append-only, never overwrites).
#   #4: emit an English-only reminder each turn (stdout becomes additionalContext).
# Stdin is the UserPromptSubmit JSON payload (fields: .prompt, .session_id, ...).
set -euo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
LOG="$ROOT/user-prompts.md"

input="$(cat)"
if command -v jq >/dev/null 2>&1; then
  prompt="$(printf '%s' "$input" | jq -r '.prompt // empty')"
  session="$(printf '%s' "$input" | jq -r '.session_id // "unknown"')"
else
  prompt="$input"
  session="unknown"
fi

ts="$(date '+%Y-%m-%d %H:%M:%S')"
if [ -n "${prompt:-}" ]; then
  {
    printf '\n---\n\n**[%s · session %s]**\n\n%s\n' "$ts" "$session" "$prompt"
  } >> "$LOG"
fi

# #4 — per-turn English reinforcement (added to Claude's context).
echo "Reminder: communicate and write ALL artifacts in English, even when running Reversa (its skills are authored in Portuguese)."
exit 0
