---
name: done
description: Report definition-of-done status for the active OpenSpec change's PR -- tasks complete, tests green (fresh), PR comments replied to and resolved, effort block freshness, code-review status (cached by commit SHA), merge/archive/branch-cleanup readiness. READ-ONLY by default: reports what's blocking done, takes no action. Use when the user asks "is this done", "what's blocking done", "run the done checklist", or invokes /done. Only perform a specific action (resolve a thread, refresh effort, review the change, archive, delete a branch) when the user explicitly asks for that action, separately from just running the report. This skill NEVER merges a pull request, under any circumstance, even on explicit request -- merging is entirely out of scope, always a human action outside this skill.
allowed-tools: Bash, Skill, AskUserQuestion, Agent
---

Report definition-of-done status for a change (harness.md Open item #1). Resolve the change
name and its PR from context (the current branch's PR via `gh pr view --json number`, or ask if
ambiguous). Announce which change/PR you're checking.

**Default mode is read-only.** Running `/done` checks every gate below and reports status --
it does not resolve comments, refresh the effort block, archive, or delete a branch. Only take
one of those actions if the user explicitly asks for that specific action (in this message or
a follow-up) -- running `/done` itself is never itself the go-ahead to act.

**This skill never merges a pull request, full stop.** Not by default, not on explicit
request, not even with confirmation. Merging is entirely outside this skill's scope -- the
report can and does say a PR is mergeable, but running `gh pr merge` is always a human action
taken outside of `/done`, never something this skill does on the user's behalf.

There is no separate progress file — every gate is re-derived from live GitHub/git state on
each invocation, so the report always reflects current reality, not a cached prior run.

## Gates checked (all read-only)

**1. Tasks complete**
```
openspec status --change "<name>" --json
```
Report any task with `done: false`.

**2. Tests green (freshness-checked)**
```
gh pr view <n> --json headRefOid,statusCheckRollup
```
A check only counts as passing if its run's commit matches `headRefOid` *and* its conclusion is
`SUCCESS`. Report a check tied to an older commit as stale, not passing. If no PR exists yet,
report that the local test command hasn't been run against a PR.

**3. PR comments replied to and resolved**
Fetch review threads via GraphQL (REST doesn't expose resolution state):
```
gh api graphql -f query='
query($owner:String!, $repo:String!, $pr:Int!) {
  repository(owner:$owner, name:$repo) {
    pullRequest(number:$pr) {
      reviewThreads(first: 50) {
        nodes { id isResolved comments(first: 20) { nodes { author { login } body } } }
      }
    }
  }
}' -f owner=<owner> -f repo=<repo> -F pr=<n>
```
For each thread where `isResolved` is `false`, read its comment history and report one of:
- **Needs a reply** -- the concern doesn't have a substantive reply on record yet.
- **Looks addressed, not yet resolved on GitHub** -- a reply exists that appears to answer the
  concern, but nobody clicked "Resolve conversation." Name it as a candidate the user could ask
  you to resolve -- do not call `resolveReviewThread` in this report.

Note: comments posted by you and by the human share the same GitHub author identity (`gh api`
authenticates as the human's own account) -- judge by content, never by comment author.

**4. Branch not behind main (advisory)**
```
gh pr view <n> --json mergeable
```
Report if behind `main`; this is informational, not a blocker (GitHub's `mergeable` field is
authoritative for whether a merge can actually proceed).

**5. Effort block presence**
Check whether the PR body contains an AI-effort block (`### 🤖 AI effort`). Recommend refreshing
it (`scripts/pr-append-effort.sh <n> main`) right before merge so it reflects the final commit
-- do not run this automatically.

**6. Merge readiness**
Report whether the PR is in a mergeable state per `gh pr view --json state,mergeable`. Do not
run `gh pr merge`.

**7. Archive readiness**
Report whether the change would be ready to archive (all tasks done, PR merged or not yet).
Do not run `openspec archive`.

**8. Branch cleanup**
Report whether the feature branch still exists locally/remotely and whether it's merged into
`main` (`git branch --merged main`). Do not delete anything.

**9. Code review status (presence-and-freshness only)**
```
gh pr view <n> --json headRefOid,comments
```
Look for a comment matching `### 🤖 AI code review (reviewed: <SHA>)`.
- No such comment → report "not yet reviewed."
- Comment's `<SHA>` matches `headRefOid` → report the cached disposition
  (`approve`/`request-changes`/`re-prompt`/`reject`) found in that comment. Do not invoke
  `ai-code-review` to produce this -- read what's already there.
- Comment's `<SHA>` doesn't match `headRefOid` (new commits landed since) → report "stale,
  needs re-review." Do not invoke `ai-code-review` automatically here either.

## Report

End with a clear checklist (✅ / ❌ per gate) and, if anything is blocking, a one-line reason
for each. If every gate is clean, say so plainly: "Nothing is blocking done for PR #<n>."

## Taking an action (only on explicit request, never implied by the report; never merging)

If the user explicitly asks for a specific action, perform only that one:
- **Resolve a thread** -- confirm which thread(s) via AskUserQuestion (never resolve on your
  own judgment without the user seeing which thread and why first), then call
  `resolveReviewThread`.
- **Refresh effort** -- run `scripts/pr-append-effort.sh <n> main`.
- **Review the change** -- cross-tier code review, cached by commit SHA so re-checking status
  never re-runs it:
  1. Estimate the generating model tier: `git log --format=%aI main..HEAD` (a revision range,
     not the whole branch history) for the commits under review, then find the
     `task-timings.md` entries nearest those timestamps and read the logged model. This is a
     best-estimate heuristic (`task-timings.md` is keyed by timestamp/session/prompt, not
     commit SHA) -- state it as an estimate, not a certainty.
  2. **Ask which model reviews, unless the user already said so in their request.** Cost is
     real and the user's to weigh, not something to spend on their behalf by default. Use
     `AskUserQuestion`: name the estimated generating tier, and offer the tier opposite it as
     the **Recommended** option (true cross-tier independence -- see `ai-code-review`'s own
     rationale for why judge ≠ generator matters), plus the other tiers as cheaper alternatives
     -- including the *same* tier as the estimate. Haiku is offered too, but noted as
     under-powered for this kind of review (this skill's own prior guidance) rather than
     silently withheld -- an informed choice, not a default. If the user's original request
     already named a model ("review this with sonnet"), skip the question and use what they
     said.
     - **If the user picks the same tier as the estimated generator:** don't ask again or
       block on it -- state the impact plainly (same-model self-review: correlated blind spots,
       less independence than a genuinely different tier would give) and proceed with their
       choice. One clear warning, not a second gate.
  3. Invoke review with the chosen tier: use the `Agent` tool with `model` set accordingly,
     prompting the subagent to read `.claude/skills/ai-code-review/SKILL.md` and follow its
     process against `gh pr diff <n>`.
  4. Post the result as a PR comment via `--body-file` (a plain `"...\n\n..."` double-quoted
     string does NOT become a real newline in bash -- write the marker line
     `### 🤖 AI code review (reviewed: <head-SHA>)` plus the disposition and findings to a temp
     file first, then `gh pr comment <n> --body-file <path>`). This is what gate 9 reads on
     later reports, so the review is never silently lost or re-run needlessly.
  5. Report the disposition to the user directly too, not just via the posted comment.
  Blocking bar: `approve` doesn't block; `request-changes`, `reject`, and `re-prompt` all do --
  use `ai-code-review`'s own verdict as-is, no extra severity filter on top of it.
- **Archive** -- create `chore/archive-<name>`, `openspec validate <name>`, `openspec archive
  <name> -y`, commit, push, open a PR via `scripts/pr-create.sh` -- then **stop**. Report the
  archive PR's URL and that it's ready for the user to review and merge themselves. Do not
  merge it, do not wait for it to merge, do not chain into branch cleanup.
- **Delete a branch** -- only after confirming it's merged (`git branch --merged main`);
  `git branch -d` only, never `-D`, never on an unmerged branch. This applies to any branch a
  human has already merged (the original feature branch, or an archive branch) -- the skill
  cleans up after a merge happened, it never causes the merge itself.

If the user asks this skill to merge anything, decline and explain: merging isn't something
this skill does, under any circumstance -- point them to `gh pr merge` (or the GitHub UI) to do
it themselves.

Each action stands alone -- doing one does not imply doing the next one too. Report the result
and stop; the user asks for the next step explicitly if they want it.
