"""Geometry invariants for generated scenes — decidable by code, no judge.

overlap · label containment · edge crossings vs the layout's bound ·
canvas bounds/aspect · schema validity · render success
"""

from __future__ import annotations

from ..render import scene_to_svg

REQUIRED = {
    "rectangle": ("id", "x", "y", "width", "height", "backgroundColor"),
    "text": ("id", "x", "y", "text", "fontSize"),
    "arrow": ("id", "x", "y", "points"),
    "frame": ("id", "x", "y", "width", "height", "name"),
    "freedraw": ("id", "x", "y", "points"),
    "image": ("id", "x", "y", "fileId"),
}


def _boxes_overlap(a, b):
    return not (a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"]
                or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"])


def _segments_cross(p1, p2, p3, p4):
    def ccw(a, b, c):
        return (c[1] - a[1]) * (b[0] - a[0]) > (b[1] - a[1]) * (c[0] - a[0])
    return (ccw(p1, p3, p4) != ccw(p2, p3, p4)
            and ccw(p1, p2, p3) != ccw(p1, p2, p4))


def check_scene(scene, crossing_bound=None):
    """Returns {passed, problems, crossings}."""
    problems = []
    els = [el for el in scene["elements"] if not el.get("isDeleted")]

    # schema validity
    for el in els:
        for field in REQUIRED.get(el["type"], ("id", "x", "y")):
            if field not in el:
                problems.append(f"{el.get('id', '?')}: missing {field} for {el['type']}")

    # overlaps: solid shapes may not overlap unless containment is declared
    solids = [el for el in els if el["type"] == "rectangle"]
    for i, a in enumerate(solids):
        for b in solids[i + 1:]:
            if _boxes_overlap(a, b):
                problems.append(f"unintended overlap: {a['id']} and {b['id']}")

    # label containment
    by_id = {el["id"]: el for el in els}
    for el in els:
        cid = el.get("containerId")
        if cid and cid in by_id:
            c = by_id[cid]
            if not (c["x"] - 2 <= el["x"] and
                    el["x"] + el["width"] <= c["x"] + c["width"] + 20 and
                    c["y"] - 2 <= el["y"] and
                    el["y"] + el["height"] <= c["y"] + c["height"] + 8):
                problems.append(f"label {el['id']} escapes container {cid}")

    # edge crossings
    segs = []
    for el in els:
        if el["type"] == "arrow" and el.get("points"):
            pts = el["points"]
            segs.append(((el["x"] + pts[0][0], el["y"] + pts[0][1]),
                         (el["x"] + pts[-1][0], el["y"] + pts[-1][1])))
    crossings = sum(1 for i in range(len(segs)) for j in range(i + 1, len(segs))
                    if _segments_cross(*segs[i], *segs[j]))
    if crossing_bound is not None and crossings > crossing_bound:
        problems.append(f"edge crossings {crossings} exceed bound {crossing_bound}")

    # canvas bounds and aspect
    if els:
        # .get with defaults: a malformed element was already reported by the
        # schema check above; the bounds check must not crash on it
        w = (max(e.get("x", 0) + e.get("width", 0) for e in els)
             - min(e.get("x", 0) for e in els))
        h = (max(e.get("y", 0) + e.get("height", 0) for e in els)
             - min(e.get("y", 0) for e in els))
        if w > 6000 or h > 6000:
            problems.append(f"canvas too large: {w:.0f}x{h:.0f}")
        if w and h and max(w / h, h / w) > 12:
            problems.append(f"aspect ratio insane: {w:.0f}x{h:.0f}")

    # render success
    try:
        svg = scene_to_svg(scene)
        if len(svg) < 100:
            problems.append("render produced an empty image")
    except Exception as exc:
        problems.append(f"render failed: {exc}")

    return {"passed": not problems, "problems": problems, "crossings": crossings}
