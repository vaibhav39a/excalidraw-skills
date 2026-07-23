---
name: excalidraw-extract
description: Turn an Excalidraw board (.excalidraw or .excalidraw.svg) into a readable markdown document with region crops and a Scene IR. Use when the user wants a board extracted, converted, or documented — "turn this board into a doc", "make this whiteboard readable", "extract this excalidraw file".
---

# excalidraw-extract

Board → document. The document body carries only facts; judgement is confined,
labelled, and flagged. Never claim overall accuracy.

## The contract (both this skill and any reader depend on it)

**Bucket** — every source element lands in exactly one of:

- `observed` — backed by explicit scene data (text, bindings, containerId,
  frameId, groupIds, a legend). Belongs in the body.
- `inferred` — judgement (proximity, alignment, colour convention, arrowhead
  geometry, reading order). Belongs under **Inferred** / **Needs review**, with
  its basis named.
- `dropped` — present but uninterpreted (freedraw, dangling images). Named in
  **Not interpreted** with location — silence about an element is a defect,
  not a simplification.

**Crop** — every region ships as a `.excalidraw.svg` that is a lossless
projection of the source: original elements, original coordinates, files
entries carried. A crop is provable; a redraw is interpretation. Never redraw.

The Scene IR (`excalikit/scene-ir.schema.json`) is emitted next to the
document — the document serves humans, the IR serves agents, and every claim
in one must exist in the other with the same bucket.

## Process

1. **Run the pipeline** — the deterministic spine does everything code can
   prove:

   ```bash
   python3 -m excalikit.extract.pipeline <board-file> <outdir>
   ```

   It writes `ir.json`, `document.md`, `crops/`. If it fails it names the
   failing stage; report that verbatim — there is NO fallback to reading the
   SVG render paths.

2. **Review the judgement layer** — read `document.md` alongside the rendered
   board (the crops render inline). The pipeline's segmentation, archetypes,
   and reading order are starting points; where you disagree, your correction
   is *inferred* — record it under Inferred/Needs review with its basis, and
   update the IR to match. You may rewrite prose around verbatim text; you may
   never alter verbatim text, invent nodes or edges, or promote an inferred
   claim to observed.

3. **Colour** — see [references/colour.md](references/colour.md). The short
   version: a **legend** on the canvas promotes colour meaning to observed;
   no legend means inferred at best; no pattern means **decoy** discipline —
   silence, zero colour claims.

4. **Check the invariants before finishing** — every element bucketed exactly
   once; verbatim text unmodified; mermaid only for graph-shaped regions and
   only if it parses; Needs review lists every weak claim with its specific
   weakness; no accuracy or success percentage anywhere.

Segmentation precedence, archetype→output mapping, and ordering rules:
[references/extraction.md](references/extraction.md).

## Answering questions about a board

Answer from the document and IR only. If the board does not state it, say "the
board does not say" — a plausible invented answer is the worst failure this
skill can produce. When a claim you rely on sits in Needs review, say so.
