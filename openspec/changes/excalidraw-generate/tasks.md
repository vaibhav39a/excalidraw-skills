## 1. Skill branch scaffold

- [ ] 1.1 Add the generation branch to the shared `SKILL.md`, keeping IR and bucket vocabulary inline
- [ ] 1.2 Disclose layout algorithms and style conventions to `references/generate.md`
- [ ] 1.3 Add generation triggers to the description without duplicating the extraction branch's triggers

## 2. Planning

- [ ] 2.1 Implement document parsing into Scene IR
- [ ] 2.2 Prefer explicit structure — mermaid blocks, tables, nested lists — over prose inference
- [ ] 2.3 Mark prose-derived structure as inferred with its basis
- [ ] 2.4 Implement ambiguity reporting instead of silent resolution
- [ ] 2.5 Verify unstated relationships produce no edges

## 3. Layout engine

- [ ] 3.1 Implement layered layout for directed flows
- [ ] 3.2 Implement tree layout for hierarchies
- [ ] 3.3 Implement grid layout for board and matrix structures
- [ ] 3.4 Implement banded layout for layered stacks
- [ ] 3.5 Implement algorithm selection driven by IR structure
- [ ] 3.6 Verify determinism: same IR and seed produce byte-identical scenes

## 4. Scene emission

- [ ] 4.1 Emit shapes with labels bound via `containerId`
- [ ] 4.2 Emit arrows with real `startBinding` and `endBinding`
- [ ] 4.3 Emit regions as named frames and clusters as groups
- [ ] 4.4 Apply colour only where the IR declares a non-decorative role
- [ ] 4.5 Draw a legend whenever colour encodes meaning
- [ ] 4.6 Emit both `.excalidraw` and `.excalidraw.svg` output forms

## 5. Quality checks

- [ ] 5.1 Implement the overlap check, allowing declared containment
- [ ] 5.2 Implement the label containment check
- [ ] 5.3 Implement edge crossing counting against the algorithm's expected bound
- [ ] 5.4 Implement canvas bounds and aspect ratio checks
- [ ] 5.5 Implement schema validation and render success checks
- [ ] 5.6 Implement reporting of document content that could not be drawn

## 6. Round-trip

- [ ] 6.1 Wire the extract → document → generate → extract loop
- [ ] 6.2 Implement IR-level comparison excluding geometry
- [ ] 6.3 Gate round-trip scoring on prior structural pass
- [ ] 6.4 Ensure the scorecard labels round-trip a necessary condition, not evidence of correctness

## 7. Evaluation

- [ ] 7.1 Author initial test cases in `evals/evals.json` for the generation branch
- [ ] 7.2 Run iteration 1 paired with-skill and without-skill; capture timing and outputs
- [ ] 7.3 Author assertions from the observed outputs
- [ ] 7.4 Grade, aggregate, and produce the scorecard
- [ ] 7.5 Capture human feedback and iterate
- [ ] 7.6 Add corpus fixtures only for failure modes observed here
