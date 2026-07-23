#!/usr/bin/env bash
# SessionStart hook — harness rules #4 (English policy) and #5 (handoff recall), plus
# Conventions enforcement (found as a gap: harness.md's Conventions section was prose-only —
# advisory text a resumed session could skip, which is exactly what happened after a /clear).
#   #4: emit an English-only reminder at session start.
#   #5: if a handoff document exists, surface it so work resumes without loss.
#       When the session just came from a compaction (source=compact), suggest /clear.
#   Conventions: inject harness.md's "## Conventions" section verbatim on every session start
#       (startup/resume/clear/compact) — un-skippable because it's already in context, not
#       something to remember to go read. Also self-heals `core.hooksPath` so the pre-commit
#       guard (.githooks/pre-commit) is active without a manual one-time setup step.
# Stdin is the SessionStart JSON payload (fields: .source in startup|resume|clear|compact).
set -euo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
HANDOFF="$ROOT/HANDOFF.md"
HARNESS="$ROOT/harness.md"

input="$(cat 2>/dev/null || true)"
if command -v jq >/dev/null 2>&1 && [ -n "${input:-}" ]; then
  source="$(printf '%s' "$input" | jq -r '.source // "unknown"')"
else
  source="unknown"
fi

# Self-heal the git hook path — a fresh clone (or a clone from before this guard existed)
# shouldn't need a manual `git config` step to get the pre-commit guard active.
if [ -d "$ROOT/.githooks" ] && command -v git >/dev/null 2>&1; then
  current_hp="$(git -C "$ROOT" config --get core.hooksPath 2>/dev/null || true)"
  [ "$current_hp" != ".githooks" ] && git -C "$ROOT" config core.hooksPath .githooks 2>/dev/null || true
fi

echo "Reminder: communicate and write ALL artifacts in English, even when running Reversa (its skills are authored in Portuguese)."

if [ -f "$HARNESS" ]; then
  echo ""
  echo "=== harness.md Conventions (enforced every session — not optional reading) ==="
  awk '
    /^## Conventions/ { c=1 }
    c && /^## / && !/^## Conventions/ { exit }
    c
  ' "$HARNESS"
fi

if [ -f "$HANDOFF" ]; then
  echo ""
  echo "=== A session handoff exists (HANDOFF.md). Resume from it before starting new work: ==="
  cat "$HANDOFF"
  if [ "$source" = "compact" ]; then
    echo ""
    echo "NOTE: this session was just compacted. Consider running /clear to continue in a clean"
    echo "context — this handoff will be re-surfaced automatically on the fresh session."
  fi
fi
exit 0
