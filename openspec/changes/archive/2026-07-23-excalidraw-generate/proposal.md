## Why

The skill is meant to be complete in both directions: a board becomes a document, and a document becomes a board. Generation is what makes the Scene IR earn its place — with both directions binding to one representation, round-trip evaluation becomes possible, which is the strongest accuracy signal available that needs no human annotation.

## What Changes

- **A skill branch that turns a document into an Excalidraw board** — planning the document into Scene IR, then laying that IR out as a scene.
- **Deterministic layout in code** — layered layout for flows, tree layout for hierarchies, grid for boards. Seeded and repeatable, not authored per-run by a model.
- **Geometry checks that need no judge** — no unintended overlaps, labels contained within their shapes, edge crossings bounded, canvas bounds sane.
- **Explicit bindings on output** — generated arrows carry real `startBinding` and `endBinding`, and generated regions carry frames and groups, so a generated board is machine-readable by construction.
- **Round-trip evaluation on the IR** — generate, re-extract, compare Scene IR. Never compared on geometry, because generation must invent coordinates that exist nowhere in its input.

## Capabilities

### New Capabilities
- `scene-planning`: turning a document into a Scene IR — identifying nodes, edges, regions, and the structure to draw.
- `scene-layout`: deterministic placement of an IR into an Excalidraw scene.
- `generation-quality`: the geometry invariants a generated scene must satisfy.

### Modified Capabilities
None.

## Impact

- Depends on `scene-ir-and-eval-harness` for the IR contract and the harness.
- Pairs with `excalidraw-extract` for round-trip evaluation; each is independently useful and neither depends on the other directly.
- Reuses the palette and aesthetic conventions of the existing `excalidraw-diagram-skill`, but replaces model-authored layout with a deterministic layout engine.
- Shares one `SKILL.md` with the extraction branch, following `writing-great-skills` progressive disclosure: shared IR and bucket vocabulary inline, generation-only layout material behind a context pointer.
