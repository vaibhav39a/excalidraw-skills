## Context

Excalidraw scenes are flat arrays of elements with absolute coordinates. Meaning lives in several channels, and they differ sharply in how recoverable they are:

| Channel | Scene representation | Recoverable |
|---|---|---|
| arrow A → B | `startBinding` / `endBinding` | exactly |
| label on a shape | `containerId` | exactly |
| named region | `frameId` + frame name | exactly |
| cluster | `groupIds` | exactly |
| "these belong together" | proximity only | by inference |
| "this is the title" | font size, position | by inference |
| "dashed means async" | `strokeStyle` + convention | by inference |
| "read this first" | nothing | by inference |
| freehand sketch | point array | not at all |

The top block is a graph that can be extracted deterministically. The bottom block is judgement. Reading order — the thing that makes a board legible to a human — has no representation in the file at all.

The user's boards are stored as `.excalidraw.svg`, which wraps the scene three layers deep: base64, then a JSON envelope with a latin-1 byte string, then zlib. Confirmed decodable during exploration (`zlib` wbits 15). This is why agents currently fail before interpretation even begins.

Two skills are planned on top of this: extraction (board → document) and generation (document → board). This change builds only the contract they share and the instrument that measures them.

## Goals / Non-Goals

**Goals:**
- One IR that both directions bind to, so they are decoupled from each other.
- Ground truth that exists by construction rather than by annotation.
- A measurement that distinguishes what is provable from what is estimated.
- Direct measurement of over-interpretation, not just of accuracy.
- A loop the user can steer between iterations.

**Non-Goals:**
- Any converter implementation. This change ships no extraction and no generation.
- A large corpus. Seven seed fixtures, grown on demand.
- A single accuracy number. Explicitly refused.
- Pixel-level round-trip fidelity. Impossible by construction.

## Decisions

### The IR is the keystone, and it is also the corpus spec

Extraction produces the IR; generation consumes it; fixture ground truth is expressed in it. One schema serves three purposes, so the fixture spec and the IR spec are the same document.

*Alternative considered:* separate schemas for ground truth and for runtime. Rejected — two schemas drift, and the drift silently invalidates scores.

### Three buckets with an exactly-one invariant

Every element is `observed`, `inferred`, or `dropped`. The invariant makes silence impossible: an uninterpreted scribble must be named as dropped rather than omitted.

*Alternative considered:* a confidence score per claim without buckets. Rejected as the primary mechanism — a number tells the reader to worry without telling them what to check. Confidence is retained as a secondary attribute inside the inferred bucket.

### Coverage, fidelity, and accuracy are three different claims

Coverage (every element bucketed) and fidelity (text and crops byte-identical) are mechanically checkable and may honestly be claimed at 100%. Accuracy of interpretation is not provable and is only ever estimated against fixture ground truth. Conflating them was an error in the exploration that preceded this change; the specs now separate them explicitly.

### Baseline delta outranks absolute accuracy

Adopted from the agentskills.io evaluating-skills method. Absolute accuracy against ground truth does not answer the question that matters — whether the skill beats an agent without it. A bare agent handed a `.excalidraw.svg` likely fails at the unwrap step, which suggests a high floor, but this is measured rather than assumed.

### Assertions are written after the first run

Also adopted from the same reference. Structural invariants (coverage, fidelity, determinism) are specifiable upfront because they do not depend on observing output. Everything else — which archetypes get confused, what failure modes appear, what the uncertainty section should flag — is deferred until there is output to look at.

*This reverses the sequencing proposed during exploration*, which front-loaded a 216-fixture grid and six tiers of metrics before any run.

### Layout templates in code, not in prompts

A newspaper grid is arithmetic. Code produces it deterministically, seedably, and at negligible cost; a model produces it inconsistently and expensively. The existing `excalidraw-diagram-skill` remains useful for palette and aesthetic conventions and for its renderer, but not as the fixture layout engine.

### Round-trip is compared on the IR

Generation must invent coordinates that exist nowhere in its input, so scene-level equality is meaningless. IR-level equality is the only comparison that carries information — and it is scored only where structural evaluation already passed, so that consistent bidirectional error is not rewarded.

### Calibration is the headline accuracy metric

```
                claim CORRECT      claim WRONG
  confident   │  good           │  SILENT ERROR   │ ← the cell that matters
  flagged     │  noise          │  honest miss    │
```

A skill at moderate accuracy that flags most of its errors is more useful than a more accurate one that flags few, because the first can be worked with and the second quietly poisons documents. Flagged-error recall therefore leads the accuracy section.

## Risks / Trade-offs

- **The corpus can be silently wrong.** A generator bug produces incorrect ground truth, and every score built on it is garbage without any visible symptom. → Self-consistency check asserting each scene satisfies its own spec, plus rendering a sample for human review.
- **Developing against the corpus destroys its value as a measurement.** → A locked subset is excluded from the iteration loop from the start.
- **Synthetic fixtures are too clean.** Code-generated boards have perfect alignment and correctly bound arrows; real boards do not. → The degradation ladder approximates messiness, and the wild split is reported separately. The gap between synthetic and wild scores is expected and is treated as information about the corpus, not as failure.
- **Wild ground truth must be hand-authored.** There is no way around this; it is the only evidence that any of the synthetic measurement transfers. → Budget roughly 10–15 real boards, annotated by the user.
- **Over-specifying metrics before seeing output wastes effort.** Half the proposed metrics may turn out to pass in both configurations and measure nothing. → Assertions deferred; non-discriminating assertions pruned each iteration.

## Migration Plan

Not applicable — new capability set in a repository with no existing behaviour to migrate.

## Open Questions

- How many wild boards will be available, and when? All wild-split requirements are inert until real files reach this machine.
- Should the locked regression subset be drawn from synthetic fixtures, wild boards, or both?
- Does colour role classification need a perceptual distance threshold to merge near-identical hex values, or is exact matching sufficient for the seed corpus?
