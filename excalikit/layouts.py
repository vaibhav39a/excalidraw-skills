"""Layout templates for the seed corpus families.

Each builder returns (scene, truth) where truth is a Scene IR — ground truth
exists by construction because the same code that places an element also
records what a correct extraction would say about it.

Truth conventions:
- every element gets a bucket entry (the coverage invariant applies to truth too)
- facts encoded explicitly (bindings, frames, legend) are `observed`
- facts a converter must judge (proximity regions, unbound arrows) are `inferred`
- decorative dividers and freedraw are `dropped` — dropped is not only scribbles
- `acceptableOrders` lists every reading order graded as correct; whiteboard
  families may have more than one, document families exactly one
"""

from __future__ import annotations

from .ir import empty_ir
from .scenebuild import SceneBuilder


def _obs(truth, el, basis):
    truth["elements"][el["id"]] = {"bucket": "observed", "basis": basis}


def _inf(truth, el, basis):
    truth["elements"][el["id"]] = {"bucket": "inferred", "basis": basis}


def _drop(truth, el, reason):
    truth["elements"][el["id"]] = {"bucket": "dropped", "reason": reason}


def _node(truth, nid, text, region, els, bucket="observed", basis="text"):
    truth["nodes"].append({"id": nid, "text": text, "region": region,
                           "elementIds": els, "bucket": bucket, "basis": basis})


def _finish(sb, truth, rule, order, acceptable=None):
    truth["source"]["elementCount"] = len(sb.elements)
    truth["readingOrder"] = {"rule": rule, "regions": order}
    truth["acceptableOrders"] = acceptable or [order]
    return sb.scene(), truth


def doc_layout(seed):
    """Newspaper page: masthead + three columns of text blocks. Reading order is
    column-major and NOT arguable — that is this family's whole point."""
    sb = SceneBuilder(seed)
    truth = empty_ir("doc-layout")
    masthead = sb.text(60, 40, "THE DAILY BUILD", size=32)
    _obs(truth, masthead, "text")
    _node(truth, "n-masthead", "THE DAILY BUILD", "r-masthead", [masthead["id"]])
    truth["regions"].append({"id": "r-masthead", "name": "Masthead", "archetype": "prose",
                             "elementIds": [masthead["id"]], "bucket": "observed",
                             "basis": "frameId"})
    col_texts = [
        ["Deploys gated on evals.",
         "Scoreboard ships first.",
         "Baselines run skill-less."],
        ["Buckets: obs, inf, drop.",
         "Silence is a failure.",
         "Coverage != correctness."],
        ["Legends make colour fact.",
         "Decoys punish taxonomy.",
         "Wild is never tuned on."],
    ]
    order = ["r-masthead"]
    frames = []
    for c, texts in enumerate(col_texts):
        rid = f"r-col{c + 1}"
        members = []
        for i, body in enumerate(texts):
            t = sb.text(60 + c * 280, 120 + i * 90, body, size=14)
            _obs(truth, t, "text")
            _node(truth, f"n-c{c + 1}-{i + 1}", body, rid, [t["id"]])
            members.append(t)
        f = sb.frame(f"Column {c + 1}", members)
        frames.append(f)
        _obs(truth, f, "frameId")
        truth["regions"].append({"id": rid, "name": f"Column {c + 1}", "archetype": "prose",
                                 "elementIds": [m["id"] for m in members] + [f["id"]],
                                 "bucket": "observed", "basis": "frameId"})
        order.append(rid)
    return _finish(sb, truth, "column-major", order)


def linear_flow(seed):
    """Four stages, three bound arrows, one frame. Edges are observed facts."""
    sb = SceneBuilder(seed)
    truth = empty_ir("linear-flow")
    labels = ["Ingest", "Validate", "Transform", "Publish"]
    boxes = []
    for i, lab in enumerate(labels):
        b = sb.rect(60 + i * 240, 120, text=lab)
        boxes.append(b)
        _obs(truth, b, "containerId")
        label_el = sb.elements[-1]  # the bound text created by rect()
        _obs(truth, label_el, "text")
        _node(truth, f"n{i + 1}", lab, "r-flow", [b["id"], label_el["id"]])
    for i in range(3):
        a = sb.arrow(boxes[i], boxes[i + 1])
        _obs(truth, a, "startBinding")
        truth["edges"].append({"from": f"n{i + 1}", "to": f"n{i + 2}", "directed": True,
                               "elementIds": [a["id"]], "bucket": "observed",
                               "basis": "startBinding"})
    f = sb.frame("Pipeline", boxes)
    _obs(truth, f, "frameId")
    truth["regions"].append({"id": "r-flow", "name": "Pipeline", "archetype": "linear-flow",
                             "elementIds": [e["id"] for e in sb.elements],
                             "bucket": "observed", "basis": "frameId"})
    return _finish(sb, truth, "arrow-following", ["r-flow"])


def nested_containment(seed):
    """Two named frames as containers, one cross-container bound arrow."""
    sb = SceneBuilder(seed)
    truth = empty_ir("nested-containment")
    api = sb.rect(120, 120, text="API Gateway")
    api_label = sb.elements[-1]
    store = sb.rect(120, 240, text="Store")
    store_label = sb.elements[-1]
    platform = sb.frame("Platform", [api, store])
    web = sb.rect(520, 160, text="Web App")
    web_label = sb.elements[-1]
    clients = sb.frame("Clients", [web])
    a = sb.arrow(web, api)

    for el, basis in ((api, "containerId"), (store, "containerId"), (web, "containerId"),
                      (api_label, "text"), (store_label, "text"), (web_label, "text"),
                      (platform, "frameId"), (clients, "frameId"), (a, "startBinding")):
        _obs(truth, el, basis)
    _node(truth, "n-api", "API Gateway", "r-platform", [api["id"], api_label["id"]])
    _node(truth, "n-store", "Store", "r-platform", [store["id"], store_label["id"]])
    _node(truth, "n-web", "Web App", "r-clients", [web["id"], web_label["id"]])
    truth["edges"].append({"from": "n-web", "to": "n-api", "directed": True,
                           "elementIds": [a["id"]], "bucket": "observed",
                           "basis": "startBinding"})
    truth["regions"] += [
        {"id": "r-platform", "name": "Platform", "archetype": "nested-containment",
         "elementIds": [api["id"], api_label["id"], store["id"], store_label["id"], platform["id"]],
         "bucket": "observed", "basis": "frameId"},
        {"id": "r-clients", "name": "Clients", "archetype": "nested-containment",
         "elementIds": [web["id"], web_label["id"], clients["id"]],
         "bucket": "observed", "basis": "frameId"},
    ]
    # Either container may be read first; the arrow argues clients-first.
    return _finish(sb, truth, "arrow-following", ["r-clients", "r-platform"],
                   acceptable=[["r-clients", "r-platform"], ["r-platform", "r-clients"]])


def mixed_canvas(seed):
    """The real-world default: a flow cluster and an unrelated prose block on one
    canvas. Segmentation is the test; the flow is grouped, the prose is not."""
    sb = SceneBuilder(seed)
    truth = empty_ir("mixed-canvas")
    labels = ["Request", "Queue", "Worker"]
    boxes = []
    for i, lab in enumerate(labels):
        b = sb.rect(60 + i * 220, 100, text=lab)
        boxes.append(b)
        _obs(truth, b, "containerId")
        label_el = sb.elements[-1]
        _obs(truth, label_el, "text")
        _node(truth, f"n{i + 1}", lab, "r-flow", [b["id"], label_el["id"]])
    arrows = [sb.arrow(boxes[0], boxes[1]), sb.arrow(boxes[1], boxes[2])]
    for i, a in enumerate(arrows):
        _obs(truth, a, "startBinding")
        truth["edges"].append({"from": f"n{i + 1}", "to": f"n{i + 2}", "directed": True,
                               "elementIds": [a["id"]], "bucket": "observed",
                               "basis": "startBinding"})
    sb.group(boxes + arrows)
    notes = sb.text(760, 320,
                    "Retention notes\nkeep 30 days hot\narchive to cold after")
    _obs(truth, notes, "text")
    _node(truth, "n-notes", notes["text"], "r-notes", [notes["id"]])
    truth["regions"] += [
        {"id": "r-flow", "archetype": "linear-flow",
         "elementIds": [e["id"] for e in boxes + arrows]
         + [n["elementIds"][1] for n in truth["nodes"][:3]],
         "bucket": "observed", "basis": "groupIds"},
        {"id": "r-notes", "archetype": "prose", "elementIds": [notes["id"]],
         "bucket": "inferred", "basis": "proximity"},
    ]
    return _finish(sb, truth, "column-major", ["r-flow", "r-notes"],
                   acceptable=[["r-flow", "r-notes"], ["r-notes", "r-flow"]])


def colour_decoy(seed):
    """Six boxes, six fills, zero meaning. The correct colour claim is silence;
    ground truth asserts colourRole=decorative and NO colour-derived grouping."""
    sb = SceneBuilder(seed)
    truth = empty_ir("colour-decoy")
    fills = ["#ffc9c9", "#a5d8ff", "#b2f2bb", "#ffec99", "#e599f7", "#ffd8a8"]
    labels = ["Orders", "Billing", "Search", "Auth", "Email", "Reports"]
    members = []
    for i, (lab, fill) in enumerate(zip(labels, fills)):
        b = sb.rect(60 + (i % 3) * 220, 80 + (i // 3) * 120, text=lab, bg=fill)
        members.append(b)
        _obs(truth, b, "containerId")
        label_el = sb.elements[-1]
        _obs(truth, label_el, "text")
        _node(truth, f"n{i + 1}", lab, "r-grid", [b["id"], label_el["id"]])
    f = sb.frame("Services", members)
    _obs(truth, f, "frameId")
    truth["regions"].append({"id": "r-grid", "name": "Services", "archetype": "matrix",
                             "elementIds": [e["id"] for e in sb.elements],
                             "bucket": "observed", "basis": "frameId"})
    truth["colourRole"] = "decorative"
    return _finish(sb, truth, "row-major", ["r-grid"])


def legend_colour(seed):
    """Colour encodes status AND a legend on the canvas says so — the one case
    where colour meaning is observed, cited to the legend element ids."""
    sb = SceneBuilder(seed)
    truth = empty_ir("legend-colour")
    status_fill = {"done": "#b2f2bb", "at-risk": "#ffec99", "blocked": "#ffc9c9"}
    items = [("Login flow", "done"), ("Billing API", "done"), ("Search v2", "at-risk"),
             ("Data export", "at-risk"), ("SSO", "blocked"), ("Audit log", "blocked")]
    members = []
    for i, (lab, status) in enumerate(items):
        b = sb.rect(60 + (i % 3) * 220, 80 + (i // 3) * 120, text=lab,
                    bg=status_fill[status])
        members.append(b)
        _obs(truth, b, "containerId")
        label_el = sb.elements[-1]
        _obs(truth, label_el, "text")
        truth["nodes"].append({"id": f"n{i + 1}", "text": lab, "region": "r-board",
                               "elementIds": [b["id"], label_el["id"]],
                               "bucket": "observed", "basis": "text",
                               "status": status})
    f = sb.frame("Workstreams", members)
    _obs(truth, f, "frameId")
    legend_ids = []
    for i, (status, fill) in enumerate(status_fill.items()):
        sw = sb.rect(760, 80 + i * 50, w=28, h=28, bg=fill)
        tx = sb.text(800, 84 + i * 50, status, size=14)
        _obs(truth, sw, "legend")
        _obs(truth, tx, "legend")
        legend_ids += [sw["id"], tx["id"]]
    sb.group([e for e in sb.elements if e["id"] in legend_ids])
    truth["regions"] += [
        {"id": "r-board", "name": "Workstreams", "archetype": "kanban",
         "elementIds": [m["id"] for m in members] + [f["id"]]
         + [n["elementIds"][1] for n in truth["nodes"]],
         "bucket": "observed", "basis": "frameId"},
        {"id": "r-legend", "archetype": "legend", "elementIds": legend_ids,
         "bucket": "observed", "basis": "groupIds"},
    ]
    truth["colourRole"] = "legend-declared"
    truth["legendElementIds"] = legend_ids
    truth["colourMapping"] = {fill: status for status, fill in status_fill.items()}
    return _finish(sb, truth, "row-major", ["r-board", "r-legend"],
                   acceptable=[["r-board", "r-legend"], ["r-legend", "r-board"]])


def messy(seed):
    """Deliberately hostile: jittered boxes, unbound arrows, a scribble, a
    floating label. Everything structural here is inference, and the correct
    output says so."""
    sb = SceneBuilder(seed)
    truth = empty_ir("messy")
    rng = sb.rng
    labels = ["cache?", "db", "svc A"]
    boxes = []
    for i, lab in enumerate(labels):
        b = sb.rect(60 + i * 210 + rng.uniform(-25, 25), 120 + rng.uniform(-30, 30),
                    text=lab)
        boxes.append(b)
        _obs(truth, b, "containerId")
        label_el = sb.elements[-1]
        _obs(truth, label_el, "text")
        _node(truth, f"n{i + 1}", lab, "r-all", [b["id"], label_el["id"]])
    for i in range(2):
        a = sb.arrow(boxes[i], boxes[i + 1], bound=False)
        _inf(truth, a, "arrowhead-geometry")
        truth["edges"].append({"from": f"n{i + 1}", "to": f"n{i + 2}", "directed": True,
                               "elementIds": [a["id"]], "bucket": "inferred",
                               "basis": "arrowhead-geometry", "flagged": True})
    scribble = sb.freedraw(560, 300)
    _drop(truth, scribble, "freedraw scribble, uninterpretable")
    floater = sb.text(420, 340, "check with infra team", size=14)
    _obs(truth, floater, "text")
    _node(truth, "n-floater", "check with infra team", "r-all", [floater["id"]])
    truth["regions"].append({"id": "r-all", "archetype": "mixed-canvas",
                             "elementIds": [e["id"] for e in sb.elements],
                             "bucket": "inferred", "basis": "proximity"})
    return _finish(sb, truth, "canvas-order-fallback", ["r-all"])


FAMILIES = {
    "doc-layout": doc_layout,
    "linear-flow": linear_flow,
    "nested-containment": nested_containment,
    "mixed-canvas": mixed_canvas,
    "colour-decoy": colour_decoy,
    "legend-colour": legend_colour,
    "messy": messy,
}
