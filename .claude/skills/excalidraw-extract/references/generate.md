# Generation rules

## Planning: explicit structure over prose inference

Preference order when reading a document into the IR:

1. **mermaid blocks** — nodes and edges populate the IR directly, observed.
   Node labels are identity: a label already drawn in another section reuses
   that node (this is how a Connections section links regions without
   duplicating boxes).
2. **list items** — a collection; becomes a grid region (matrix).
3. **paragraphs** — blank-line-separated; each paragraph is ONE node's text
   (contiguous lines belong together). Prose regions draw as text, not boxes —
   boxes would turn notes into a grid on re-extraction.
4. Sections named Inferred / Not interpreted / Needs review / Alternative
   readings are paperwork about the document, never drawn.

A colour mapping line — `Colour (legend-declared): #fill = label, ...` — is
scanned in a pre-pass over the whole body (it usually appears after the items
it colours). Item suffixes ` (label)` matching a mapped label become the
node's colour value.

## Layout: deterministic, selected from IR structure

| IR structure | algorithm |
|---|---|
| directed edges | layered: longest-path depth → columns, left to right |
| list collection | grid, up to 3 columns |
| prose | stacked text elements |

Same IR + same seed = byte-identical scene. That determinism is what makes
the geometry checks meaningful.

## Emission: machine-readable by construction

Labels bound via `containerId`; arrows carry real `startBinding`/`endBinding`;
each region is a named frame; clusters are groups; meaningful colour always
draws a legend (original fills when the mapping declares them). A board this
engine drew re-extracts as `observed` throughout — costs nothing at draw time,
and is exactly what round-trip measures.

## Quality gates (code, no judge)

No unintended overlaps · labels inside their shapes · edge crossings within
the layout's bound · sane canvas bounds and aspect · schema-valid elements ·
renders non-empty. Plus the honesty report: document content that could not
be drawn is listed as unrepresentable, never dropped silently.
