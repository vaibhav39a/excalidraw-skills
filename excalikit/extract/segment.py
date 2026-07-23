"""Segmentation: how many distinct things are on this canvas, and where does
each begin and end? Step zero — a wrong region boundary makes every downstream
claim for that region confidently wrong.

Precedence is explicit structure over inferred structure, always:
    frames  >  groups  >  arrow-connected components  >  proximity

Each region records how it was found (basis) and therefore which bucket its
claim lands in: frame/group segmentation is observed; connectivity and
proximity are inferred.
"""

from __future__ import annotations


def _bounds(el):
    return (el["x"], el["y"], el["x"] + el["width"], el["y"] + el["height"])


def _center(el):
    x0, y0, x1, y1 = _bounds(el)
    return ((x0 + x1) / 2, (y0 + y1) / 2)


def _gap(a, b):
    """Edge-to-edge distance between two elements' boxes (0 if overlapping)."""
    ax0, ay0, ax1, ay1 = _bounds(a)
    bx0, by0, bx1, by1 = _bounds(b)
    dx = max(bx0 - ax1, ax0 - bx1, 0)
    dy = max(by0 - ay1, ay0 - by1, 0)
    return (dx * dx + dy * dy) ** 0.5


class Region:
    def __init__(self, rid, element_ids, basis, name=None):
        self.id = rid
        self.element_ids = list(element_ids)
        self.basis = basis          # frameId | groupIds | startBinding | proximity
        # Bound-arrow connectivity is explicit scene data, like frames/groups;
        # only proximity is judgement.
        self.bucket = "observed" if basis in ("frameId", "groupIds", "startBinding") else "inferred"
        self.name = name

    def elements(self, by_id):
        return [by_id[e] for e in self.element_ids if e in by_id]


def _arrow_endpoints(el, elements_by_id, live):
    """Endpoint element ids for an arrow: bindings when present, else nearest
    elements to the arrow's endpoints (the inferred path)."""
    if el.get("startBinding") and el.get("endBinding"):
        return (el["startBinding"]["elementId"], el["endBinding"]["elementId"], "startBinding")
    pts = el.get("points") or [[0, 0], [el["width"], el["height"]]]
    start = (el["x"] + pts[0][0], el["y"] + pts[0][1])
    end = (el["x"] + pts[-1][0], el["y"] + pts[-1][1])

    def nearest(pt):
        best, best_d = None, 1e18
        for other in live:
            if other["id"] == el["id"] or other["type"] in ("arrow", "freedraw"):
                continue
            cx, cy = _center(other)
            d = (cx - pt[0]) ** 2 + (cy - pt[1]) ** 2
            if d < best_d:
                best, best_d = other["id"], d
        return best

    return (nearest(start), nearest(end), "arrowhead-geometry")


def segment(scene, proximity_gap=120):
    """Partition live elements into regions. Returns (regions, unassigned_ids).

    Bound labels (containerId) always travel with their container; arrows
    travel with their endpoints. Elements claimed by explicit structure are
    excluded from the inferred passes — explicit wins, and proximity may not
    override it.
    """
    live = [el for el in scene["elements"] if not el.get("isDeleted")]
    by_id = {el["id"]: el for el in live}
    assigned = {}
    regions = []

    # 1. frames — the strongest signal, and they carry names
    for frame in (el for el in live if el["type"] == "frame"):
        members = [el["id"] for el in live
                   if el.get("frameId") == frame["id"]] + [frame["id"]]
        rid = f"region-frame-{frame.get('name') or frame['id']}".lower().replace(" ", "-")
        regions.append(Region(rid, members, "frameId", frame.get("name")))
        for m in members:
            assigned[m] = rid

    # 2. groups (top-level group id = last entry)
    group_members = {}
    for el in live:
        if el["id"] in assigned or not el.get("groupIds"):
            continue
        group_members.setdefault(el["groupIds"][-1], []).append(el["id"])
    for gid, members in sorted(group_members.items()):
        rid = f"region-group-{gid}".lower()
        regions.append(Region(rid, members, "groupIds"))
        for m in members:
            assigned[m] = rid

    # pull bound labels into their container's region
    for el in live:
        cid = el.get("containerId")
        if cid and cid in assigned and el["id"] not in assigned:
            rid = assigned[cid]
            next(r for r in regions if r.id == rid).element_ids.append(el["id"])
            assigned[el["id"]] = rid

    # pull arrows into the region holding both their endpoints — excalidraw
    # doesn't stamp frameId on arrows, but an arrow between two framed boxes
    # belongs to that frame's region as surely as the boxes do
    for el in live:
        if el["type"] != "arrow" or el["id"] in assigned:
            continue
        src, dst, _basis = _arrow_endpoints(el, by_id, live)
        if src in assigned and assigned.get(src) == assigned.get(dst):
            rid = assigned[src]
            next(r for r in regions if r.id == rid).element_ids.append(el["id"])
            assigned[el["id"]] = rid

    # 3. arrow-connected components over what's left
    remaining = [el for el in live if el["id"] not in assigned]
    parent = {el["id"]: el["id"] for el in remaining}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        if a in parent and b in parent:
            parent[find(a)] = find(b)

    for el in remaining:
        if el["type"] == "arrow":
            src, dst, _basis = _arrow_endpoints(el, by_id, live)
            union(el["id"], src) if src else None
            union(el["id"], dst) if dst else None
        if el.get("containerId"):
            union(el["id"], el["containerId"])

    # 4. proximity: merge remaining components whose closest members are near
    comps = {}
    for el in remaining:
        comps.setdefault(find(el["id"]), []).append(el["id"])
    comp_list = list(comps.values())
    merged = True
    while merged and len(comp_list) > 1:
        merged = False
        for i in range(len(comp_list)):
            for j in range(i + 1, len(comp_list)):
                d = min(_gap(by_id[a], by_id[b])
                        for a in comp_list[i] for b in comp_list[j])
                if d <= proximity_gap:
                    comp_list[i] += comp_list[j]
                    del comp_list[j]
                    merged = True
                    break
            if merged:
                break

    had_arrows = {el["id"] for el in remaining if el["type"] == "arrow"}
    for n, members in enumerate(sorted(comp_list, key=lambda m: min(
            (by_id[e]["x"] for e in m), default=0))):
        connected = any(m in had_arrows for m in members)
        basis = "startBinding" if connected and any(
            by_id[m].get("startBinding") for m in members if m in had_arrows
        ) else "proximity"
        regions.append(Region(f"region-auto-{n + 1}", members, basis))

    return regions, [el["id"] for el in live if el["id"] not in
                     {m for r in regions for m in r.element_ids}]
