## 1. Scene IR

- [ ] 1.1 Write the Scene IR JSON Schema covering nodes, edges with direction, regions, groups, text, colour roles, reading order, and provenance
- [ ] 1.2 Define the bucket vocabulary (`observed` / `inferred` / `dropped`) and the basis enum for inferred claims
- [ ] 1.3 Implement an IR validator enforcing the exactly-one-bucket coverage invariant
- [ ] 1.4 Implement IR-level equality comparison for round-trip use, ignoring geometry
- [ ] 1.5 Write IR unit tests including negative cases: element in zero buckets, element in two buckets

## 2. Scene unwrapping utility

- [ ] 2.1 Implement the `.excalidraw.svg` unwrap chain (base64 → latin-1 JSON envelope → zlib wbits 15 → scene JSON)
- [ ] 2.2 Handle plain `.excalidraw` JSON input through the same entry point
- [ ] 2.3 Add a negative test for a malformed or absent payload that fails loudly rather than silently returning empty

## 3. Fixture generator

- [ ] 3.1 Define the fixture spec format, declaring content, structure, region segmentation, reading order, and colour role
- [ ] 3.2 Implement seeded, deterministic scene emission from a fixture spec
- [ ] 3.3 Implement layout templates in code for the six seed families
- [ ] 3.4 Emit Scene IR ground truth alongside each fixture, marking which facts are explicit and which are left to inference
- [ ] 3.5 Include a question set with ground-truth answers in the fixture spec format, with at least one "the board does not say" question per fixture
- [ ] 3.6 Verify determinism: two runs at the same seed produce byte-identical scenes

## 4. Seed corpus

- [ ] 4.1 Author fixture spec: document layout with unambiguous reading order
- [ ] 4.2 Author fixture spec: linear flow with bound arrows
- [ ] 4.3 Author fixture spec: nested containment
- [ ] 4.4 Author fixture spec: mixed multi-diagram canvas
- [ ] 4.5 Author fixture spec: colour decoy, ground truth asserting no colour claim is correct
- [ ] 4.6 Author fixture spec: legend-declared colour, ground truth requiring the colour mapping to be extracted as observed
- [ ] 4.7 Author fixture spec: deliberately messy board
- [ ] 4.8 Implement the degradation passes (strip `frameId`, strip `groupIds`, unbind arrows, jitter coordinates)
- [ ] 4.9 Implement the corpus self-consistency check asserting each scene satisfies its own spec
- [ ] 4.10 Render the corpus to images and review a sample by eye

## 5. Eval harness — runner

- [ ] 5.1 Define the `evals/evals.json` format (prompt, expected output, files, assertions)
- [ ] 5.2 Implement paired with-skill / without-skill run spawning with clean context per run
- [ ] 5.3 Implement previous-version snapshot baseline as an alternative to the no-skill run
- [ ] 5.4 Capture `timing.json` (tokens, duration) per run
- [ ] 5.5 Create the `iteration-N/` workspace layout

## 6. Eval harness — grading

- [ ] 6.1 Implement script-layer checks: coverage, text fidelity, crop equality, mermaid parseability, schema validity, determinism
- [ ] 6.2 Implement ground-truth metrics: node and edge F1, direction errors counted separately, segmentation ARI, reading-order Kendall tau against a set of acceptable orders
- [ ] 6.3 Implement over-claiming metrics: hallucination rate, decoy susceptibility, asymmetrically weighted bucket misplacement
- [ ] 6.4 Implement calibration scoring: the confidence-by-correctness matrix, flagged-error recall, flag precision
- [ ] 6.5 Implement round-trip scoring gated on prior structural pass
- [ ] 6.6 Implement task-based grading: answer fixture questions from the document alone, failing confident answers to "not stated" questions
- [ ] 6.7 Implement blind version-to-version comparison with unlabelled, order-randomised outputs
- [ ] 6.8 Emit `grading.json` with per-assertion evidence

## 7. Eval harness — reporting

- [ ] 7.1 Aggregate to `benchmark.json` with the with/without delta for pass rate, tokens, and duration
- [ ] 7.2 Render the scorecard with tiers kept separate and no global accuracy figure
- [ ] 7.3 Report splits (`clean`, `degraded`, `adversarial`, `wild`) as separate lines
- [ ] 7.4 Emit the fixed "what this does not measure" section on every scorecard
- [ ] 7.5 Implement `feedback.json` capture for per-test-case human review
- [ ] 7.6 Implement the non-discriminating assertion report (passes in both configurations, fails in both)

## 8. Verification

- [ ] 8.1 Run the harness end to end against a trivial stub converter to prove the instrument works before any real skill exists
- [ ] 8.2 Confirm the stub scores near zero on structure while still passing gates, demonstrating the tiers are independent
- [ ] 8.3 Designate and document the locked regression subset
