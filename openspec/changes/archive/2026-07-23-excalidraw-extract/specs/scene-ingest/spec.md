## ADDED Requirements

### Requirement: Both Excalidraw file forms are read through one entry point

The skill SHALL accept `.excalidraw` JSON files and `.excalidraw.svg` files containing an embedded scene payload, normalising both to the same scene structure before interpretation begins.

#### Scenario: Embedded payload is unwrapped

- **WHEN** given an `.excalidraw.svg` file
- **THEN** the skill extracts the payload between the payload markers, base64-decodes it, parses the envelope as latin-1, and inflates the byte string with zlib to recover the scene JSON

#### Scenario: Plain JSON is accepted unchanged

- **WHEN** given a `.excalidraw` JSON file
- **THEN** the skill parses it directly and proceeds through the same interpretation path

### Requirement: An unreadable payload fails loudly

The skill SHALL NOT proceed with partial or empty scene data when unwrapping fails. It SHALL report which stage failed.

#### Scenario: Malformed payload is reported

- **WHEN** the payload markers are absent, the base64 is invalid, or inflation fails
- **THEN** the skill reports the failing stage and stops
- **AND** it does not emit a document based on the SVG render paths as a fallback

### Requirement: Image elements and their file payloads are carried through

Excalidraw scenes embed images as elements of type `image` whose `fileId` references an entry in the scene-level `files` dictionary. The skill SHALL preserve this association through ingest, so that any downstream artifact containing an image element also carries its file payload.

#### Scenario: Image payloads survive ingest

- **WHEN** a scene contains image elements with entries in `files`
- **THEN** the normalised scene retains both the elements and their referenced file entries

#### Scenario: Orphaned image reference is disclosed

- **WHEN** an image element's `fileId` has no matching entry in `files`
- **THEN** the element is placed in the `dropped` bucket with a reason rather than failing the run

### Requirement: Scene rendering is available for visual interpretation

The skill SHALL be able to render a scene or a region to an image, so that spatial arrangement is available alongside the extracted element data.

#### Scenario: Both channels available for interpretation

- **WHEN** interpreting a board
- **THEN** the extracted element graph and a rendered image of the board are both available as inputs
- **AND** claims of fact derive from the element data, with the image informing layout judgement only
