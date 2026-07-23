"""Archetype classification and reading order.

Every region gets scored against each archetype; the winner drives the output
shape (mermaid only for graph-shaped archetypes), and a close runner-up is
recorded — the Alternative readings section exists because a margin of 0.05 is
a coin flip, and telling the reader which coin is more useful than hiding it.
"""

from __future__ import annotations

CLOSE_MARGIN = 0.15
GRAPH_ARCHETYPES = {"linear-flow", "state-machine", "tree", "nested-containment"}


def _kinds(elements):
    out = {"rect": [], "text": [], "arrow": [], "frame": [], "freedraw": [], "other": []}
    for el in elements:
        key = {"rectangle": "rect", "text": "text", "arrow": "arrow",
               "frame": "frame", "freedraw": "freedraw"}.get(el["type"], "other")
        out[key].append(el)
    return out


def _free_text(kinds):
    """Text elements that are not labels bound into a container."""
    return [t for t in kinds["text"] if not t.get("containerId")]


def score_archetypes(elements):
    """Score each archetype 0..1 from structural evidence. Deterministic and
    deliberately simple — every score names the evidence it rests on."""
    k = _kinds(elements)
    n_rect, n_arrow, n_frame = len(k["rect"]), len(k["arrow"]), len(k["frame"])
    free_text = _free_text(k)
    scores = {}

    # linear-flow: boxes chained by arrows, arrow count ~ boxes - 1
    if n_rect >= 2 and n_arrow:
        chain = 1 - abs(n_arrow - (n_rect - 1)) / max(n_rect, 1)
        scores["linear-flow"] = round(max(0.0, 0.5 + 0.5 * chain), 4)

    # nested-containment: multiple frames, or frames plus cross-frame arrows
    if n_frame >= 2:
        scores["nested-containment"] = 0.85

    # prose: mostly free text, little structure
    if free_text and not n_arrow:
        scores["prose"] = round(min(1.0, 0.4 + 0.2 * len(free_text)), 4)

    # matrix / kanban: boxes without arrows — a collection, not a flow.
    # Even 2-3 labelled boxes: calling them mixed-canvas regenerates them as
    # prose (found by round-trip), so any arrow-less box cluster is grid-like.
    if n_rect >= 1 and not n_arrow:
        xs = sorted({round(r["x"], -1) for r in k["rect"]})
        ys = sorted({round(r["y"], -1) for r in k["rect"]})
        gridness = 1.0 if len(xs) * len(ys) >= n_rect else 0.5
        scores["matrix"] = round(min(0.8, 0.4 + 0.05 * n_rect + 0.3 * gridness), 4)
        scores["kanban"] = round(scores["matrix"] - 0.05, 4)

    # legend: small swatch rects paired with short texts. Swatches are strong
    # evidence — free text beside swatches is labels, not prose, so prose is
    # capped below legend when they are present.
    swatches = [r for r in k["rect"] if r["width"] <= 40 and r["height"] <= 40
                and r["backgroundColor"] != "transparent"]
    if swatches and len(swatches) >= max(1, n_rect - len(swatches)):
        scores["legend"] = 0.95
        if "prose" in scores:
            scores["prose"] = min(scores["prose"], 0.5)

    # mixed-canvas: it has a bit of everything
    variety = sum(1 for key in ("rect", "text", "arrow", "freedraw") if k[key])
    if variety >= 3:
        scores["mixed-canvas"] = round(0.3 + 0.1 * variety, 4)

    if not scores:
        scores["prose" if free_text else "mixed-canvas"] = 0.3
    return dict(sorted(scores.items(), key=lambda kv: -kv[1]))


def classify(elements):
    """Returns (archetype, runner_up_or_None). runner_up: {archetype, margin}."""
    scores = score_archetypes(elements)
    ranked = list(scores.items())
    top_name, top_score = ranked[0]
    runner = None
    if len(ranked) > 1:
        second_name, second_score = ranked[1]
        margin = round(top_score - second_score, 4)
        if margin <= CLOSE_MARGIN:
            runner = {"archetype": second_name, "margin": margin}
    return top_name, runner


def _x_clusters(values, gap=100):
    if not values:
        return []
    values = sorted(values)
    clusters = [[values[0]]]
    for v in values[1:]:
        if v - clusters[-1][-1] > gap:
            clusters.append([])
        clusters[-1].append(v)
    return clusters


def reading_order(regions, by_id):
    """Order regions and name the rule that did it.

    - arrow-following when bound arrows cross regions (source region first)
    - column-major when regions form distinct x-clusters
    - top-to-bottom when they stack
    - canvas-order-fallback when nothing distinguishes candidates — the
      affected regions are returned for the Needs review section.
    """
    if len(regions) <= 1:
        rule = "canvas-order-fallback" if len(regions) and regions[0].basis == "proximity" else "top-to-bottom"
        return [r.id for r in regions], rule, []

    def origin(region):
        els = region.elements(by_id)
        return (min(e["x"] for e in els), min(e["y"] for e in els)) if els else (0, 0)

    origins = {r.id: origin(r) for r in regions}
    xs = [o[0] for o in origins.values()]
    ys = [o[1] for o in origins.values()]

    x_spread = max(xs) - min(xs)
    y_spread = max(ys) - min(ys)

    if x_spread > 150 and len(_x_clusters(xs)) > 1:
        # column-major means cluster-then-y, not raw x: a full-width masthead
        # shares the leftmost cluster and must sort by y within it
        clusters = _x_clusters(xs)

        def cluster_index(x):
            for i, c in enumerate(clusters):
                if c[0] <= x <= c[-1]:
                    return i
            return len(clusters)

        ordered = sorted(regions, key=lambda r: (cluster_index(origins[r.id][0]),
                                                 origins[r.id][1]))
        return [r.id for r in ordered], "column-major", []
    if y_spread > 80:
        ordered = sorted(regions, key=lambda r: (origins[r.id][1], origins[r.id][0]))
        return [r.id for r in ordered], "top-to-bottom", []
    ordered = sorted(regions, key=lambda r: r.id)
    return [r.id for r in ordered], "canvas-order-fallback", [r.id for r in ordered]
