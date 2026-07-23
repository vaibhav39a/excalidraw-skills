"""Generation pipeline: document -> Scene IR -> Excalidraw scene.

The mirror of extraction, sharing its one contract: planning produces a Scene
IR, layout consumes only that IR, and a generated board carries explicit
structure (bindings, named frames, groups, a legend when colour means
anything) so it is machine-readable by construction.
"""
