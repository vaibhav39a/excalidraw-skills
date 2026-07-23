## Context

This change builds the board → document direction on top of the Scene IR and eval harness. The target output is a document a human can read and an agent can consume, where nothing inferred is presented as fact.

The pipeline has one seam that matters:

```
  .excalidraw(.svg)
        │
        ▼
  ┌─────────────────┐
  │  UNWRAP + PARSE │   deterministic, testable
  └────────┬────────┘
           │   ← the seam: how much does code decide vs the model?
           ▼
  ┌─────────────────┐
  │  INTERPRET      │   segment → classify → order → narrate
  └─────────────────┘
```

Every fact code can prove is a fact the model cannot hallucinate, so the seam sits as far right as possible. Segmentation and reading order remain genuine judgement calls and stay on the model's side.

## Goals / Non-Goals

**Goals:**
- A readable document from a messy board.
- Inference confined and labelled, never laundered into the body.
- Uninterpreted content named rather than dropped in silence.
- Visual fidelity through crops that can be proven faithful.

**Non-Goals:**
- Generating boards. That is the sibling change.
- Interpreting freehand sketches. Recorded as dropped.
- A prettier redrawn version of the board. That is interpretation, not extraction.
- Any global accuracy claim in the output.

## Decisions

### Crop, do not redraw

"Smaller Excalidraw file" splits into two operations with opposite properties:

| | Crop | Redraw |
|---|---|---|
| elements | subset of original | re-laid-out |
| coordinates | preserved | invented |
| inference | none | total |
| verifiable | by element equality | not at all |

The crop is a lossless projection, so it belongs in the faithful body and can be checked by equality. A redraw would be an inferred artifact and is out of scope.

`.excalidraw.svg` is the right container because one file serves both audiences — it renders inline for a human and carries the full scene payload for an agent — and it is the format the user's boards are already in.

### Mermaid is the structural index, not the picture

Mermaid was never competing with the image; it competes with a YAML edge list, and wins because it also renders. Its job is to state the structure the skill believes it found, in a form that can be diffed and parsed.

This is why mermaid is conditional on archetype. Forcing a graph syntax onto a newspaper column or a quadrant is how these tools produce confident nonsense. Non-graph regions get tables, lists, or nothing.

### Segmentation before classification

Real whiteboards are multi-diagram canvases. Classifying a board as a single archetype when it holds three unrelated sketches makes everything downstream confidently wrong. Segmentation is step zero, and explicit structure beats inferred structure whenever both exist.

### Reading order is declared, not quarantined

Order pervades the document — it cannot be isolated into a section at the end. The resolution is to state the rule up front, so a reader knows the basis and, when the order is wrong, knows which rule misfired.

### Legend promotes colour to fact

Colour meaning is convention-dependent and almost never stated. The same red means "external system" on one board and "danger" on another. A legend on the canvas is text, and text is observable — so the skill hunts for legends before interpreting colour at all. It is a cheap special case with a large payoff.

The inverse rule matters as much: where colour shows no pattern, the correct behaviour is silence. Colour-aware tooling reliably hallucinates a taxonomy out of a varied palette, which is why the corpus carries a decoy fixture.

### Alternative readings beat confidence numbers

A percentage tells the reader to worry. A runner-up interpretation tells them what to check and what the answer would be if the skill chose wrong. Where two archetypes score closely, reporting both is more actionable than reporting a lower confidence on one.

### Boards are living, so identity is anchored, not positional

The same board will be re-extracted after edits. If section identity derived from reading-order position, inserting one region would renumber every section and crop after it, making each re-extraction look like a rewrite. Anchoring on stable identifiers — frame ids and names, group ids, element ids — keeps the diff proportional to the edit. Determinism for an unchanged board is the degenerate case of the same property.

One board still produces one document; merging related boards is deferred complexity, recorded as a scope decision in the proposal.

### Skill structure

Following `writing-great-skills`: the Scene IR and bucket vocabulary are needed by every path and stay in `SKILL.md`; unwrapping, archetype rules, and colour rules are reached only by some paths and sit behind context pointers. Leading words carry the concepts that recurred throughout design — *crop*, *bucket*, *legend*, *decoy*, *wild* — each replacing a paragraph of explanation with a token.

## Risks / Trade-offs

- **The model over-interprets a decorative board.** The most likely failure, and invisible to accuracy metrics that only measure recall. → Decoy fixture and decoy-susceptibility metric in the harness.
- **Inference presented as fact.** The worst failure class, because it silently corrupts documents that look authoritative. → Bucket misplacement is weighted asymmetrically in scoring.
- **Segmentation errors cascade.** A wrong region boundary makes every downstream claim for that region wrong. → Explicit structure takes precedence; proximity-only segmentation is always marked inferred.
- **Verbatim text conflicts with readability.** Boards contain fragments and abbreviations that read poorly as prose. → Fragments stay verbatim in the body; any expansion appears as an inferred claim.
- **The image channel invites hallucination.** Giving the model a rendered view supplies layout intuition, but also an opportunity to describe things the element data does not support. → Claims of fact derive from element data; the image informs layout judgement only.

## Open Questions

- Does the image channel measurably improve segmentation and ordering enough to justify its cost? Testable once the harness runs — measure with and without it.
- Should low-confidence claims be marked inline in the body as well as listed in Needs review, or does inline marking add noise without adding information?
- When a region's archetype is ambiguous, is it better to emit the top reading with the runner-up noted, or to emit neither and defer to the reader?
- When a document has been hand-edited after extraction and the board then changes, does re-extraction overwrite, refuse, or attempt a merge? Deferred until re-extraction is real; the stable-anchor requirement keeps all three options open.
