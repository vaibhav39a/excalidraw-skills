## ADDED Requirements

### Requirement: A document is planned into Scene IR before anything is drawn

The skill SHALL convert a document into a Scene IR document as a distinct step, and layout SHALL operate only on that IR.

#### Scenario: Planning is separable from drawing

- **WHEN** a document is given
- **THEN** a Scene IR document is produced and can be inspected before any scene is emitted

#### Scenario: Layout consumes only the IR

- **WHEN** layout runs
- **THEN** it requires no information from the source document beyond what the IR carries

### Requirement: Content the document does not state is not invented

The skill SHALL NOT add nodes, edges, or relationships that the source document does not support. Where a document is ambiguous about structure, the skill SHALL report the ambiguity rather than resolve it silently.

#### Scenario: Unstated relationship is not drawn

- **WHEN** a document names two components without stating a relationship between them
- **THEN** no edge is drawn between them

#### Scenario: Ambiguity is reported

- **WHEN** a document admits more than one plausible structure
- **THEN** the skill reports the alternatives rather than choosing one silently

### Requirement: Structural source is preferred over prose inference

Where a document contains explicit structure — mermaid blocks, tables, nested lists — the skill SHALL derive the IR from that structure in preference to inferring it from prose.

#### Scenario: Mermaid in the document drives the graph

- **WHEN** the document contains a mermaid diagram
- **THEN** its nodes and edges populate the IR directly

#### Scenario: Prose-derived structure is marked

- **WHEN** structure is inferred from prose alone
- **THEN** the resulting IR claims carry the inferred bucket and their basis
