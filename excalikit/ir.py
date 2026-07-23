"""Scene IR — the single contract between extraction and generation.

The IR carries nodes, directed edges, regions, groups, text, colour roles, reading
order, and provenance. It carries NO geometry: coordinates belong to scenes, and
round-trip comparison happens here precisely so that invented coordinates never
count against equality.

Buckets: every source element id lands in exactly one of `observed` / `inferred` /
`dropped` — the coverage invariant that makes silence impossible. An inferred entry
must name its basis; a dropped entry must name its reason.
"""

from __future__ import annotations

BUCKETS = ("observed", "inferred", "dropped")

# Signals an inferred claim may rest on. `canvas-order-fallback` doubles as the
# reading-order rule recorded when no signal distinguishes candidate orders.
INFERENCE_BASES = (
    "proximity",
    "alignment",
    "shared-fill",
    "colour-convention",
    "arrowhead-geometry",
    "font-size",
    "canvas-order-fallback",
)

# What an observed claim may cite: explicit scene data only.
OBSERVED_BASES = (
    "text",
    "startBinding",
    "endBinding",
    "containerId",
    "frameId",
    "groupIds",
    "legend",
)

COLOUR_ROLES = (
    "category",
    "status",
    "grouping",
    "emphasis",
    "zone",
    "legend-declared",
    "decorative",
)

READING_ORDER_RULES = (
    "column-major",
    "row-major",
    "arrow-following",
    "top-to-bottom",
    "canvas-order-fallback",
)


class IRValidationError(Exception):
    """Raised with a list of human-readable violations."""

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def empty_ir(source_file="", element_count=0):
    return {
        "source": {"file": source_file, "elementCount": element_count},
        "elements": {},  # element id -> {bucket, basis?/reason?, flagged?}
        "nodes": [],     # {id, text, region, elementIds, bucket, basis}
        "edges": [],     # {from, to, directed, elementIds, bucket, basis}
        "regions": [],   # {id, name?, archetype, elementIds, bucket, basis}
        "groups": [],    # {id, memberNodeIds, bucket, basis}
        "colourRole": None,          # one of COLOUR_ROLES or None
        "legendElementIds": [],      # cited when colourRole == legend-declared
        "readingOrder": {"rule": None, "regions": []},
    }


def _check_entry(eid, entry, errors):
    bucket = entry.get("bucket")
    if bucket not in BUCKETS:
        errors.append(f"element {eid}: bucket {bucket!r} not in {BUCKETS}")
        return
    if bucket == "inferred" and entry.get("basis") not in INFERENCE_BASES:
        errors.append(f"element {eid}: inferred without a valid basis (got {entry.get('basis')!r})")
    if bucket == "observed" and entry.get("basis") not in OBSERVED_BASES:
        errors.append(f"element {eid}: observed must cite explicit scene data (got {entry.get('basis')!r})")
    if bucket == "dropped" and not entry.get("reason"):
        errors.append(f"element {eid}: dropped without a reason")


def validate_ir(ir, scene_element_ids):
    """Validate structure and the coverage invariant against the source scene.

    Every id in `scene_element_ids` must appear in exactly one bucket; an id the
    scene doesn't have may not appear at all. Raises IRValidationError listing
    every violation rather than stopping at the first.
    """
    errors = []
    elements = ir.get("elements")
    if not isinstance(elements, dict):
        raise IRValidationError(["ir.elements must be a dict of element id -> entry"])

    scene_ids = set(scene_element_ids)
    ir_ids = set(elements)
    for eid in sorted(scene_ids - ir_ids):
        errors.append(f"element {eid}: in scene but in no bucket (coverage violation)")
    for eid in sorted(ir_ids - scene_ids):
        errors.append(f"element {eid}: bucketed but not in scene")
    # A dict key is unique by construction, so "two buckets" can only be smuggled
    # in as a claim-level contradiction: an element cited by a claim whose bucket
    # disagrees with the element's own entry.
    for eid, entry in elements.items():
        _check_entry(eid, entry, errors)

    for kind in ("nodes", "edges", "regions", "groups"):
        for claim in ir.get(kind, []):
            if claim.get("bucket") not in BUCKETS:
                errors.append(f"{kind} claim {claim}: bucket missing or invalid")
            for eid in claim.get("elementIds", []):
                entry = elements.get(eid)
                if entry is None:
                    errors.append(f"{kind} claim cites unknown element {eid}")
                # Content claims (nodes/edges/groups) may not be built on dropped
                # elements — that would be interpreting the uninterpreted. Regions
                # are spatial, not content: a dropped scribble still sits inside a
                # region and must appear in its crop, so regions are exempt.
                elif (kind != "regions"
                      and claim.get("bucket") in ("observed", "inferred")
                      and entry["bucket"] == "dropped"):
                    errors.append(f"{kind} claim cites dropped element {eid}")

    role = ir.get("colourRole")
    if role is not None and role not in COLOUR_ROLES:
        errors.append(f"colourRole {role!r} not in {COLOUR_ROLES}")
    if role == "legend-declared" and not ir.get("legendElementIds"):
        errors.append("colourRole legend-declared without legendElementIds")

    order = ir.get("readingOrder", {})
    if order.get("rule") is not None and order["rule"] not in READING_ORDER_RULES:
        errors.append(f"readingOrder.rule {order['rule']!r} not in {READING_ORDER_RULES}")
    region_ids = {r["id"] for r in ir.get("regions", [])}
    for rid in order.get("regions", []):
        if rid not in region_ids:
            errors.append(f"readingOrder names unknown region {rid}")

    if errors:
        raise IRValidationError(errors)
    return True


def _node_key(ir, node_id):
    for n in ir.get("nodes", []):
        if n["id"] == node_id:
            return n.get("text", "")
    return node_id


def _comparable(ir):
    """Project an IR onto its geometry-free comparable core.

    Nodes compare by text; edges by (from-text, to-text, directed); regions by
    (archetype, frozenset of member node texts); reading order by rule + the
    sequence of region archetypes. Element ids and buckets are provenance, not
    content, and are deliberately excluded — a regenerated board has new ids
    and (by construction) better buckets.
    """
    nodes = sorted(n.get("text", "") for n in ir.get("nodes", []))
    edges = sorted(
        (_node_key(ir, e["from"]), _node_key(ir, e["to"]), bool(e.get("directed", True)))
        for e in ir.get("edges", [])
    )
    node_text = {n["id"]: n.get("text", "") for n in ir.get("nodes", [])}
    region_members = {}
    for n in ir.get("nodes", []):
        region_members.setdefault(n.get("region"), []).append(n.get("text", ""))
    regions = sorted(
        (r.get("archetype", ""), tuple(sorted(region_members.get(r["id"], []))))
        for r in ir.get("regions", [])
        # arrow-only / frame-only regions have no node content: structural
        # noise for comparison purposes (a cross-region arrow's auto-region)
        if region_members.get(r["id"])
    )
    region_arch = {r["id"]: r.get("archetype", "") for r in ir.get("regions", [])}
    order = [region_arch.get(rid, rid)
             for rid in ir.get("readingOrder", {}).get("regions", [])
             if region_members.get(rid)]
    # decorative and None both mean "colour carries no meaning" — a regenerated
    # board correctly drops decoy colours, and that must not read as a diff
    role = ir.get("colourRole")
    return {
        "nodes": nodes,
        "edges": edges,
        "regions": regions,
        "colourRole": None if role == "decorative" else role,
        "orderSequence": order,
    }


def ir_equal(a, b):
    """IR-level equality for round-trip use. Geometry is excluded by construction."""
    return _comparable(a) == _comparable(b)


def ir_diff(a, b):
    """Human-readable differences between two IRs' comparable cores."""
    ca, cb = _comparable(a), _comparable(b)
    out = []
    for key in ca:
        if ca[key] != cb[key]:
            out.append(f"{key}: {ca[key]!r} != {cb[key]!r}")
    return out
