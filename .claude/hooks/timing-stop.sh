#!/usr/bin/env bash
# Stop hook — harness rule #7 (per-task time + token tracking, STOP half).
# Pairs with the UserPromptSubmit start record (by prompt_id) and appends the turn's
# wall-clock duration AND token usage (delta vs the recorded baseline) to task-timings.md.
# Writes NOTHING to stdout (must not block Stop).
# Stdin: Stop JSON (.prompt_id, .session_id, .transcript_path).
set -euo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
STATE="$ROOT/.claude/.timing"
LOG="$ROOT/task-timings.md"

input="$(cat 2>/dev/null || true)"
if command -v jq >/dev/null 2>&1 && [ -n "${input:-}" ]; then
  pid="$(printf '%s' "$input" | jq -r '.prompt_id // .session_id // "unknown"')"
  sid="$(printf '%s' "$input" | jq -r '.session_id // "unknown"')"
  transcript="$(printf '%s' "$input" | jq -r '.transcript_path // ""')"
else
  pid="unknown"; sid="unknown"; transcript=""
fi

startfile="$STATE/$pid"
[ -f "$startfile" ] || exit 0   # no matching start (e.g. resumed turn) — nothing to log

IFS=$'\t' read -r start_epoch out_base in_base cost_base msg_base snippet < "$startfile"
case "$start_epoch" in ''|*[!0-9]*) rm -f "$startfile"; exit 0 ;; esac  # guard bad state

# Duration
dur=$(( $(date +%s) - start_epoch ))
[ "$dur" -lt 0 ] && dur=0
if [ "$dur" -ge 60 ]; then human="$((dur/60))m $((dur%60))s"; else human="${dur}s"; fi

# Token + cost delta vs baseline (this turn's assistant usage)
read -r out_now in_now cost_now <<< "$(bash "$ROOT/.claude/hooks/token-sum.sh" "$transcript")"
dout=$(( ${out_now:-0} - ${out_base:-0} )); [ "$dout" -lt 0 ] && dout=0
din=$(( ${in_now:-0} - ${in_base:-0} ));   [ "$din" -lt 0 ] && din=0
# cost is a float — subtract with awk, clamp negatives to 0, format to 4 dp
dcost="$(awk -v a="${cost_now:-0}" -v b="${cost_base:-0}" 'BEGIN{d=a-b; if(d<0)d=0; printf "%.4f", d}')"

# Model(s) used THIS turn = distinct models in assistant messages after the count baseline
model="unknown"
if [ -n "$transcript" ] && [ -f "$transcript" ] && command -v jq >/dev/null 2>&1; then
  # `// empty` drops nulls; avoid grep -v (returns 1 on empty slice → aborts under set -e).
  m="$(jq -r 'select(.type=="assistant")|.message.model // empty' "$transcript" 2>/dev/null \
        | tail -n +$(( ${msg_base:-0} + 1 )) | sort -u | paste -sd, - || true)"
  [ -n "$m" ] && model="$m"
fi

ts="$(date '+%Y-%m-%d %H:%M:%S')"
printf '\n**[%s · session %s · prompt %s]** — %ss (%s) · %s · out=%s tok · in=%s tok · $%s\n\n> %s\n' \
  "$ts" "$sid" "${pid:0:8}" "$dur" "$human" "$model" "$dout" "$din" "$dcost" "$snippet" >> "$LOG"

rm -f "$startfile"
exit 0
