## ADDED Requirements

### Requirement: Scene IR is the single contract between extraction and generation

The system SHALL define one intermediate representation, the Scene IR, that extraction produces and generation consumes. Both directions SHALL bind to this representation rather than to each other.

The Scene IR SHALL represent: nodes, edges (with direction), regions, groups, text content, colour roles, reading order, and provenance.

#### Scenario: Extraction emits the IR

- **WHEN** an extraction run completes on a board
- **THEN** it produces a Scene IR document that validates against the IR schema

#### Scenario: Generation consumes the IR

- **WHEN** a generation run is given a valid Scene IR document
- **THEN** it produces an Excalidraw scene without needing any information outside that document

#### Scenario: Round-trip is compared on the IR, never on geometry

- **WHEN** a round-trip evaluation compares an original board to a regenerated one
- **THEN** the comparison SHALL be performed on Scene IR documents
- **AND** it SHALL NOT assert equality of element coordinates, because generation invents positions that exist nowhere in the input

### Requirement: Every element lands in exactly one bucket

The Scene IR SHALL classify every element of the source scene into exactly one of three buckets: `observed`, `inferred`, or `dropped`.

- `observed` — supported by explicit scene data: text as written, arrows with real bindings, frame names, container relationships, legend-declared colour meaning.
- `inferred` — derived by judgement: proximity clustering, undeclared colour meaning, reading order, archetype classification.
- `dropped` — present in the source but not interpreted, recorded with element id and location.

#### Scenario: Coverage invariant holds

- **WHEN** a Scene IR document is validated
- **THEN** every element id in the source scene appears in exactly one bucket
- **AND** an element appearing in zero buckets or in more than one bucket fails validation

#### Scenario: Dropped elements are named, not hidden

- **WHEN** an element cannot be interpreted
- **THEN** it is recorded in the `dropped` bucket with its id, type, and canvas position
- **AND** silence about an uninterpretable element is a validation failure

### Requirement: Claims carry provenance

Each claim in the Scene IR SHALL reference the source element ids it derives from, and SHALL record the basis on which it was made.

#### Scenario: An inferred claim states its basis

- **WHEN** a claim is placed in the `inferred` bucket
- **THEN** it records the signal it was derived from, such as `proximity`, `alignment`, `shared-fill`, or `arrowhead-geometry`

#### Scenario: An observed claim is traceable to explicit data

- **WHEN** a claim is placed in the `observed` bucket
- **THEN** it references the specific scene property that supports it, such as `startBinding`, `containerId`, `frameId`, or a legend element id

### Requirement: Colour roles are typed, and decoration is a valid answer

The Scene IR SHALL represent colour semantics as one of: `category`, `status`, `grouping`, `emphasis`, `zone`, `legend-declared`, or `decorative`.

A `decorative` classification means colour carries no meaning and no colour-derived claim may be made from the board.

#### Scenario: Legend promotes colour to observed

- **WHEN** the board contains a legend associating a colour with text
- **THEN** colour claims derived from that legend are classified `legend-declared` and placed in the `observed` bucket

#### Scenario: Colour without a legend stays inferred

- **WHEN** colour appears to encode meaning but no legend is present
- **THEN** the resulting claims are placed in the `inferred` bucket with basis `colour-convention`

#### Scenario: Decorative colour produces no claims

- **WHEN** colour usage shows no consistent pattern
- **THEN** the colour role is `decorative`
- **AND** the IR contains no colour-derived grouping, category, or status claims

### Requirement: Reading order declares its basis rather than being quarantined

Reading order SHALL be recorded as an ordered list of region ids together with the ordering rule that produced it, because order pervades the whole document and cannot be isolated into a single section.

#### Scenario: Ordering rule is recorded

- **WHEN** a reading order is determined
- **THEN** the IR records the rule applied, such as `column-major`, `arrow-following`, `top-to-bottom`, or `canvas-order-fallback`

#### Scenario: Absent ordering signal is recorded as such

- **WHEN** no positional or arrow evidence distinguishes between candidate orders
- **THEN** the rule is recorded as `canvas-order-fallback`
- **AND** the affected regions are marked as low-confidence
