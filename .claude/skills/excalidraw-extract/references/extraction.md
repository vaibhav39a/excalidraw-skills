# Extraction rules

## Segmentation — step zero, precedence is absolute

How many distinct things are on this canvas? Decide before classifying
anything; a wrong boundary makes every downstream claim confidently wrong.

    frames  >  groups  >  bound-arrow connectivity  >  proximity
    ─────── observed ──────────────────────────────   inferred

Explicit structure may never be overridden by proximity. A proximity-only
region is always inferred (basis `proximity`) and always appears in Needs
review. Bound labels travel with their container; arrows travel with the
region holding both endpoints.

## Archetype → output shape

Mermaid is a structural index, not the picture — it states the structure the
extraction believes it found, in parseable form. Emit it ONLY for graph-shaped
regions; forcing graph syntax onto prose or a grid produces confident nonsense.

| archetype | output |
|---|---|
| linear-flow, state-machine, tree, nested-containment | `flowchart` mermaid |
| matrix, kanban | table |
| prose, document-layout | verbatim text in reading order, no diagram |
| legend | colour mapping statement |
| mixed-canvas | segment further; each sub-region gets its own shape |

When the top two archetype scores are within 0.15, record the runner-up in
**Alternative readings** with what would change under that reading — a named
alternative is more actionable than a confidence number.

## Reading order — declared, never quarantined

Order pervades the document, so its basis is stated in the header, not tucked
in a section:

- `arrow-following` — bound arrows give a direction; source region first
- `column-major` — distinct x-clusters; within a cluster, top to bottom
  (a full-width masthead shares the left cluster and sorts by y)
- `top-to-bottom` — vertically stacked regions
- `canvas-order-fallback` — nothing distinguishes candidate orders; the
  affected regions go in Needs review

## Edges

`startBinding`/`endBinding` → observed. No bindings → endpoints inferred from
arrowhead geometry, bucket inferred, ALWAYS flagged, always in Needs review
(the arrow could attach elsewhere; a bound label resolves to its container).

## Stable anchors — boards are living

Region ids derive from frame names (`region-frame-<name>`), group ids, or
x-sorted auto-index. Crop filenames follow region ids. Re-extraction of an
unchanged board is byte-identical; an edit confined to one region changes only
that region's section and crop.
