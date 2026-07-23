## Context

This change builds the document → board direction. With extraction it completes a bidirectional skill, and it is what makes the Scene IR structurally necessary rather than merely convenient:

```
   .excalidraw ──parse──▶ ┌─────────┐ ──render──▶ document
                          │  SCENE  │
   document ────plan────▶ │   IR    │ ──layout──▶ .excalidraw
                          └─────────┘
```

One representation, four operations, and neither direction depends on the other.

## Goals / Non-Goals

**Goals:**
- Deterministic, repeatable layout.
- Generated boards that are machine-readable by construction — real bindings, named frames, real groups.
- Quality checks that need no judge.
- Round-trip evaluation that means something.

**Non-Goals:**
- Matching the visual polish of a hand-authored diagram. The existing `excalidraw-diagram-skill` remains better at one-off expressive diagrams.
- Reproducing a source board's original coordinates. Impossible by construction.
- Inventing structure a document does not state.

## Decisions

### The asymmetry between the directions constrains what round-trip can mean

| | Extraction | Generation |
|---|---|---|
| nature | lossy | inventive |
| loses | spatial nuance | nothing |
| invents | nothing | all coordinates |

Because generation must invent positions that exist nowhere in its input, scene-level round-trip equality is meaningless and IR-level equality is the only comparison that carries information.

Round-trip is also only a *necessary* condition. A converter can be consistently wrong in both directions and round-trip perfectly. Gating round-trip scoring on a prior structural pass is what stops that from reading as success, and the scorecard states the limitation in words.

### Layout in code, not by prompt

The same argument as the fixture generator. Layered and tree layouts are well-understood algorithms; a model reproduces them inconsistently and at cost. Determinism also makes the geometry checks meaningful — a nondeterministic layout would make overlap and crossing counts unrepeatable.

### Generated boards carry explicit structure

A generated board could be drawn with arrows merely positioned near their endpoints, and it would look identical. Binding them properly costs nothing at generation time and means a regenerated board reads back as `observed` rather than `inferred` — which is exactly what the round-trip is measuring. Frames, groups, and container labels follow the same logic.

This has a pleasant consequence: a board that has been through this skill is markedly more machine-readable than a hand-drawn one, without looking any different.

### Meaningful colour requires a legend

The mirror of the extraction rule. If extraction can only promote colour to fact when a legend exists, then generation that encodes meaning in colour without drawing a legend is producing a board its own extractor cannot read correctly. The legend is not decoration; it is the mechanism that keeps colour semantics observable.

### Quality checks avoid judges

Overlaps, containment, crossings, bounds, schema validity, and render success are all decidable by code. Reserving model judgement for aesthetics keeps the feedback loop cheap and repeatable — the same principle the eval harness applies at the grading layer.

## Risks / Trade-offs

- **Generated layouts look mechanical.** Algorithmic placement lacks the deliberate emphasis a human gives a diagram. → Accepted. Expressive one-off diagrams remain the existing skill's job; this one optimises for correctness and repeatability.
- **Round-trip green while both directions are wrong.** The failure mode that makes round-trip testing dangerous if trusted alone. → Gated on structural pass, and explicitly labelled a necessary condition.
- **Planning invents structure from loose prose.** Prose describing components without stating relationships invites a model to connect them plausibly. → Unstated relationships are not drawn; ambiguity is reported rather than resolved.
- **Layout algorithm mis-selection.** A flow laid out as a tree is legible but wrong-shaped. → Selection is driven by IR structure rather than by guess; mis-selection should surface as a crossing-count or aspect-ratio outlier.

## Open Questions

- Which layout library or implementation, and does it need to run without a Node runtime?
- Should generation preserve a source board's coordinates when regenerating a board that came from extraction, given that the IR could optionally carry them? This would make round-trip stricter but would blur the crop/redraw distinction that extraction depends on.
- How much of the existing `excalidraw-diagram-skill` palette and style guidance should be inherited versus restated?
