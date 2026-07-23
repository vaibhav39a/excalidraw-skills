## ADDED Requirements

### Requirement: The document separates fact from inference structurally

The emitted document SHALL place transcription and provable structure in the body, and confine interpretation to clearly labelled sections placed after the body.

#### Scenario: Inferred claims are confined and labelled

- **WHEN** a claim rests on judgement rather than explicit scene data
- **THEN** it appears under a heading identifying it as inferred, never in the body as an assertion

#### Scenario: Each inferred claim states its basis

- **WHEN** an inferred claim is listed
- **THEN** it names the signal it derives from and the strength of that signal

### Requirement: Uninterpreted content is named, not omitted

The document SHALL include a section listing every source element that was not interpreted, with its type and canvas position.

#### Scenario: Freehand strokes are disclosed

- **WHEN** the board contains freehand elements the skill cannot read
- **THEN** they are listed with their count and location and pointed at the crop containing them

#### Scenario: Silent omission fails

- **WHEN** a source element appears in no bucket and in no section
- **THEN** the run is invalid

### Requirement: Regions are emitted as crops that preserve original elements

Each region SHALL be emitted as a `.excalidraw.svg` file containing the subset of source elements belonging to that region, at their original coordinates.

A crop SHALL NOT re-lay-out, realign, or restyle elements. Any redrawn or normalised scene is an interpretation and does not belong in the body.

#### Scenario: Crop fidelity is provable

- **WHEN** a crop is emitted
- **THEN** every element in it matches an element in the source scene by id, version, and properties

#### Scenario: Crop is embedded and renders

- **WHEN** the document references a crop
- **THEN** it embeds it as an image reference that renders in standard markdown viewers
- **AND** the crop retains its embedded scene payload

### Requirement: Text is reproduced verbatim in the body

Text drawn from the board SHALL appear in the document exactly as written, without correction, paraphrase, or completion.

#### Scenario: Text is not silently corrected

- **WHEN** board text contains a typo, an abbreviation, or an incomplete phrase
- **THEN** the document reproduces it unchanged
- **AND** any expansion or correction appears only as an inferred claim

### Requirement: Structural representation is chosen per region and validates

Mermaid SHALL be emitted only for regions whose archetype is graph-shaped, and any emitted mermaid SHALL parse.

#### Scenario: Emitted mermaid parses

- **WHEN** mermaid is included for a region
- **THEN** it parses without error

#### Scenario: Edges reflect real bindings where they exist

- **WHEN** arrows carry `startBinding` and `endBinding`
- **THEN** the corresponding edges are emitted as observed
- **AND** edges derived from arrowhead geometry alone are emitted as inferred

### Requirement: The document declares uncertainty in two dedicated sections

The document SHALL include a Needs review section listing specific low-confidence claims with their basis, and an Alternative readings section naming runner-up interpretations and what would change under them.

The document SHALL NOT report an overall accuracy or confidence percentage.

#### Scenario: Weak claims are surfaced specifically

- **WHEN** a claim rests on a weak signal such as alignment or shared fill with no binding
- **THEN** it appears in Needs review naming the specific claim and the specific weakness

#### Scenario: No global success claim is made

- **WHEN** the document is emitted
- **THEN** it contains no statement of overall accuracy or percentage of success
- **AND** coverage figures, where reported, are described as accounting for elements rather than as correctness

### Requirement: The document header carries provenance and coverage

The document SHALL open with the source file, element count, region count, the ordering rule applied, and the element accounting.

#### Scenario: Header states the accounting

- **WHEN** a document is emitted
- **THEN** the header reports how many source elements were observed, inferred, and dropped
