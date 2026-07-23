## ADDED Requirements

### Requirement: Layout is deterministic and seeded

Given the same Scene IR and the same seed, layout SHALL produce byte-identical Excalidraw scenes.

#### Scenario: Repeated generation is stable

- **WHEN** the same IR is laid out twice with the same seed
- **THEN** the two scenes are byte-identical

### Requirement: Layout algorithm is selected from the IR structure

The skill SHALL select a layout algorithm from the structure of the IR: layered placement for directed flows, tree placement for hierarchies, grid placement for board and matrix structures, and banded placement for layered stacks.

#### Scenario: Directed flow is laid out in layers

- **WHEN** the IR describes a directed acyclic flow
- **THEN** nodes are placed in layers following edge direction

#### Scenario: Hierarchy is laid out as a tree

- **WHEN** the IR describes a parent-child hierarchy
- **THEN** nodes are placed as a tree with consistent level spacing

### Requirement: Generated scenes carry explicit structure

Generated arrows SHALL carry `startBinding` and `endBinding` referencing real elements. Generated regions SHALL be expressed as frames with names, and generated clusters as groups. Labels SHALL be bound to their shapes via `containerId`.

This makes a generated board machine-readable by construction rather than requiring inference to read back.

#### Scenario: Arrows are bound, not merely positioned

- **WHEN** an edge is drawn
- **THEN** the arrow element carries `startBinding` and `endBinding` referencing the connected elements

#### Scenario: Regions become named frames

- **WHEN** the IR carries regions
- **THEN** each is emitted as a frame with its name set

### Requirement: Colour encoding is applied only where the IR declares a role

Colour SHALL be applied to encode meaning only where the IR carries a colour role other than decorative. Where colour encodes meaning, the scene SHALL include a legend.

#### Scenario: Meaningful colour gets a legend

- **WHEN** colour encodes a category or status
- **THEN** a legend associating each colour with its meaning is drawn on the canvas

#### Scenario: Absent colour role produces neutral styling

- **WHEN** the IR carries no colour role
- **THEN** the scene uses neutral styling and encodes no meaning in colour
