## Why

An Excalidraw board holding an architecture diagram and its explanation is legible to a human in seconds and opaque to an agent entirely. The scene is an unordered element array with absolute coordinates, and in `.excalidraw.svg` form it sits under three layers of encoding. The goal is a readable document from a messy board, with anything inferred clearly marked as inferred rather than presented as fact.

## What Changes

- **A skill that turns a board into a document** — prose in reading order, with the structure it found stated explicitly.
- **Crops as the visual artifact** — each region is emitted as a `.excalidraw.svg` containing a subset of the original elements at their original coordinates. A crop is a lossless projection, not a redraw, so it can be proven faithful by element equality. `.excalidraw.svg` renders inline for humans and carries the full scene payload for agents.
- **Mermaid as a structural index, not as the picture** — emitted only where a region is genuinely graph-shaped. Non-graph regions get tables or lists instead of being forced into a diagram type.
- **Three buckets in the output** — observed, inferred, and not-interpreted, with every source element in exactly one.
- **Uncertainty as a product feature** — a "Needs review" section listing specific low-confidence claims with their basis, and an "Alternative readings" section naming runner-up interpretations.
- **Colour handled with a legend rule and a decoy rule** — colour meaning is inference unless a legend on the canvas declares it, and decorative colour must produce no claims at all.
- **The Scene IR ships with the document** — the IR is saved alongside the markdown as the agent-facing artifact, not discarded as internal state. The document serves humans; the IR serves agents; one extraction produces both.
- **One board, one document** — each board becomes its own document. Merging related boards into one cross-linked document is deliberately out of scope for now; complexity is added later if needed.
- **Boards are living** — the same board will be re-extracted after edits. Output is deterministic and anchored on stable identifiers, so re-running on a changed board produces a diff proportional to what changed on the canvas rather than a rewrite.

## Capabilities

### New Capabilities
- `scene-ingest`: reading `.excalidraw` and `.excalidraw.svg`, unwrapping the embedded payload, and normalising to a scene.
- `scene-interpretation`: region segmentation, archetype classification, reading-order determination, and colour role assignment.
- `document-emission`: the document contract — buckets, crops, structural index, uncertainty sections, and the ordering declaration.

### Modified Capabilities
None.

## Impact

- Depends on `scene-ir-and-eval-harness` for the Scene IR contract, the bucket vocabulary, and the measurement instrument. That change must land first.
- Skill structure follows `writing-great-skills`: extraction-only material sits behind a context pointer, shared IR and bucket vocabulary stays inline.
- Evaluation follows the harness defined in the prior change — paired with-skill and without-skill runs, assertions authored after the first round of outputs.
- The corpus grows in response to failures found here rather than being built out in advance.
