---
name: handoff
description: Write a deterministic session handoff snapshot (git state + openspec list + prompt-log tail) to HANDOFF.md, plus an AI-authored Resume brief (objective/plan/next step), so work can resume after context loss. Use when the user wants to checkpoint the session or save a handoff, e.g. before running /clear.
allowed-tools: Bash, Edit
---

Write a session handoff now so work can resume cleanly in a fresh context (harness rule #5).

## 1. Deterministic snapshot

Run this and nothing else for this step:

```
bash .claude/hooks/write-handoff.sh < /dev/null
```

This is the same script the `PreCompact`/`SessionEnd` hooks use — do not hand-edit its output.

## 2. Append the Resume brief

`write-handoff.sh` cannot reason (it's a shell script) — this is the one thing only the
model-invoked path can add. Append to the end of `HANDOFF.md` (via `Edit`, do not touch the
deterministic content above it):

```
## Resume brief (AI-authored, not deterministic)

> Unlike the sections above, this is synthesized by the model from conversation context, not
> derived from git/openspec/prompt-log state. Treat it as a snapshot of intent, not fact.

**Objective:** <1-2 sentences — what the user is currently trying to accomplish>

**Plan:** <1-2 sentences — the approach/steps in progress>

**Next step:** <1 sentence — the concrete next action to take on resume>
```

Keep each subsection short — a brief, not a re-summary of the deterministic sections. If there
is no real in-flight work to describe (e.g. very early in a session), write "No in-flight work
yet" instead of inventing an objective, plan, or next step.

## 3. Tell the user

One line: `HANDOFF.md` was written (deterministic snapshot + Resume brief) and will be
auto-surfaced by the `SessionStart` hook after they run `/clear`. Do not summarize the session
yourself beyond that one line — the file is the handoff.
