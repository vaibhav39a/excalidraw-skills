"""Deterministic layout: Scene IR -> Excalidraw scene.

Layout is code, not prompts — seeded, repeatable, and therefore checkable: a
nondeterministic layout would make overlap and crossing counts meaningless.
Algorithm selection comes from the IR's structure, never from a guess:

    directed edges, acyclic     -> layered (left to right by depth)
    parent-child hierarchy      -> tree
    nodes without edges         -> grid
    layered-stack archetype     -> banded

Every generated scene carries explicit structure: labels bound via
containerId, arrows with real bindings, regions as named frames, meaningful
colour only with a legend. A board this module drew reads back as observed.
"""

from __future__ import annotations

from ..scenebuild import SceneBuilder

BOX_W, BOX_H = 180, 64
GAP_X, GAP_Y = 80, 48
REGION_GAP = 120


def _layers(nodes, edges):
    """Longest-path layering; cycles broken by input order (reported upstream)."""
    ids = [n["id"] for n in nodes]
    indeg = {i: 0 for i in ids}
    out = {i: [] for i in ids}
    for e in edges:
        if e["from"] in out and e["to"] in indeg:
            out[e["from"]].append(e["to"])
            indeg[e["to"]] += 1
    layer = {i: 0 for i in ids}
    queue = [i for i in ids if indeg[i] == 0] or ids[:1]
    seen = set(queue)
    while queue:
        cur = queue.pop(0)
        for nxt in out[cur]:
            layer[nxt] = max(layer[nxt], layer[cur] + 1)
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return layer


def _place_region(sb, region, nodes, edges, origin_y, colour_of=None,
                  archetype=None):
    """Place one region's nodes; returns (elements-by-node-id, max_y)."""
    placed = {}
    if archetype == "layered-stack" and not edges:
        # banded: full-width rows, top layer first — a stack is read as strata
        y = origin_y
        for n in sorted(nodes, key=lambda n: n["id"]):
            placed[n["id"]] = sb.rect(60, y, w=3 * (BOX_W + GAP_X) - GAP_X,
                                      h=BOX_H, text=n["text"],
                                      bg=(colour_of or {}).get(n["id"], "transparent"))
            y += BOX_H + 16
        return placed, y - 16
    if archetype in ("prose", "document-layout") and not edges:
        # prose is text, not boxes — drawing paragraphs as rectangles turns a
        # column of notes into a grid on re-extraction (found by round-trip)
        y = origin_y
        for n in sorted(nodes, key=lambda n: n["id"]):
            t = sb.text(60, y, n["text"], size=14)
            placed[n["id"]] = t
            y = t["y"] + t["height"] + 24
        return placed, y - 24
    if edges:
        layer = _layers(nodes, edges)
        by_layer = {}
        for n in nodes:
            by_layer.setdefault(layer[n["id"]], []).append(n)
        for lx, layer_nodes in sorted(by_layer.items()):
            for ly, n in enumerate(sorted(layer_nodes, key=lambda n: n["id"])):
                placed[n["id"]] = sb.rect(
                    60 + lx * (BOX_W + GAP_X),
                    origin_y + ly * (BOX_H + GAP_Y),
                    w=BOX_W, h=BOX_H, text=n["text"],
                    bg=(colour_of or {}).get(n["id"], "transparent"))
    else:
        cols = max(1, min(3, len(nodes)))
        for i, n in enumerate(sorted(nodes, key=lambda n: n["id"])):
            placed[n["id"]] = sb.rect(
                60 + (i % cols) * (BOX_W + GAP_X),
                origin_y + (i // cols) * (BOX_H + GAP_Y),
                w=BOX_W, h=BOX_H, text=n["text"],
                bg=(colour_of or {}).get(n["id"], "transparent"))
    max_y = max((el["y"] + el["height"] for el in placed.values()),
                default=origin_y)
    return placed, max_y


def layout(ir, seed=7):
    """Scene from IR. Returns (scene, node_element_map)."""
    sb = SceneBuilder(seed)
    nodes_by_region = {}
    for n in ir.get("nodes", []):
        nodes_by_region.setdefault(n.get("region"), []).append(n)
    node_ids_of = {rid: {n["id"] for n in ns} for rid, ns in nodes_by_region.items()}

    # colour: only when the IR declares a meaningful role — and then a legend.
    # A declared mapping (fill -> label) keeps the original fills; otherwise
    # values get palette colours.
    colour_of = {}
    legend_pairs = {}
    if ir.get("colourRole") in ("category", "status", "grouping", "legend-declared"):
        label_fill = {label: fill
                      for fill, label in (ir.get("colourMapping") or {}).items()}
        palette = ["#b2f2bb", "#ffec99", "#ffc9c9", "#a5d8ff", "#e599f7"]
        values = sorted({n.get("colourValue") for n in ir["nodes"]
                        if n.get("colourValue")})
        for i, v in enumerate(values):
            legend_pairs[v] = label_fill.get(v) or palette[i % len(palette)]
        for n in ir["nodes"]:
            if n.get("colourValue"):
                colour_of[n["id"]] = legend_pairs[n["colourValue"]]

    node_element = {}
    y = 60
    order = ir.get("readingOrder", {}).get("regions") or list(nodes_by_region)
    for rid in order:
        ns = nodes_by_region.get(rid, [])
        if not ns:
            continue
        region_edges = [e for e in ir.get("edges", [])
                        if e["from"] in node_ids_of.get(rid, set())
                        and e["to"] in node_ids_of.get(rid, set())]
        region_meta = next((r for r in ir.get("regions", []) if r["id"] == rid), {})
        placed, max_y = _place_region(sb, rid, ns, region_edges, y, colour_of,
                                      archetype=region_meta.get("archetype"))
        node_element.update(placed)
        sb.frame(region_meta.get("name") or rid, list(placed.values()))
        y = max_y + REGION_GAP

    for e in ir.get("edges", []):
        src, dst = node_element.get(e["from"]), node_element.get(e["to"])
        if src is not None and dst is not None:
            sb.arrow(src, dst, bound=True)

    if legend_pairs:
        x_right = max(el["x"] + el["width"] for el in sb.elements) + 80
        legend_els = []
        for i, (value, fill) in enumerate(sorted(legend_pairs.items())):
            legend_els.append(sb.rect(x_right, 60 + i * 50, w=28, h=28, bg=fill))
            legend_els.append(sb.text(x_right + 40, 64 + i * 50, value, size=14))
        sb.group(legend_els)

    return sb.scene(), {nid: el["id"] for nid, el in node_element.items()}
