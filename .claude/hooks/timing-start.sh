#!/usr/bin/env bash
# UserPromptSubmit hook — harness rule #7 (per-task time + tokens + cost + model, START half).
# Records: start epoch, token/cost BASELINES, and the assistant-message COUNT (so the Stop
# hook can slice out THIS turn's messages to name the model). Keyed by prompt_id. No stdout.
# Stdin: UserPromptSubmit JSON (.prompt_id, .session_id, .prompt, .transcript_path).
set -euo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
STATE="$ROOT/.claude/.timing"
mkdir -p "$STATE"

input="$(cat 2>/dev/null || true)"
if command -v jq >/dev/null 2>&1 && [ -n "${input:-}" ]; then
  pid="$(printf '%s' "$input" | jq -r '.prompt_id // .session_id // "unknown"')"
  snippet="$(printf '%s' "$input" | jq -r '.prompt // ""' | tr '\n\t' '  ' | cut -c1-100)"
  transcript="$(printf '%s' "$input" | jq -r '.transcript_path // ""')"
else
  pid="unknown"; snippet=""; transcript=""
fi

# Baselines (out tokens, in tokens, USD cost) BEFORE this turn's assistant messages exist.
read -r out_base in_base cost_base <<< "$(bash "$ROOT/.claude/hooks/token-sum.sh" "$transcript")"

# Assistant-message-count baseline (to slice this turn's messages for the model name).
msg_base=0
if [ -n "$transcript" ] && [ -f "$transcript" ] && command -v jq >/dev/null 2>&1; then
  msg_base="$(jq -r 'select(.type=="assistant")|.message.model // "unknown"' "$transcript" 2>/dev/null | wc -l | tr -d ' ')"
fi

# State line: "<epoch>\t<out_base>\t<in_base>\t<cost_base>\t<msg_base>\t<snippet>"
printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date +%s)" "${out_base:-0}" "${in_base:-0}" "${cost_base:-0}" "${msg_base:-0}" "$snippet" > "$STATE/$pid"
exit 0
