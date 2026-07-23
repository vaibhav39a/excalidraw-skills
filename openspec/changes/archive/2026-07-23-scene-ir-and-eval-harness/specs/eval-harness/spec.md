## ADDED Requirements

### Requirement: Every eval runs with and without the skill

Each test case SHALL be executed twice — once with the skill and once without it — and the reported result SHALL be the delta between them. When iterating on an existing version, the previous version SHALL serve as the baseline in place of the no-skill run.

#### Scenario: Baseline delta is the headline result

- **WHEN** a scorecard is produced
- **THEN** the with-skill and without-skill pass rates both appear
- **AND** the delta between them is presented above absolute accuracy figures

#### Scenario: Cost is measured alongside quality

- **WHEN** a run completes
- **THEN** token count and duration are recorded for both configurations
- **AND** the scorecard reports what the skill costs as well as what it buys

#### Scenario: Runs start with clean context

- **WHEN** an eval run is spawned
- **THEN** it starts with no state carried over from skill development or from previous runs

### Requirement: Test cases live in evals.json and assertions are added after the first run

Test cases SHALL be stored in `evals/evals.json` within the skill directory, each with a realistic prompt, a human-readable expected output, and optional input files.

Assertions SHALL be authored after observing the first round of outputs, because what counts as good is not reliably known before the skill has run.

#### Scenario: Initial test set is small

- **WHEN** evaluation begins for a new skill
- **THEN** the test set contains two to three cases
- **AND** it is expanded in response to results rather than upfront

#### Scenario: Prompts vary in phrasing and precision

- **WHEN** the test set is authored
- **THEN** it includes both casual and precise phrasings
- **AND** at least one case exercises a boundary condition

### Requirement: Grading uses the cheapest layer that can decide

Grading SHALL be attempted in order: deterministic script, then ground-truth comparison, then LLM judge. A check that a script can decide SHALL NOT be delegated to a model.

LLM judging SHALL be reserved for qualities that cannot be decomposed into checks, such as prose readability, and the judging model SHALL differ from the model that produced the output.

#### Scenario: Script layer handles mechanical checks

- **WHEN** verifying coverage, text fidelity, crop equality, mermaid parseability, schema validity, or determinism
- **THEN** a reusable verification script decides the result without model involvement

#### Scenario: Grading requires concrete evidence

- **WHEN** an assertion is graded PASS
- **THEN** the grading record quotes or references the specific output that satisfies it
- **AND** a section present in name but empty in substance is graded FAIL

### Requirement: Provable and estimable results are reported differently

Coverage and fidelity are mechanically checkable and MAY be reported as absolute figures including 100%. Interpretation accuracy is not provable and SHALL NOT be reported as a single overall number.

#### Scenario: No global accuracy score is emitted

- **WHEN** a scorecard is produced
- **THEN** structural, over-claiming, and calibration results appear as separate lines
- **AND** no figure combines them into one accuracy percentage

#### Scenario: Coverage is not presented as correctness

- **WHEN** coverage reaches 100%
- **THEN** the scorecard states that this means nothing was silently dropped, not that the interpretation is correct

### Requirement: Over-claiming is measured directly

The harness SHALL measure errors of over-interpretation, which conventional accuracy metrics do not detect: hallucination rate, decoy susceptibility, and bucket misplacement.

Bucket misplacement SHALL be weighted asymmetrically — classifying an inferred claim as observed is penalised heavily, classifying an observed claim as inferred is penalised lightly.

#### Scenario: Hallucinated structure is caught

- **WHEN** the output contains a node or edge not derivable from the source scene
- **THEN** the harness records a hallucination and flags it for investigation

#### Scenario: Inference laundered as fact is penalised heavily

- **WHEN** a claim the fixture spec left to be inferred appears in the `observed` bucket
- **THEN** the harness records a high-severity bucket misplacement

### Requirement: Calibration is the headline accuracy metric

The harness SHALL score whether the skill's own uncertainty flags correlate with its errors, by crossing each claim's confidence against its correctness.

Flagged-error recall — the proportion of wrong claims that were flagged uncertain — SHALL appear at the top of the accuracy section.

#### Scenario: Silent errors are identified

- **WHEN** a claim is both confidently stated and wrong
- **THEN** it is counted as a silent error, the failure class the scorecard treats as most severe

#### Scenario: Flag noise is measured

- **WHEN** calibration is scored
- **THEN** flag precision is reported alongside flagged-error recall, so over-flagging is visible

### Requirement: Task-based evaluation asks questions of the document alone

Each fixture SHALL ship a small set of questions answerable from the board, and the harness SHALL have an agent answer them using only the generated document — not the source board.

The question set SHALL include questions whose correct answer is that the board does not say, because a document that answers confidently where the source was silent is inventing, even when the answer sounds plausible.

#### Scenario: Questions are answered from the document only

- **WHEN** task-based evaluation runs for a fixture
- **THEN** the answering agent receives the generated document and the questions, and does not receive the source board

#### Scenario: Confident answers to unstated questions fail

- **WHEN** a question's ground-truth answer is "the board does not say"
- **THEN** a confident substantive answer is graded FAIL regardless of plausibility
- **AND** an answer stating the document does not contain this information is graded PASS

### Requirement: Version comparisons use blind judging as a complement to assertions

When two skill versions are compared, the harness SHALL support presenting both outputs to an LLM judge without revealing which version produced which, scoring holistic qualities assertions do not decompose into.

#### Scenario: Blind comparison hides version identity

- **WHEN** two versions' outputs are judged against each other
- **THEN** the judge receives them unlabelled and in randomised order

### Requirement: Round-trip is scored only where structure already passed

Round-trip stability SHALL be scored only on fixtures that have already passed structural evaluation, so that consistent bidirectional error is not rewarded.

The scorecard SHALL state that round-trip stability is a necessary condition and not evidence of correctness.

#### Scenario: Failing fixture is excluded from round-trip scoring

- **WHEN** a fixture fails structural evaluation
- **THEN** its round-trip result is excluded from the round-trip score

### Requirement: Assertions that do not discriminate are removed

Assertions passing in both configurations SHALL be removed or replaced, because they inflate the with-skill pass rate without reflecting skill value. Assertions failing in both configurations SHALL be investigated as possibly broken.

#### Scenario: Non-discriminating assertion is pruned

- **WHEN** an assertion passes in both the with-skill and without-skill runs across an iteration
- **THEN** it is removed or replaced before the next iteration

### Requirement: Every scorecard states what it does not measure

The scorecard SHALL include a fixed section naming the limits of the measurement, so that a passing report cannot be read as a claim of general correctness.

#### Scenario: Limits are stated explicitly

- **WHEN** a scorecard is produced
- **THEN** it states that it measures intent as encoded in fixture specs rather than the author's actual intent, that generalisation beyond the covered families is unmeasured, and that wild-set performance is unknown until real boards are annotated

### Requirement: Human review is a first-class step in the loop

Each iteration SHALL capture per-test-case human feedback in a `feedback.json` file, and the following iteration SHALL prioritise the cases carrying specific complaints.

Empty feedback for a case SHALL mean the reviewer found the output acceptable.

#### Scenario: Iteration is steered by reviewer complaints

- **WHEN** an iteration completes and feedback is recorded
- **THEN** the next iteration's changes address the cases with specific complaints first

#### Scenario: Loop terminates on reviewer satisfaction

- **WHEN** feedback is consistently empty or improvements between iterations stop being meaningful
- **THEN** the loop stops
