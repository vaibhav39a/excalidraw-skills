"""The extraction pipeline: scene -> Scene IR + document.md + crops/.

Conforms to the eval runner's converter contract:

    python3 -m excalikit.extract.pipeline {scene} {outdir}

writes outdir/ir.json, outdir/document.md, outdir/crops/<region>.excalidraw.svg.

Bucket policy (the seam between code and judgement, pushed as far toward code
as it will go):
    observed  frames (frameId) · labelled containers (containerId) · label and
              free text (text) · bound arrows (startBinding) · legend pairs
    inferred  unbound arrows (arrowhead-geometry, flagged) · proximity regions
              · colour-convention claims
    dropped   freedraw · images with dangling fileId · unlabelled decorative
              rects that anchor no claim
"""

from __future__ import annotations

import json
import os
import sys

from ..unwrap import load_scene
from .classify import GRAPH_ARCHETYPES, classify, reading_order
from .colour import classify_colour
from .crops import write_crop
from .mermaid import flowchart, validate
from .segment import segment


def _arrow_edge(el, by_id):
    if el.get("startBinding") and el.get("endBinding"):
        return el["startBinding"]["elementId"], el["endBinding"]["elementId"], "startBinding", False
    # unbound: nearest non-arrow elements to the endpoints (judgement, flagged)
    pts = el.get("points") or [[0, 0], [el["width"], el["height"]]]
    ends = [(el["x"] + pts[0][0], el["y"] + pts[0][1]),
            (el["x"] + pts[-1][0], el["y"] + pts[-1][1])]
    found = []
    for px, py in ends:
        best, best_d = None, 1e18
        for other in by_id.values():
            if other["type"] in ("arrow", "freedraw", "frame") or other["id"] == el["id"]:
                continue
            cx = other["x"] + other["width"] / 2
            cy = other["y"] + other["height"] / 2
            d = (cx - px) ** 2 + (cy - py) ** 2
            if d < best_d:
                best, best_d = other["id"], d
        # a bound label is part of its container: the arrow points at the box,
        # not at the text inside it
        if best and by_id[best].get("containerId"):
            best = by_id[best]["containerId"]
        found.append(best)
    return found[0], found[1], "arrowhead-geometry", True


def extract(scene, source_name):
    live = [el for el in scene["elements"] if not el.get("isDeleted")]
    by_id = {el["id"]: el for el in live}
    regions, unassigned = segment(scene)
    colour = classify_colour(live, regions)
    legend_ids = set(colour.get("legend", {}).get("elementIds", []))

    ir = {
        "source": {"file": source_name, "elementCount": len(scene["elements"])},
        "elements": {}, "nodes": [], "edges": [], "regions": [], "groups": [],
        "colourRole": colour["role"], "legendElementIds": sorted(legend_ids),
        "readingOrder": {"rule": None, "regions": []},
    }
    needs_review, alternatives, dropped_notes = [], [], []

    def bucket(eid, b, basis=None, reason=None, flagged=False):
        entry = {"bucket": b}
        if basis:
            entry["basis"] = basis
        if reason:
            entry["reason"] = reason
        if flagged:
            entry["flagged"] = True
        ir["elements"][eid] = entry

    # --- elements & nodes
    node_of_element = {}
    for el in live:
        t = el["type"]
        if el["id"] in legend_ids:
            bucket(el["id"], "observed", "legend")
        elif t == "frame":
            bucket(el["id"], "observed", "frameId")
        elif t == "freedraw":
            reason = "freedraw scribble, uninterpretable"
            bucket(el["id"], "dropped", reason=reason)
            dropped_notes.append((el, reason))
        elif t == "image":
            if el.get("fileId") in scene.get("files", {}):
                bucket(el["id"], "observed", "containerId")
            else:
                reason = "image element with no matching files entry"
                bucket(el["id"], "dropped", reason=reason)
                dropped_notes.append((el, reason))
        elif t == "text":
            bucket(el["id"], "observed", "text")
        elif t == "rectangle":
            label = next((x for x in live if x.get("containerId") == el["id"]), None)
            if label is not None:
                bucket(el["id"], "observed", "containerId")
                node_of_element[el["id"]] = None  # id assigned when the node is built
            else:
                reason = "unlabelled shape anchoring no claim"
                bucket(el["id"], "dropped", reason=reason)
                dropped_notes.append((el, reason))
        elif t == "arrow":
            _, _, basis, flagged = _arrow_edge(el, by_id)
            if flagged:
                bucket(el["id"], "inferred", basis, flagged=True)
            else:
                bucket(el["id"], "observed", basis)
        else:
            reason = f"unhandled element type {t}"
            bucket(el["id"], "dropped", reason=reason)
            dropped_notes.append((el, reason))

    region_of = {}
    for r in regions:
        for eid in r.element_ids:
            region_of[eid] = r.id

    # nodes: labelled containers + free text (legend text excluded)
    for el in live:
        if el["id"] in node_of_element:
            label = next(x for x in live if x.get("containerId") == el["id"])
            node_of_element[el["id"]] = f"node-{len(ir['nodes']) + 1:03d}"
            ir["nodes"].append({
                "id": node_of_element[el["id"]], "text": label["text"],
                "region": region_of.get(el["id"]),
                "elementIds": [el["id"], label["id"]],
                "bucket": "observed", "basis": "text",
            })
        elif (el["type"] == "text" and not el.get("containerId")
              and el["id"] not in legend_ids):
            nid = f"node-{len(ir['nodes']) + 1:03d}"
            node_of_element[el["id"]] = nid
            ir["nodes"].append({
                "id": nid, "text": el["text"], "region": region_of.get(el["id"]),
                "elementIds": [el["id"]], "bucket": "observed", "basis": "text",
            })

    # --- edges
    for el in live:
        if el["type"] != "arrow":
            continue
        src, dst, basis, flagged = _arrow_edge(el, by_id)
        if src in node_of_element and dst in node_of_element:
            edge = {"from": node_of_element[src], "to": node_of_element[dst],
                    "directed": True, "elementIds": [el["id"]],
                    "bucket": "inferred" if flagged else "observed",
                    "basis": basis}
            if flagged:
                edge["flagged"] = True
                src_text = next(n["text"] for n in ir["nodes"] if n["id"] == edge["from"])
                dst_text = next(n["text"] for n in ir["nodes"] if n["id"] == edge["to"])
                needs_review.append(
                    f"Edge {src_text!r} → {dst_text!r}: arrow has no binding; endpoints "
                    "inferred from arrowhead geometry. Could be attached to other shapes.")
            ir["edges"].append(edge)

    # --- regions + archetypes
    for r in regions:
        els = r.elements(by_id)
        archetype, runner = classify(els)
        region_entry = {"id": r.id, "archetype": archetype,
                        "elementIds": sorted(r.element_ids),
                        "bucket": r.bucket, "basis": r.basis}
        if r.name:
            region_entry["name"] = r.name
        if runner:
            region_entry["runnerUp"] = runner
            alternatives.append(
                f"Region {r.name or r.id} scored {archetype} with "
                f"{runner['archetype']} within {runner['margin']} — under the "
                f"{runner['archetype']} reading its section would be structured differently.")
        if r.basis == "proximity":
            needs_review.append(
                f"Region {r.name or r.id} exists by proximity only — no frame, group, "
                "or binding connects its members.")
        ir["regions"].append(region_entry)

    # --- reading order
    order, rule, fallback_regions = reading_order(regions, by_id)
    ir["readingOrder"] = {"rule": rule, "regions": order}
    for rid in fallback_regions:
        needs_review.append(
            f"Reading order for {rid}: no positional or arrow evidence distinguishes "
            "candidate orders; canvas order used as fallback.")

    # legend-declared colour: stamp each node with its legend label so the
    # value survives into the document and back through regeneration
    if colour["role"] == "legend-declared":
        mapping = colour["mapping"]
        for node in ir["nodes"]:
            el = by_id.get(node["elementIds"][0])
            if el and el.get("backgroundColor") in mapping:
                node["colourValue"] = mapping[el["backgroundColor"]]

    # --- colour claims
    if colour["role"] == "grouping":
        needs_review.append(
            "Colour appears to group elements (no legend declares it) — treated as "
            "inferred with basis colour-convention.")
    if colour.get("conflict"):
        c = colour["conflict"]
        needs_review.append(
            f"Colour vs proximity conflict on fill {c['fill']}: colour says "
            f"{c['colourSays']}; proximity says {c['proximitySays']}.")
    if colour.get("unmappedFills"):
        needs_review.append(
            f"Legend present but fills {colour['unmappedFills']} are not in it.")

    return ir, {"regions": regions, "needsReview": needs_review,
                "alternatives": alternatives, "dropped": dropped_notes,
                "colour": colour, "orderRule": rule, "order": order}


# ------------------------------------------------------------------ document

def _accounting(ir):
    counts = {"observed": 0, "inferred": 0, "dropped": 0}
    for entry in ir["elements"].values():
        counts[entry["bucket"]] += 1
    return counts


def render_document(ir, ctx, scene, source_name, crops_dir_rel="crops"):
    by_id = {el["id"]: el for el in scene["elements"]}
    acct = _accounting(ir)
    region_by_id = {r["id"]: r for r in ir["regions"]}
    nodes_by_region = {}
    for n in ir["nodes"]:
        nodes_by_region.setdefault(n["region"], []).append(n)

    lines = [
        f"# {source_name}",
        "",
        f"> Source: {source_name} · {ir['source']['elementCount']} elements · "
        f"{len(ir['regions'])} regions",
        f"> Ordering: {ctx['orderRule']} · Accounting: observed {acct['observed']} · "
        f"inferred {acct['inferred']} · dropped {acct['dropped']}",
        "",
    ]

    for i, rid in enumerate(ctx["order"], 1):
        region = region_by_id[rid]
        title = region.get("name") or f"Region {i}"
        lines += [f"## {i}. {title}", "",
                  f"![{title}]({crops_dir_rel}/{rid}.excalidraw.svg)", ""]
        if region["archetype"] == "legend" and ctx["colour"].get("mapping"):
            mapping_text = ", ".join(f"{fill} = {label}" for fill, label
                                     in sorted(ctx["colour"]["mapping"].items()))
            lines += [f"Colour (legend-declared): {mapping_text}", ""]
        grid_like = region["archetype"] in ("matrix", "kanban")
        for n in sorted(nodes_by_region.get(rid, []),
                        key=lambda n: (by_id[n["elementIds"][0]]["y"],
                                       by_id[n["elementIds"][0]]["x"])):
            if grid_like:
                # grid content is a collection, not prose — list items keep the
                # archetype alive through the document (found by round-trip:
                # paragraph-emitted grids regenerated as prose text)
                suffix = f" ({n['colourValue']})" if n.get("colourValue") else ""
                lines.append(f"- {n['text']}{suffix}")
            else:
                for line in n["text"].split("\n"):
                    lines.append(line)
                lines.append("")
        if grid_like:
            lines.append("")
        if region["archetype"] in GRAPH_ARCHETYPES:
            region_nodes = [(n["id"], n["text"]) for n in nodes_by_region.get(rid, [])]
            node_ids = {n[0] for n in region_nodes}
            region_edges = [(e["from"], e["to"]) for e in ir["edges"]
                            if e["from"] in node_ids and e["to"] in node_ids]
            if region_edges:
                mm = flowchart(region_nodes, region_edges)
                validate(mm)
                lines += ["```mermaid", mm, "```", ""]

    # cross-region edges would otherwise vanish from the structural index —
    # each region's mermaid only carries its internal edges. Found by
    # round-trip: the Web App -> API Gateway arrow never survived regeneration.
    node_region = {n["id"]: n["region"] for n in ir["nodes"]}
    cross = [e for e in ir["edges"]
             if node_region.get(e["from"]) != node_region.get(e["to"])]
    if cross:
        involved_ids = {e["from"] for e in cross} | {e["to"] for e in cross}
        involved = [(n["id"], n["text"]) for n in ir["nodes"] if n["id"] in involved_ids]
        mm = flowchart(involved, [(e["from"], e["to"]) for e in cross])
        validate(mm)
        lines += ["## Connections", "",
                  "Edges crossing region boundaries:", "",
                  "```mermaid", mm, "```", ""]

    lines += ["---", "", "## Inferred", ""]
    inferred_lines = []
    for e in ir["edges"]:
        if e["bucket"] == "inferred":
            ft = next(n["text"] for n in ir["nodes"] if n["id"] == e["from"])
            tt = next(n["text"] for n in ir["nodes"] if n["id"] == e["to"])
            inferred_lines.append(f"- Edge {ft!r} → {tt!r} — basis: {e['basis']}.")
    for r in ir["regions"]:
        if r["bucket"] == "inferred":
            inferred_lines.append(
                f"- Region {r.get('name') or r['id']} ({r['archetype']}) — basis: {r['basis']}.")
    if ctx["colour"]["role"] == "grouping":
        fills = ", ".join(ctx["colour"].get("groups", {}))
        inferred_lines.append(f"- Colour grouping across fills {fills} — basis: colour-convention.")
    lines += inferred_lines or ["- None — every claim in the body is observed."]

    lines += ["", "## Not interpreted", ""]
    if ctx["dropped"]:
        for el, reason in ctx["dropped"]:
            lines.append(f"- {el['type']} at ({el['x']:.0f}, {el['y']:.0f}) — {reason}. "
                         f"See crop of its region.")
    else:
        lines.append("- Nothing — every element was interpreted.")

    lines += ["", "## Needs review", ""]
    lines += [f"- {item}" for item in ctx["needsReview"]] or ["- Nothing flagged."]
    lines += ["", "## Alternative readings", ""]
    lines += [f"- {item}" for item in ctx["alternatives"]] or ["- None close enough to report."]
    lines.append("")
    return "\n".join(lines)


def run(scene_path, outdir):
    scene = load_scene(scene_path)
    source_name = os.path.basename(scene_path)
    ir, ctx = extract(scene, source_name)

    os.makedirs(os.path.join(outdir, "crops"), exist_ok=True)
    for region in ctx["regions"]:
        missing = write_crop(scene, region.element_ids,
                             os.path.join(outdir, "crops", f"{region.id}.excalidraw.svg"))
        for fid in missing:
            ctx["needsReview"].append(
                f"Crop {region.id}: image file entry {fid} missing from source scene.")

    document = render_document(ir, ctx, scene, source_name)
    with open(os.path.join(outdir, "ir.json"), "w", encoding="utf8") as fh:
        json.dump(ir, fh, indent=1, sort_keys=True)
    with open(os.path.join(outdir, "document.md"), "w", encoding="utf8") as fh:
        fh.write(document)
    return ir, document


def main(argv):
    if len(argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    run(argv[1], argv[-1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
