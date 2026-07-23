# scene-interpretation

### Requirement: Segmentation precedes classification

The skill SHALL first determine how many distinct diagrams or content regions exist on the canvas, and only then classify each region, because a real board commonly holds several unrelated sketches plus loose notes.

Explicit structure SHALL take precedence over inferred structure when both are present: frames, then groups, then arrow-connected components, then proximity.

#### Scenario: Explicit structure wins

- **WHEN** a board defines frames or groups
- **THEN** those define region boundaries
- **AND** proximity clustering is not used to override them

#### Scenario: Multi-diagram canvas yields multiple regions

- **WHEN** a board holds several unconnected clusters
- **THEN** each becomes its own region with its own archetype and its own section in the document

#### Scenario: Proximity-only segmentation is marked inferred

- **WHEN** regions are derived from proximity alone with no frames, groups, or bindings
- **THEN** the segmentation claim is placed in the `inferred` bucket with basis `proximity`

### Requirement: Archetype classification drives output shape and records its runner-up

Each region SHALL be classified into a layout archetype, and the archetype SHALL determine the structural representation used for that region.

When two archetypes score closely, the runner-up SHALL be recorded.

#### Scenario: Graph-shaped region gets a graph representation

- **WHEN** a region is classified as a flow, state machine, or hierarchy
- **THEN** the structural index for that region is emitted as the corresponding mermaid diagram type

#### Scenario: Non-graph region is not forced into a diagram

- **WHEN** a region is classified as a document layout, matrix, or prose block
- **THEN** no mermaid is emitted for it
- **AND** a table or nested list is used where structure exists

#### Scenario: Close classification surfaces the alternative

- **WHEN** the top two archetype scores are within a narrow margin
- **THEN** the runner-up is reported in the Alternative readings section together with what the output would have been under that reading

### Requirement: Reading order is determined and its rule declared

The skill SHALL determine a reading order across regions and within each region, and SHALL state the rule that produced it at the top of the document.

#### Scenario: Ordering rule appears in the document

- **WHEN** a document is emitted
- **THEN** it states the ordering rule applied, such as column-major with a detected column count

#### Scenario: Absent ordering signal is disclosed

- **WHEN** no positional or arrow evidence distinguishes candidate orders
- **THEN** the fallback rule is named
- **AND** the affected regions are listed in the Needs review section

### Requirement: Colour is interpreted only with a basis

The skill SHALL search for a legend before interpreting colour. Colour meaning declared by a legend is `observed`; colour meaning without a legend is `inferred`; colour showing no consistent pattern is `decorative` and yields no claims.

#### Scenario: Legend is found and used

- **WHEN** the board contains swatches paired with text
- **THEN** the colour-to-meaning mapping is treated as observed and cited to the legend element ids

#### Scenario: Consistent colour without a legend is inferred

- **WHEN** colour correlates with an apparent grouping and no legend exists
- **THEN** the claim is emitted in the `inferred` bucket with basis `colour-convention`

#### Scenario: Decorative colour produces silence

- **WHEN** colour usage shows no consistent pattern
- **THEN** the document makes no claim about colour meaning
- **AND** no colour-derived grouping appears anywhere in the output

#### Scenario: Colour conflicting with proximity is disclosed

- **WHEN** colour grouping and proximity grouping disagree
- **THEN** both readings are reported and the conflict is named in Needs review
