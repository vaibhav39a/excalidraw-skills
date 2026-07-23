---
name: ai-code-review
description: Review a diff or PR and commit to one verdict via three ordered passes (Correctness, Adversarial, Maintainability) by blast radius. Use when the user asks to review changes, a pull request, a branch, or working changes with this specific approach — "review this", "review my PR", "code review", "is this ready to merge". Named ai-code-review (not code-review) to avoid colliding with this environment's separate global code-review skill.
license: MIT
allowed-tools: Bash Read Grep Glob
metadata:
  author: ai-code-review
  version: "2.0"
  source: https://github.com/vaibhav39a/ai-code-review/tree/main/code-review
---

<!-- Installed from vaibhav39a/ai-code-review (MIT license), renamed from `code-review` to
     `ai-code-review` to avoid colliding with this environment's separate global `code-review`
     skill. Process content below is otherwise verbatim -- this comment is provenance only,
     not something the skill's instructions depend on. -->

Review runs as three **passes** — stances that can't share one mental sweep — then one **disposition**. The process is fixed; only the findings vary.

Get the diff, then work top-down by **blast radius**, then commit to a verdict. Done means: every changed region read under all three passes, and exactly one disposition committed.

## 1. Target

Resolve the diff, in order: an explicit range the user gave (`git diff A...B`) · a PR (`gh pr diff <n>`) · a pasted diff · else working changes vs. the base branch — merge-base to HEAD: `git diff $(git merge-base HEAD main)..HEAD`, substituting the repo's actual default branch (`main`/`master`/…) for `main`. Empty diff → say so and stop.

Check scope before pulling content: run `--stat` (or `--name-only`) first, not the full diff text in one call. Fetching an entire unified diff in one shot risks hitting a truncation limit on anything but a small change — that call is then wasted, since the truncated output isn't usable. Once you know what changed: a diff that's mostly new files is cheaper and no less complete to review by reading each file directly (full context, not just `+` hunks) than by parsing its diff. For modified files, the diff is genuinely more informative than the final file alone (it shows what changed, not just the end state) — fetch it per-file, one call each. A single file's diff only needs splitting further if it's itself large enough to risk truncation (roughly, several hundred lines) — don't preemptively cap a normal-sized file's diff; that trades one wasted call for another (a second call to see the rest).

## 2. Triage by blast radius

Rank the changed regions by how far damage spreads, and review high-blast-radius regions first — spend the most attention where a mistake costs the most:

**catastrophic** money · auth · permissions · data deletion/migration · anything irreversible → **broad** shared libs/utils · widely-imported code · public API/contract → **local** one feature's own logic → **isolated** tests · docs · comments · formatting.

Carry each region's blast radius onto its findings; it decides the verdict later.

## 3. The three passes

Sweep every changed region under each pass. The **bold verb** is the move — apply it; the clause is the non-obvious part.

**Correctness** — does it do the right thing?
- **Reconstruct intent** — recover what the change was *asked* to do from the issue/contract/call sites, and check the code against that, not against itself. Clean code solving a neighbouring problem is still wrong.
- **Trace execution** — run the changed logic line-by-line on concrete inputs (the typical one, and 0/1/empty/the boundary). The bug is where the traced value diverges from the intended one.
- **Enumerate edge cases** — empty, null, boundary, duplicate, concurrent. Which of these has no defined behaviour?

**Adversarial** — try to break it.
- **Attack the change** — hostile input, calls out of order, malformed/partial state, dependency failure; then follow the damage (corruption, leak, privilege, wedge).
- **Verify provenance** — treat every called API, option key, and behavioural comment as guilty until grounded: does it exist in the pinned version, and do what the code assumes? Hallucinated APIs read fluently. Ground it the cheapest way that's actually conclusive — check what's already in hand (an earlier command's output still in context, a grep, arithmetic on already-read content) before re-running something expensive (a full test suite, a rebuild) that would only reproduce a number already known.
- **Interrogate tests** — would a test fail if the code were wrong? Mutate the code in your head; a test that stays green tests nothing. Assertions on the outcome that matters, not on mock call-counts.

**Maintainability** — will it age well *here*?
- **Audit against conventions** — read the surrounding code; flag drift from this repo's real patterns (naming, error handling, layering, existing helpers), not from a generic style guide.
- **Assess cost** — O(n²), N+1 queries, needless allocation — but only at the scale the input actually reaches; note the scale in the finding.

State each finding as a concrete claim with evidence: an input or state, and the wrong outcome it produces. A worry you can't ground isn't a finding yet.

## 4. Disposition

Commit to exactly one verdict, weighted by blast radius (a blocker at *catastrophic* outranks one at *isolated*). Name the findings that drove it in a sentence.

- **approve** — nothing blocking survives; note minors without blocking.
- **request-changes** — a real defect a human should fix.
- **re-prompt** — the change is better regenerated than hand-patched (wrong intent, or a systematic issue a fresh instruction fixes cleanly). Draft the re-prompt to the AI author: a concrete instruction that fixes the root cause on regeneration.
- **reject** — wrong intent, or a catastrophic-blast-radius blocker with no mitigation.

Land on one. If two feel close, the higher-severity one wins.
