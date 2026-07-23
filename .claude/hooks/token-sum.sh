#!/usr/bin/env bash
# Sum assistant token usage AND USD cost from a Claude Code transcript JSONL. Prints "OUT IN COST".
#   OUT  = sum of output_tokens
#   IN   = sum of input + cache_read + cache_creation (input TOKENS PROCESSED; cache-heavy)
#   COST = sum of per-message USD cost, priced by each message's own model via pricing.json,
#          with cache-aware rates (read 0.1x, write 1.25x@5m / 2x@1h).
# Prints "0 0 0" if the transcript is missing or jq is unavailable (best-effort).
set -euo pipefail

TRANS="${1:-}"
ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
PRICING="$ROOT/.claude/hooks/pricing.json"

if [ -z "$TRANS" ] || [ ! -f "$TRANS" ] || ! command -v jq >/dev/null 2>&1; then
  echo "0 0 0"; exit 0
fi
if [ -f "$PRICING" ]; then PJSON="$(cat "$PRICING")"; else
  PJSON='{"cache_multipliers":{"read":0.1,"write_5m":1.25,"write_1h":2.0},"default_model":"none","models":{}}'
fi

jq -n --argjson P "$PJSON" '
  ($P.models) as $m
  | ($P.cache_multipliers) as $cm
  | ($P.default_model) as $dm
  | reduce inputs as $l ([0,0,0];
      if ($l.type=="assistant") then
        (($l.message.model // $dm)) as $model
        | ($m[$model] // $m[$dm] // {input:0,output:0}) as $r
        | ($l.message.usage // {}) as $u
        | ($u.cache_creation // {}) as $cc
        | (($cc.ephemeral_5m_input_tokens // 0)) as $w5
        | (($cc.ephemeral_1h_input_tokens // 0)) as $w1
        | ( ($u.input_tokens // 0) * $r.input
          + ($u.cache_read_input_tokens // 0) * $r.input * $cm.read
          + ( if ($w5 + $w1) > 0
              then ($w5 * $r.input * $cm.write_5m) + ($w1 * $r.input * $cm.write_1h)
              else (($u.cache_creation_input_tokens // 0) * $r.input * $cm.write_5m) end )
          + ($u.output_tokens // 0) * $r.output
          ) as $c
        | [ .[0] + ($u.output_tokens // 0),
            .[1] + (($u.input_tokens // 0) + ($u.cache_read_input_tokens // 0) + ($u.cache_creation_input_tokens // 0)),
            .[2] + ($c / 1000000) ]
      else . end)
    | "\(.[0]) \(.[1]) \(.[2])"' "$TRANS" 2>/dev/null | tr -d '"' || echo "0 0 0"
