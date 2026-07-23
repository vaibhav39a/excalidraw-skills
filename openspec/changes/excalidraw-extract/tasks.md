## 1. Skill scaffold

- [ ] 1.1 Create the skill directory with `SKILL.md`, `references/`, `scripts/`, and `evals/`
- [ ] 1.2 Write the model-invoked description with one trigger per distinct branch, no synonym duplication
- [ ] 1.3 Place the Scene IR contract and bucket vocabulary inline in `SKILL.md` as shared material
- [ ] 1.4 Disclose extraction-only material to `references/`: unwrapping, archetype rules, colour rules
- [ ] 1.5 Establish the leading words (crop, bucket, legend, decoy, wild) and use them consistently

## 2. Ingest

- [ ] 2.1 Wire the unwrap utility from the IR change as the single entry point for both file forms
- [ ] 2.2 Implement loud failure reporting naming the stage that failed
- [ ] 2.3 Wire scene and region rendering for the image channel
- [ ] 2.4 Carry image elements and their `files` entries through ingest; place orphaned image references in the dropped bucket

## 3. Segmentation

- [ ] 3.1 Implement precedence: frames, then groups, then arrow-connected components, then proximity
- [ ] 3.2 Implement proximity clustering for boards with no explicit structure
- [ ] 3.3 Mark proximity-derived segmentation as inferred with its basis
- [ ] 3.4 Verify multi-diagram canvases yield multiple independent regions

## 4. Classification and ordering

- [ ] 4.1 Implement archetype scoring per region
- [ ] 4.2 Record the runner-up archetype and the margin
- [ ] 4.3 Implement reading-order determination across and within regions
- [ ] 4.4 Record the ordering rule applied, including the fallback case
- [ ] 4.5 Route regions to their structural representation: mermaid, table, list, or none

## 5. Colour

- [ ] 5.1 Implement legend detection (swatch paired with text)
- [ ] 5.2 Promote legend-declared colour meaning to the observed bucket, cited to legend element ids
- [ ] 5.3 Classify colour role, including the decorative case
- [ ] 5.4 Suppress all colour-derived claims when the role is decorative
- [ ] 5.5 Detect and report colour-versus-proximity conflict

## 6. Crops

- [ ] 6.1 Implement element subsetting per region with coordinates preserved
- [ ] 6.2 Compute the viewBox and emit `.excalidraw.svg` retaining the embedded payload
- [ ] 6.3 Include the `files` entries referenced by a crop's image elements in the crop payload
- [ ] 6.4 Implement the crop fidelity check: every crop element matches the source by id, version, and properties, and referenced file entries are present
- [ ] 6.5 Verify crops render in a standard markdown viewer

## 7. Document emission

- [ ] 7.1 Emit the header: source, element count, region count, ordering rule, element accounting
- [ ] 7.2 Emit body sections in reading order with verbatim text and embedded crops
- [ ] 7.3 Emit structural representation per region, validating mermaid with a real parser (`@mermaid-js/parser` or `mmdc`), not by eyeballing
- [ ] 7.4 Emit the Inferred section with per-claim basis
- [ ] 7.5 Emit the Not interpreted section with element type and position
- [ ] 7.6 Emit Needs review and Alternative readings
- [ ] 7.7 Assert no global accuracy or confidence percentage appears anywhere in the output
- [ ] 7.8 Save the Scene IR alongside the document and verify document claims agree with IR buckets
- [ ] 7.9 Anchor sections and crops on stable identifiers; verify an unchanged board reproduces its document byte-identically
- [ ] 7.10 Verify a single-region edit changes only that region's section and crop on re-extraction

## 8. Evaluation

- [ ] 8.1 Author two to three initial test cases in `evals/evals.json` with varied phrasing and one boundary case
- [ ] 8.2 Run iteration 1 paired with-skill and without-skill; capture timing and outputs
- [ ] 8.3 Author assertions from the observed outputs
- [ ] 8.4 Grade, aggregate to `benchmark.json`, and produce the scorecard
- [ ] 8.5 Capture human feedback in `feedback.json`
- [ ] 8.6 Iterate: revise the skill from failed assertions, feedback, and transcripts; rerun in a new iteration directory
- [ ] 8.7 Add corpus fixtures for failure modes found here, and only those
- [ ] 8.8 Prune assertions that pass in both configurations
