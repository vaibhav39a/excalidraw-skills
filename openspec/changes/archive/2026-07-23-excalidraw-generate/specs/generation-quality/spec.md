## ADDED Requirements

### Requirement: Generated scenes satisfy geometry invariants

A generated scene SHALL satisfy checks that require no model judgement: no unintended element overlaps, every label contained within its shape, edge crossings within a declared bound, and canvas bounds and aspect ratio within sane limits.

#### Scenario: Overlap check

- **WHEN** a scene is generated
- **THEN** no two elements overlap except where the IR declares containment

#### Scenario: Label containment check

- **WHEN** a label is bound to a shape
- **THEN** the rendered label fits within that shape's bounds

#### Scenario: Crossing bound check

- **WHEN** a graph is laid out
- **THEN** the edge crossing count is reported and compared against the layout algorithm's expected bound

### Requirement: Generated scenes are valid Excalidraw

A generated scene SHALL validate against the Excalidraw element schema and SHALL open without error in Excalidraw.

#### Scenario: Schema validity

- **WHEN** a scene is generated
- **THEN** it validates against the element schema

#### Scenario: Renders without error

- **WHEN** a generated scene is rendered
- **THEN** rendering completes and produces a non-empty image

### Requirement: Round-trip is evaluated on the IR and gated on structural pass

Round-trip evaluation SHALL compare Scene IR documents, never element geometry, because generation invents coordinates absent from its input.

Round-trip SHALL be scored only on cases that already passed structural evaluation, so that consistent error in both directions is not recorded as success.

#### Scenario: IR-level comparison

- **WHEN** a board is extracted, rendered to a document, regenerated, and re-extracted
- **THEN** the two Scene IR documents are compared for equality of nodes, edges, regions, and order
- **AND** element coordinates are excluded from the comparison

#### Scenario: Round-trip success is not reported as correctness

- **WHEN** round-trip stability is reported
- **THEN** it is described as a necessary condition and not as evidence that the interpretation is correct

### Requirement: Generation reports what it could not represent

Where the source document contains content that cannot be expressed in a scene, the skill SHALL report it rather than dropping it silently.

#### Scenario: Unrepresentable content is named

- **WHEN** a document contains content with no visual representation
- **THEN** the skill lists it as not drawn, with a reason
