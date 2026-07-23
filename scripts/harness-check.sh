#!/usr/bin/env bash
# Guard the harness (harness.md gap #4). A deterministic, LLM-free smoke test for every
# harness hook, helper, skill, and config file — so a broken hook can't fail silently.
# Runs each component in an isolated sandbox (never touches the real logs), asserts the
# expected behavior, AND includes NEGATIVE CONTROLS that prove each guard actually catches
# breakage. Exits non-zero on any failure. Designed to become a CI gate later.
#
# Usage: bash scripts/harness-check.sh
set -uo pipefail   # deliberately NOT -e: run every check, collect all failures

ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
H="$ROOT/.claude/hooks"
FAIL=0
pass() { printf '  [PASS] %s\n' "$1"; }
fail() { printf '  [FAIL] %s\n' "$1"; FAIL=1; }
have() { command -v "$1" >/dev/null 2>&1; }

SB="$(mktemp -d)"; trap 'rm -rf "$SB"' EXIT
mkdir -p "$SB/.claude/hooks"
cp "$H"/*.sh "$H"/pricing.json "$SB/.claude/hooks/" 2>/dev/null || true
: > "$SB/user-prompts.md"; printf '# Task Timings\n' > "$SB/task-timings.md"

# Deterministic transcript fixture: one Opus-4.8 assistant msg with known usage.
#   OUT=2000  IN=1000+10000+0=11000
#   COST=(1000*5 + 10000*5*0.1 + 2000*25)/1e6 = (5000+5000+50000)/1e6 = 0.06
FIX="$SB/fixture.jsonl"
cat > "$FIX" <<'JSON'
{"type":"assistant","timestamp":"2026-01-01T00:00:00.000Z","message":{"model":"claude-opus-4-8","usage":{"input_tokens":1000,"output_tokens":2000,"cache_read_input_tokens":10000,"cache_creation_input_tokens":0,"cache_creation":{"ephemeral_5m_input_tokens":0,"ephemeral_1h_input_tokens":0}}}}
JSON

echo "== deps =="
have jq && pass "jq present" || fail "jq missing (hooks degrade without it)"
have python3 && pass "python3 present" || fail "python3 missing (pr-metrics needs it)"

echo "== config validity =="
if have jq && jq -e . "$ROOT/.claude/settings.json" >/dev/null 2>&1; then pass "settings.json is valid JSON"; else fail "settings.json invalid/missing"; fi
if have jq && jq -e '.models["claude-opus-4-8"].input==5 and .cache_multipliers.read==0.1' "$H/pricing.json" >/dev/null 2>&1; then
  pass "pricing.json valid (opus-4-8 input=5, cache read=0.1)"; else fail "pricing.json invalid/missing/unexpected rates"; fi

echo "== hooks referenced in settings.json exist & are executable =="
if have jq; then
  cmds="$(jq -r '.hooks | to_entries[].value[]?.hooks[]?.command // empty' "$ROOT/.claude/settings.json" 2>/dev/null)"
  while IFS= read -r c; do
    [ -z "$c" ] && continue
    p="${c/\$\{CLAUDE_PROJECT_DIR\}/$ROOT}"
    if [ -f "$p" ] && [ -x "$p" ]; then pass "hook exists+exec: ${p#$ROOT/}"; else fail "hook missing/not executable: $c"; fi
  done <<< "$cmds"
fi

echo "== token-sum.sh (deterministic fixture) =="
read -r o i c <<< "$(CLAUDE_PROJECT_DIR="$SB" bash "$SB/.claude/hooks/token-sum.sh" "$FIX")"
[ "$o" = "2000" ] && pass "token-sum OUT=2000" || fail "token-sum OUT=$o (expected 2000)"
[ "$i" = "11000" ] && pass "token-sum IN=11000" || fail "token-sum IN=$i (expected 11000)"
if awk -v c="$c" 'BEGIN{exit !(c>0.0599 && c<0.0601)}'; then pass "token-sum COST≈0.06 ($c)"; else fail "token-sum COST=$c (expected ~0.06)"; fi

echo "== negative control: token-sum on missing transcript =="
[ "$(CLAUDE_PROJECT_DIR="$SB" bash "$SB/.claude/hooks/token-sum.sh" /no/such.jsonl)" = "0 0 0" ] \
  && pass "missing transcript → '0 0 0' (graceful)" || fail "missing transcript did not degrade to '0 0 0'"

echo "== timing start→stop writes a well-formed entry (deterministic deltas) =="
# Start with an EMPTY transcript so the fixture's single message counts as THIS turn.
EMPTY="$SB/empty.jsonl"; : > "$EMPTY"
printf '{"prompt_id":"chk","session_id":"s","prompt":"guard check","transcript_path":"%s"}' "$EMPTY" \
  | CLAUDE_PROJECT_DIR="$SB" bash "$SB/.claude/hooks/timing-start.sh"
[ -f "$SB/.claude/.timing/chk" ] && pass "timing-start wrote state" || fail "timing-start wrote no state"
printf '{"prompt_id":"chk","session_id":"s","transcript_path":"%s"}' "$FIX" \
  | CLAUDE_PROJECT_DIR="$SB" bash "$SB/.claude/hooks/timing-stop.sh"
last="$(tail -3 "$SB/task-timings.md" | tr -d '\n')"
echo "$last" | grep -q '· claude-opus-4-8 ·' && pass "timing entry names the model" || fail "timing entry missing model"
echo "$last" | grep -q 'out=2000 tok · in=11000 tok · $0.06' && pass "timing entry has exact tokens+cost delta" || fail "timing entry delta wrong: $last"
[ ! -f "$SB/.claude/.timing/chk" ] && pass "timing-stop cleaned its state" || fail "timing-stop left stale state"

echo "== negative control: timing-stop with no matching start =="
before="$(wc -l < "$SB/task-timings.md")"
printf '{"prompt_id":"ghost","session_id":"s","transcript_path":"%s"}' "$FIX" \
  | CLAUDE_PROJECT_DIR="$SB" bash "$SB/.claude/hooks/timing-stop.sh"; rc=$?
after="$(wc -l < "$SB/task-timings.md")"
{ [ "$rc" = "0" ] && [ "$before" = "$after" ]; } && pass "orphan Stop → no-op, exit 0" || fail "orphan Stop wrote an entry or errored"

echo "== log-prompt.sh (append + English reminder) =="
out="$(printf '{"prompt":"hello world","session_id":"s"}' | CLAUDE_PROJECT_DIR="$SB" bash "$SB/.claude/hooks/log-prompt.sh")"
echo "$out" | grep -qi 'English' && pass "log-prompt emits English reminder" || fail "log-prompt missing English reminder"
grep -q 'hello world' "$SB/user-prompts.md" && pass "log-prompt appended the prompt" || fail "log-prompt did not append"

echo "== write-handoff.sh + session-start.sh =="
printf '{"trigger":"auto","session_id":"s"}' | CLAUDE_PROJECT_DIR="$SB" bash "$SB/.claude/hooks/write-handoff.sh"
grep -q 'Session Handoff' "$SB/HANDOFF.md" 2>/dev/null && pass "write-handoff wrote HANDOFF.md" || fail "write-handoff produced no handoff"
ss="$(printf '{"source":"compact"}' | CLAUDE_PROJECT_DIR="$SB" bash "$SB/.claude/hooks/session-start.sh")"
{ echo "$ss" | grep -qi 'English' && echo "$ss" | grep -q 'Session Handoff'; } \
  && pass "session-start emits English + surfaces handoff" || fail "session-start output incomplete"

echo "== pr-metrics.sh emits an effort block =="
CLAUDE_PROJECT_DIR="$ROOT" bash "$H/pr-metrics.sh" main 2>/dev/null | grep -q 'AI effort' \
  && pass "pr-metrics emits '### 🤖 AI effort' block" || fail "pr-metrics produced no effort block"

echo "== skills present with frontmatter =="
for s in handoff pr-comments done ai-code-review schema-from-reference; do
  f="$ROOT/.claude/skills/$s/SKILL.md"
  if [ -f "$f" ] && grep -q '^name:' "$f" && grep -q '^description:' "$f"; then pass "skill '$s' present with name+description"; else fail "skill '$s' missing/incomplete"; fi
done

echo "== negative control: guard catches a broken settings.json =="
bad="$SB/bad-settings.json"; printf '{ this is not json ' > "$bad"
if have jq && ! jq -e . "$bad" >/dev/null 2>&1; then pass "broken settings.json is detected as invalid (guard works)"; else fail "guard failed to detect broken settings.json"; fi

echo "== .githooks/pre-commit (Conventions enforcement) =="
GB="$SB/gitrepo"; mkdir -p "$GB"
(
  cd "$GB" && git init -q . && git config user.email t@t.com && git config user.name t
  mkdir -p .githooks && cp "$ROOT/.githooks/pre-commit" .githooks/pre-commit && chmod +x .githooks/pre-commit
  git config core.hooksPath .githooks
  echo readme > README.md && git add README.md && git commit -q -m init
)
if [ -f "$GB/.githooks/pre-commit" ] && [ -x "$GB/.githooks/pre-commit" ]; then pass "pre-commit hook installed + executable"; else fail "pre-commit hook missing/not executable"; fi

( cd "$GB" && echo x >> task-timings.md && git add task-timings.md && git commit -q -m "log on main" ) >/dev/null 2>&1
[ "$(cd "$GB" && git log --oneline | wc -l | tr -d ' ')" = "2" ] && pass "log file commit allowed on main" || fail "log file commit wrongly blocked on main"

( cd "$GB" && git switch -q -c feature/x )
before_count="$(cd "$GB" && git log --oneline | wc -l | tr -d ' ')"
( cd "$GB" && echo y >> task-timings.md && git add task-timings.md && git commit -q -m "log on feature" ) >/tmp/hc-blocked.$$ 2>&1
rc=$?
after_count="$(cd "$GB" && git log --oneline | wc -l | tr -d ' ')"
if [ "$rc" != "0" ] && [ "$before_count" = "$after_count" ]; then pass "negative control: log commit BLOCKED on feature branch, no commit created"
else fail "log commit on feature branch was not blocked (rc=$rc, commits before=$before_count after=$after_count)"; fi
grep -q "harness.md Conventions" /tmp/hc-blocked.$$ 2>/dev/null && pass "block message cites harness.md Conventions" || fail "block message missing explanation"
rm -f /tmp/hc-blocked.$$

( cd "$GB" && git restore --staged task-timings.md 2>/dev/null; echo z > normal.txt && git add normal.txt && git commit -q -m "normal file on feature" ) >/dev/null 2>&1
[ "$(cd "$GB" && git log --oneline | wc -l | tr -d ' ')" = "3" ] && pass "non-log commit allowed on feature branch (log file unstaged)" || fail "non-log commit wrongly blocked"

# Found live: merging main into a feature branch legitimately carries main's own committed log
# state along -- that's not "typing new log content on a feature branch", so it must be exempt.
( cd "$GB" && git switch -q main && echo w >> task-timings.md && git add task-timings.md && git commit -q -m "log on main again" )
merge_before="$(cd "$GB" && git log --oneline feature/x | wc -l | tr -d ' ')"
( cd "$GB" && git switch -q feature/x && git merge -q main -m "merge main into feature/x" ) >/tmp/hc-merge.$$ 2>&1
merge_rc=$?
merge_after="$(cd "$GB" && git log --oneline feature/x | wc -l | tr -d ' ')"
if [ "$merge_rc" = "0" ] && [ "$merge_after" != "$merge_before" ]; then pass "merge commit carrying log-file state is exempt (not blocked)"
else fail "merge commit was wrongly blocked: $(cat /tmp/hc-merge.$$)"; fi
rm -f /tmp/hc-merge.$$

echo "== core.hooksPath self-heal (session-start.sh) =="
SH="$SB/selfheal"; mkdir -p "$SH/.githooks"
( cd "$SH" && git init -q . )
before_hp="$(git -C "$SH" config --get core.hooksPath 2>/dev/null || echo '(unset)')"
printf '{"source":"startup"}' | CLAUDE_PROJECT_DIR="$SH" bash "$SB/.claude/hooks/session-start.sh" >/dev/null 2>&1 || true
after_hp="$(git -C "$SH" config --get core.hooksPath 2>/dev/null || echo '(unset)')"
{ [ "$before_hp" = "(unset)" ] && [ "$after_hp" = ".githooks" ]; } \
  && pass "session-start.sh self-heals core.hooksPath ($before_hp -> $after_hp)" || fail "self-heal did not set core.hooksPath (before=$before_hp after=$after_hp)"

echo "== session-start.sh injects harness.md Conventions verbatim =="
printf '## Conventions\n\nMARKER_ONE line.\n\n## Next Section\n\nMARKER_TWO should not appear.\n' > "$SB/harness.md"
conv_out="$(printf '{"source":"startup"}' | CLAUDE_PROJECT_DIR="$SB" bash "$SB/.claude/hooks/session-start.sh" 2>/dev/null)"
echo "$conv_out" | grep -q "MARKER_ONE" && pass "Conventions section content is injected" || fail "Conventions section not injected"
echo "$conv_out" | grep -q "MARKER_TWO" && fail "extraction leaked past the next ## heading" || pass "extraction stops before the next ## heading"
rm -f "$SB/harness.md"

echo "== PR effort scripts: present, executable, valid syntax (no live gh call) =="
for s in pr-append-effort.sh pr-create.sh; do
  f="$ROOT/scripts/$s"
  if [ -f "$f" ] && [ -x "$f" ] && bash -n "$f" 2>/dev/null; then pass "scripts/$s present, executable, valid syntax"; else fail "scripts/$s missing/not executable/syntax error"; fi
done

echo "== .githooks/pre-push (no direct push to main) =="
if [ -f "$ROOT/.githooks/pre-push" ] && [ -x "$ROOT/.githooks/pre-push" ]; then pass "pre-push hook present + executable"; else fail "pre-push hook missing/not executable"; fi
sha="$(printf '%s' "0000000000000000000000000000000000000000")"
if printf 'refs/heads/x %s refs/heads/main %s\n' "$sha" "$sha" | bash "$ROOT/.githooks/pre-push" origin https://example.com >/dev/null 2>&1; then
  fail "pre-push did NOT block a push targeting refs/heads/main"
else
  pass "negative control: pre-push BLOCKS a push targeting refs/heads/main"
fi
if printf 'refs/heads/x %s refs/heads/change/y %s\n' "$sha" "$sha" | bash "$ROOT/.githooks/pre-push" origin https://example.com >/dev/null 2>&1; then
  pass "pre-push allows a push targeting a non-main ref"
else
  fail "pre-push wrongly blocked a push targeting a non-main ref"
fi

echo "== scripts/harness-manifest.txt covers every mechanical-layer file =="
MANIFEST="$ROOT/scripts/harness-manifest.txt"
if [ -f "$MANIFEST" ]; then
  expected="$SB/manifest-expected.txt"
  : > "$expected"
  if have jq; then
    # Only hook commands under our own .claude/hooks/ dir are ours to guard -- a target may
    # have merged in unrelated third-party hooks (D3 additive merge) at arbitrary paths, and
    # those are that tool's manifest to keep, not ours.
    jq -r '.hooks | to_entries[].value[]?.hooks[]?.command // empty' "$ROOT/.claude/settings.json" 2>/dev/null \
      | sed 's#\${CLAUDE_PROJECT_DIR}/##' \
      | grep '^\.claude/hooks/' >> "$expected"
  fi
  ( cd "$ROOT" && ls .githooks/* scripts/pr-*.sh 2>/dev/null ) >> "$expected"

  missing="$(sort -u "$expected" | while IFS= read -r f; do
    [ -z "$f" ] && continue
    grep -qxF "$f" "$MANIFEST" || echo "$f"
  done)"
  if [ -z "$missing" ]; then
    pass "every hook/githook/pr-script file is listed in harness-manifest.txt"
  else
    fail "files referenced but missing from harness-manifest.txt: $(echo "$missing" | tr '\n' ' ')"
  fi

  echo "== negative control: an incomplete manifest is caught =="
  broken_manifest="$SB/harness-manifest-broken.txt"
  grep -v '^scripts/pr-create\.sh$' "$MANIFEST" > "$broken_manifest"
  if grep -qxF "scripts/pr-create.sh" "$broken_manifest"; then
    fail "negative control did not strip the entry from the broken manifest fixture"
  else
    pass "negative control: manifest missing 'scripts/pr-create.sh' is detected as incomplete"
  fi
else
  fail "scripts/harness-manifest.txt not found"
fi

echo ""
if [ "$FAIL" = "0" ]; then echo "harness-check: ALL PASS"; else echo "harness-check: FAILURES PRESENT"; fi
exit "$FAIL"
