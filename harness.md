# Harness — Human + AI SDLC

_Operating agreement for humans and AI agents working together on this repo: the rules,
conventions, and tooling that keep the process honest. Portable — nothing here is specific to
this project. Current-state only — what the rules are and how they're enforced. History lives
in `CHANGELOG.md`; what this repo actually does (stack, domain, project-specific process) lives
in `PROJECT.md`._

---

## Rules (canonical)

### Generic
1. Commit regularly so progress is version controlled.
2. Plan via OpenSpec changes; split into multiple changes when a plan gets big.
3. Ask when unsure; communicate what you can't do; never hallucinate.
4. Communicate in English always — even if a sub-agent or tool in your pipeline defaults to
   another language. Project-specific instances of this (which tool, which language) belong
   in `CLAUDE.md`/`AGENTS.md` or `PROJECT.md`, not here.
5. Write a handoff when context fills, and read it back in on resume.
6. Log every prompt to `user-prompts.md`.
7. Log time and token usage per task to `task-timings.md`.

### SDLC
1. Test-driven development.
2. Integration tests in Testcontainers, run via devcontainers.
3. Use `gh` to push, open PRs, run workflows, read CI output.

Adopt rules deliberately (Generic rule 3) — mark which of these are actually in force for this
repo vs. still aspirational, the way the source harness tracks it.

---

## Conventions (enforced, not just documented)

> Injected verbatim by `session-start.sh` on every session start
> (`startup|resume|clear|compact`) — this section, not a link telling you to go read it.

| Convention | Enforcement |
|---|---|
| Session logs (`task-timings.md`, `user-prompts.md`) commit on `main` only, never inside a feature branch | `.githooks/pre-commit` blocks the commit. Merge commits are exempt (they legitimately carry `main`'s own log state onto a branch). |
| No direct pushes to `main` — every change lands via a reviewed PR, no exceptions | `.githooks/pre-push` blocks any `git push` whose remote ref is `refs/heads/main`. |
| Every AI-raised PR carries an effort block (model, time, cost) | Use `scripts/pr-create.sh` (wraps `gh pr create`) instead of calling `gh pr create` directly. Retrofit an existing PR with `scripts/pr-append-effort.sh <pr-number> [base]` (idempotent). |
| Harness changes are smoke-tested before commit | `bash scripts/harness-check.sh` — deterministic, LLM-free, exits non-zero on any break. |

Both git hooks activate via `core.hooksPath=.githooks`, self-healed by `session-start.sh` on
every session start — a fresh clone needs no manual setup.

---

## Tooling reference

Claude Code hooks, wired in `.claude/settings.json`:

```
  UserPromptSubmit → log-prompt.sh     appends to user-prompts.md, emits English reminder
  UserPromptSubmit → timing-start.sh   stamps start + token/cost baseline
  Stop             → timing-stop.sh    appends duration+model+tokens+$ to task-timings.md
  SessionStart     → session-start.sh  English reminder; injects Conventions verbatim;
                                        self-heals core.hooksPath; surfaces HANDOFF.md
  PreCompact / SessionEnd / `/handoff` → write-handoff.sh → HANDOFF.md
                                        (deterministic: git state + `openspec list` + prompt tail)
  git pre-commit   → .githooks/pre-commit   see Conventions
  git pre-push     → .githooks/pre-push     see Conventions
  PR creation      → scripts/pr-create.sh   gh pr create + effort block (pr-metrics.sh)
```

- `HANDOFF.md` is git-ignored, deterministic (not an AI summary), regenerated on each write.
  `token-sum.sh`/`pricing.json` back the cost math.

---

## Open items

_Not yet adopted — pick which to take (Generic rule 3). Project-specific gaps live in
`PROJECT.md` § Open items instead. Full history: `CHANGELOG.md`._

---

_See also: `PROJECT.md` (what this repo does), `CHANGELOG.md` (history), `user-prompts.md`
(prompt trail), `task-timings.md` (time+tokens), `openspec/changes/` (plans), `CLAUDE.md`/`AGENTS.md`._
