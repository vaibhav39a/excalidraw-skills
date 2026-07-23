## Why

Excalidraw boards carry architecture and reasoning that humans read effortlessly and agents cannot read at all: the scene is a flat, unordered element array with absolute coordinates, and in `.excalidraw.svg` form it is buried under base64 + zlib. Two skills are planned to fix this — one that turns a board into a document, one that turns a document into a board. Neither can be built honestly without first agreeing on a shared data contract and a way to measure whether the output is right.

This change builds the measuring instrument and the contract, before either skill exists. It ships no converter.

## What Changes

- **Scene IR** — one intermediate representation both future skills bind to. Extraction produces it; generation consumes it. Ground truth for every fixture is expressed in it, so the corpus spec and the IR spec are the same artifact.
- **Bucket vocabulary** — every source element is classified `observed`, `inferred`, or `dropped`, exactly one bucket each. Defined here because both skills and every metric depend on it.
- **Seed fixture corpus** — approximately 7 generated boards spanning the most distinct layout families, each emitted from a spec so ground truth exists by construction — including both colour poles: a decoy where colour means nothing and a legend-declared fixture where colour meaning must be extracted. Each fixture ships a question set for task-based evaluation, including at least one question whose correct answer is that the board does not say. Deliberately small; the corpus grows only in response to observed failures.
- **Eval harness** — with-skill / without-skill baseline runs, per-iteration workspaces, script-level checks, ground-truth metrics, and a scorecard that refuses to average across tiers.
- **Honesty invariants** — coverage and fidelity are mechanically checkable and may be claimed at 100%. Interpretation accuracy is not provable and must never be reported as a single number.

## Capabilities

### New Capabilities
- `scene-ir`: the intermediate representation, the bucket vocabulary, and the provenance rules that let a claim be traced back to source elements.
- `fixture-corpus`: spec-driven generation of evaluation boards with ground truth, including the degradation and colour axes.
- `eval-harness`: baseline-delta measurement, three-layer grading, calibration scoring, and the scorecard contract.

### Modified Capabilities
None — this is the first capability set in the repository.

## Impact

- New: `scene-ir` schema, fixture generator, eval harness scripts, seed corpus.
- Consumed by: `excalidraw-extract` and `excalidraw-generate` changes, both of which bind to the IR defined here.
- External references adopted as the authoring standard: `writing-great-skills` (skill structure, leading words, pruning) and agentskills.io `evaluating-skills` (evals.json layout, baseline comparison, assertions-after-first-run).
- No production code paths affected; this repository currently contains only the SDLC harness and OpenSpec scaffolding.
