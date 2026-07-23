# Evals

Two file formats live here, doing different jobs:

## `harness.json` — fixture-corpus runs (this directory)

Drives `python3 -m excalikit.runner evals/harness.json`: paired with/without
runs over `corpus/`, graded against ground truth, reported as a baseline delta.
See the docstring in `excalikit/runner.py` for the converter contract and every
config key. Locked fixtures (`fixtures/locked.json`) are excluded unless
`include_locked` is set — run them only as a periodic regression check, and
never tune on them.

## `evals.json` — prompt-based skill evals (future, per skill)

The extract/generate skills will carry their own `evals/evals.json` in the
agentskills.io shape — realistic prompt, human-readable expected output,
optional files, assertions added *after* the first round of outputs:

```json
{
  "skill_name": "excalidraw-extract",
  "evals": [
    {
      "id": 1,
      "prompt": "turn docs/whiteboard.excalidraw.svg into a doc I can commit",
      "expected_output": "A markdown doc with crops, buckets, and a Needs review section",
      "files": ["evals/files/whiteboard.excalidraw.svg"],
      "assertions": ["file:document.md", "contains:Not interpreted"]
    }
  ]
}
```

Assertion forms the harness grades mechanically: `file:<name>` (exists,
non-empty in outputs), `contains:<text>` (document contains). Anything else is
routed to human review or an LLM judge — which must be a different model from
the one that produced the output, presented blind via
`excalikit.grading.blind_pair` for version-vs-version comparisons.

## Iteration workspace

Each run writes `workspace/iteration-N/`:

    eval-<fixture>/{with,without}_skill/outputs/   ir.json, document.md, answers.json
                                                    timing.json, grading.json
    benchmark.json    with/without summary + delta
    scorecard.md      the report; ends with "What this does not measure"
    feedback.json     one slot per fixture — YOUR per-case review; empty = looked fine

The next iteration starts from the cases with specific complaints in
`feedback.json`, per the eval-harness spec.
