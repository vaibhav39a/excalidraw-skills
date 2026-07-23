"""Colour: interpreted only with a basis.

The order of operations IS the policy:
1. hunt for a legend — a legend promotes colour meaning to observed fact
2. no legend but consistent pattern -> inferred, basis colour-convention
3. no pattern -> decorative, and decorative means SILENCE: no colour-derived
   claim may exist anywhere downstream
4. colour disagreeing with proximity grouping -> both readings reported
"""

from __future__ import annotations


def _fills(elements):
    return {el["id"]: el["backgroundColor"] for el in elements
            if el["type"] == "rectangle"
            and el.get("backgroundColor", "transparent") != "transparent"}


def find_legend(elements):
    """A legend is small swatch rects each paired with a nearby short text.
    Returns {"mapping": {fill: label}, "elementIds": [...]} or None."""
    swatches = [el for el in elements
                if el["type"] == "rectangle" and el["width"] <= 40
                and el["height"] <= 40
                and el.get("backgroundColor", "transparent") != "transparent"]
    texts = [el for el in elements if el["type"] == "text" and not el.get("containerId")]
    if not swatches:
        return None
    mapping, ids = {}, []
    for sw in swatches:
        best, best_d = None, 1e18
        for tx in texts:
            dx = tx["x"] - (sw["x"] + sw["width"])
            dy = abs(tx["y"] - sw["y"])
            if dx < -10 or dx > 120 or dy > 40:
                continue
            d = dx * dx + dy * dy
            if d < best_d:
                best, best_d = tx, d
        if best is None:
            return None  # a swatch without a label is not a legend
        mapping[sw["backgroundColor"]] = best["text"]
        ids += [sw["id"], best["id"]]
    return {"mapping": mapping, "elementIds": ids} if mapping else None


def classify_colour(elements, regions=None):
    """Returns a colour report:
    {role, basis, legend?, mapping?, conflict?, flagged}
    role None means no coloured elements at all."""
    legend = find_legend(elements)
    legend_ids = set(legend["elementIds"]) if legend else set()
    board_fills = {eid: fill for eid, fill in _fills(elements).items()
                   if eid not in legend_ids}

    if not board_fills:
        return {"role": None, "basis": None, "flagged": False}

    if legend:
        unmapped = set(board_fills.values()) - set(legend["mapping"])
        report = {"role": "legend-declared", "basis": "legend",
                  "legend": legend, "mapping": legend["mapping"],
                  "flagged": bool(unmapped)}
        if unmapped:
            report["unmappedFills"] = sorted(unmapped)
        return report

    distinct = set(board_fills.values())
    n = len(board_fills)
    # A consistent pattern: few colours shared across many elements.
    if 1 < len(distinct) <= max(2, n // 2):
        report = {"role": "grouping", "basis": "colour-convention", "flagged": True,
                  "groups": {}}
        for eid, fill in board_fills.items():
            report["groups"].setdefault(fill, []).append(eid)
        if regions:
            # conflict: same colour spanning different proximity regions
            region_of = {}
            for r in regions:
                for eid in r.element_ids:
                    region_of[eid] = r.id
            for fill, members in report["groups"].items():
                spanned = {region_of.get(m) for m in members}
                if len(spanned) > 1:
                    report["conflict"] = {
                        "fill": fill,
                        "colourSays": "these belong together",
                        "proximitySays": f"they sit in different regions: {sorted(filter(None, spanned))}",
                    }
        return report

    # Every box its own colour, or one colour: no pattern. Decorative. Silence.
    return {"role": "decorative", "basis": None, "flagged": False}
