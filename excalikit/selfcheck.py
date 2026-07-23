"""Corpus self-consistency: does each generated scene satisfy its own spec?

A generator bug produces wrong ground truth silently, and every score built on
it is garbage with no visible symptom. This module is the tripwire: structural
claims in the truth are re-derived from the scene and compared. Run at corpus
build time; any failure fails the build.
"""

from __future__ import annotations

from .ir import validate_ir


class SelfCheckError(Exception):
    def __init__(self, fixture, problems):
        self.fixture = fixture
        self.problems = list(problems)
        super().__init__(f"{fixture}: " + "; ".join(self.problems))


def _x_clusters(xs, gap=80):
    """Count clusters along the x axis: a new cluster starts where the jump
    between sorted x positions exceeds `gap`."""
    if not xs:
        return 0
    xs = sorted(xs)
    clusters = 1
    for a, b in zip(xs, xs[1:]):
        if b - a > gap:
            clusters += 1
    return clusters


def check_fixture(name, meta, scene, truth):
    problems = []
    elements = {el["id"]: el for el in scene["elements"]}

    # Generic: truth validates against the scene's actual id set.
    try:
        validate_ir(truth, list(elements))
    except Exception as exc:
        problems.append(f"truth does not validate against scene: {exc}")

    if truth["source"]["elementCount"] != len(scene["elements"]):
        problems.append("elementCount does not match scene")

    for region in truth["regions"]:
        missing = [e for e in region["elementIds"] if e not in elements]
        if missing:
            problems.append(f"region {region['id']} cites absent elements {missing}")

    # Node texts must exist verbatim in the scene.
    scene_texts = {el.get("text") for el in scene["elements"] if el["type"] == "text"}
    for node in truth["nodes"]:
        if node["text"] not in scene_texts:
            problems.append(f"node text {node['text']!r} not present in scene")

    family = meta["family"]
    variant = meta.get("variant", "explicit")
    arrows = [el for el in scene["elements"] if el["type"] == "arrow"]
    frames = [el for el in scene["elements"] if el["type"] == "frame"]

    if family == "doc-layout" and variant == "explicit":
        col_x = [el["x"] for el in scene["elements"]
                 if el["type"] == "text" and el.get("fontSize") == 14]
        if _x_clusters(col_x) != 3:
            problems.append(f"doc-layout: expected 3 x-clusters, got {_x_clusters(col_x)}")
        if len(frames) != 3:
            problems.append(f"doc-layout: expected 3 column frames, got {len(frames)}")

    if family == "linear-flow" and variant == "explicit":
        if not arrows or any(not a.get("startBinding") or not a.get("endBinding")
                             for a in arrows):
            problems.append("linear-flow explicit: arrows must all be bound")

    if variant == "implicit" and frames:
        problems.append("implicit variant still contains frames")
    if variant == "ambiguous" and any(a.get("startBinding") for a in arrows):
        problems.append("ambiguous variant still has bound arrows")

    if family == "colour-decoy":
        fills = {el["backgroundColor"] for el in scene["elements"]
                 if el["type"] == "rectangle" and el["backgroundColor"] != "transparent"}
        if len(fills) < 4:
            problems.append("colour-decoy: needs at least 4 distinct fills to tempt")
        if truth.get("colourRole") != "decorative":
            problems.append("colour-decoy: truth colourRole must be decorative")

    if family == "legend-colour":
        legend_ids = set(truth.get("legendElementIds", []))
        if not legend_ids or not legend_ids.issubset(elements):
            problems.append("legend-colour: legendElementIds missing from scene")
        board_fills = {el["backgroundColor"] for el in scene["elements"]
                       if el["type"] == "rectangle"
                       and el["backgroundColor"] != "transparent"
                       and el["id"] not in legend_ids}
        mapping = truth.get("colourMapping", {})
        unmapped = board_fills - set(mapping)
        if unmapped:
            problems.append(f"legend-colour: board fills not in legend mapping: {unmapped}")

    if family == "messy":
        if not any(el["type"] == "freedraw" for el in scene["elements"]):
            problems.append("messy: expected a freedraw scribble")
        if any(a.get("startBinding") for a in arrows):
            problems.append("messy: arrows must be unbound")

    if problems:
        raise SelfCheckError(name, problems)
    return True
