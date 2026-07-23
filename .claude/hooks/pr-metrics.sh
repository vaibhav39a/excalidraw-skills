#!/usr/bin/env bash
# Emit a Markdown "AI effort" block for the current branch, to embed in a PR body.
# COST + model + output tokens are computed directly from the session transcript(s)
# (assistant-message cost since the branch diverged from base) — accurate and cache-aware,
# immune to any per-turn log artifacts. TIME is summed from task-timings.md durations
# (which are reliable). Best-effort / approximate. Usage: pr-metrics.sh [base-branch]
set -euo pipefail

ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
cd "$ROOT" 2>/dev/null || true
BASE="${1:-main}"
LOG="$ROOT/task-timings.md"
PRICING="$ROOT/.claude/hooks/pricing.json"

since=0
# Use the REMOTE base — local `main` is often stale, which would stretch the window back
# and over-count (a real bug this fixes). Fetch quietly; fall back to the local ref.
git fetch -q origin "$BASE" 2>/dev/null || true
BASEREF="$BASE"; git rev-parse --verify -q "origin/$BASE" >/dev/null 2>&1 && BASEREF="origin/$BASE"
mb="$(git merge-base "$BASEREF" HEAD 2>/dev/null || echo '')"
[ -n "$mb" ] && since="$(git show -s --format=%ct "$mb" 2>/dev/null || echo 0)"

# Transcript dir for this project: ~/.claude/projects/<cwd with / replaced by ->
enc="$(printf '%s' "$ROOT" | sed 's#/#-#g')"
TDIR="$HOME/.claude/projects/$enc"

python3 - "$TDIR" "$since" "$PRICING" "$LOG" "$BASE" <<'PY'
import sys, json, glob, os, re, datetime
tdir, since, pricing_path, log_path, base = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
try: P = json.load(open(pricing_path))
except Exception: P = {"models": {}, "cache_multipliers": {"read":0.1,"write_5m":1.25,"write_1h":2.0}, "default_model":"none"}
MODELS, CM, DM = P.get("models", {}), P.get("cache_multipliers", {}), P.get("default_model", "none")
def rate(m): return MODELS.get(m) or MODELS.get(DM) or {"input":0,"output":0}

tot_cost, tot_out, models = 0.0, 0, set()
for f in glob.glob(os.path.join(tdir, "*.jsonl")):
    try: fh = open(f)
    except OSError: continue
    for line in fh:
        try: d = json.loads(line)
        except Exception: continue
        if d.get("type") != "assistant": continue
        tsr = d.get("timestamp")
        if not tsr: continue
        try: ep = int(datetime.datetime.fromisoformat(tsr.replace("Z", "+00:00")).timestamp())
        except Exception: continue
        if since and ep < since: continue
        m = d.get("message", {}); u = m.get("usage") or {}
        model = m.get("model") or DM
        r = rate(model); ri, ro = r.get("input", 0), r.get("output", 0)
        cc = u.get("cache_creation") or {}
        w5, w1 = cc.get("ephemeral_5m_input_tokens", 0), cc.get("ephemeral_1h_input_tokens", 0)
        wtot = u.get("cache_creation_input_tokens", 0)
        write = (w5*ri*CM.get("write_5m",1.25) + w1*ri*CM.get("write_1h",2.0)) if (w5+w1) > 0 else wtot*ri*CM.get("write_5m",1.25)
        c = (u.get("input_tokens",0)*ri + u.get("cache_read_input_tokens",0)*ri*CM.get("read",0.1)
             + write + u.get("output_tokens",0)*ro) / 1_000_000
        tot_cost += c; tot_out += u.get("output_tokens", 0)
        if model and model != "<synthetic>": models.add(model)

tot_s, n_task = 0, 0
try: log_lines = open(log_path).read().splitlines()
except OSError: log_lines = []
for ln in log_lines:
    mm = re.match(r'^\*\*\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) .*?\]\*\* — (\d+)s', ln)
    if not mm: continue
    ep = int(datetime.datetime.strptime(mm.group(1), '%Y-%m-%d %H:%M:%S').timestamp())
    if since and ep < since: continue
    n_task += 1; tot_s += int(mm.group(2))

def hms(s):
    h, rem = divmod(s, 3600); mn, sec = divmod(rem, 60)
    return (f"{h}h " if h else "") + (f"{mn}m " if (h or mn) else "") + f"{sec}s"
mstr = ", ".join(sorted(models)) if models else "n/a"
print("### 🤖 AI effort (this branch)")
print(f"- **Model:** {mstr}")
print(f"- **Time:** {hms(tot_s)} across {n_task} task(s)")
print(f"- **Cost:** ${tot_cost:.2f}  ·  {tot_out:,} output tokens")
print()
print(f"_Marginal cost for this branch: assistant-message cost from the session transcript "
      f"since divergence from `{base}` (cache-aware, per `pricing.json`); time from "
      f"`task-timings.md`. Approximate._")
PY
