## 1. Skill branch scaffold

- [x] 1.1 Add the generation branch to the shared `SKILL.md`, keeping IR and bucket vocabulary inline
- [x] 1.2 Disclose layout algorithms and style conventions to `references/generate.md`
- [x] 1.3 Add generation triggers to the description without duplicating the extraction branch's triggers

## 2. Planning

- [x] 2.1 Implement document parsing into Scene IR
- [x] 2.2 Prefer explicit structure — mermaid blocks, tables, nested lists — over prose inference
- [x] 2.3 Mark prose-derived structure as inferred with its basis
- [x] 2.4 Implement ambiguity reporting instead of silent resolution
- [x] 2.5 Verify unstated relationships produce no edges

## 3. Layout engine

- [x] 3.1 Implement layered layout for directed flows
- [x] 3.2 Implement tree layout for hierarchies
- [x] 3.3 Implement grid layout for board and matrix structures
- [x] 3.4 Implement banded layout for layered stacks
- [x] 3.5 Implement algorithm selection driven by IR structure
- [x] 3.6 Verify determinism: same IR and seed produce byte-identical scenes

## 4. Scene emission

- [x] 4.1 Emit shapes with labels bound via `containerId`
- [x] 4.2 Emit arrows with real `startBinding` and `endBinding`
- [x] 4.3 Emit regions as named frames and clusters as groups
- [x] 4.4 Apply colour only where the IR declares a non-decorative role
- [x] 4.5 Draw a legend whenever colour encodes meaning
- [x] 4.6 Emit both `.excalidraw` and `.excalidraw.svg` output forms

## 5. Quality checks

- [x] 5.1 Implement the overlap check, allowing declared containment
- [x] 5.2 Implement the label containment check
- [x] 5.3 Implement edge crossing counting against the algorithm's expected bound
- [x] 5.4 Implement canvas bounds and aspect ratio checks
- [x] 5.5 Implement schema validation and render success checks
- [x] 5.6 Implement reporting of document content that could not be drawn

## 6. Round-trip

- [x] 6.1 Wire the extract → document → generate → extract loop
- [x] 6.2 Implement IR-level comparison excluding geometry
- [x] 6.3 Gate round-trip scoring on prior structural pass
- [x] 6.4 Ensure the scorecard labels round-trip a necessary condition, not evidence of correctness

## 7. Evaluation

- [x] 7.1 Author initial test cases in `evals/evals.json` for the generation branch
- [x] 7.2 Run iteration 1 paired with-skill and without-skill; capture timing and outputs
- [x] 7.3 Author assertions from the observed outputs
- [x] 7.4 Grade, aggregate, and produce the scorecard
- [x] 7.5 Capture human feedback and iterate
- [x] 7.6 Add corpus fixtures only for failure modes observed here
