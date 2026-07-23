"""Planning: a markdown document -> Scene IR, drawn from explicit structure.

Preference order is the policy: mermaid blocks and lists are explicit
structure and populate the IR directly; structure inferred from prose is
marked inferred. Nothing the document does not state becomes an edge —
naming two components is not a relationship — and when the document admits
more than one plausible structure, the ambiguity is REPORTED, never silently
resolved.

The planned IR uses synthetic element ids (planned-*) since no scene exists
yet; emission replaces them with real ones and reports the mapping.
"""

from __future__ import annotations

import re

MERMAID_RE = re.compile(r"```mermaid\n(.*?)```", re.S)
NODE_DEF_RE = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\["([^"]+)"\]\s*$')
EDGE_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*-->\s*([A-Za-z_][A-Za-z0-9_]*)\s*$")
HEADING_RE = re.compile(r"^##\s+(?:\d+\.\s+)?(.+)$")
LIST_ITEM_RE = re.compile(r"^\s*[-*]\s+(.+)$")
COLOUR_LINE_RE = re.compile(r"^Colour \(legend-declared\):\s*(.+?)\.?\s*$")

# Sections extraction emits that are ABOUT the document, not board content —
# regenerating them as boxes would draw the paperwork onto the whiteboard.
META_SECTIONS = {"inferred", "not interpreted", "needs review",
                 "alternative readings"}


def _parse_mermaid(block):
    nodes, edges, problems = [], [], []
    lines = [l for l in block.split("\n") if l.strip()]
    for line in lines[1:] if lines and lines[0].startswith("flowchart") else lines:
        m = NODE_DEF_RE.match(line)
        if m:
            nodes.append((m.group(1), m.group(2)))
            continue
        m = EDGE_RE.match(line)
        if m:
            edges.append((m.group(1), m.group(2)))
            continue
        problems.append(f"mermaid line outside understood grammar: {line.strip()!r}")
    return nodes, edges, problems


def plan(document_text):
    """Returns (ir, report). report: {"ambiguities": [...], "unrepresentable": [...]}"""
    ir = {
        "source": {"file": "planned-document", "elementCount": 0},
        "elements": {}, "nodes": [], "edges": [], "regions": [], "groups": [],
        "colourRole": None, "legendElementIds": [],
        "readingOrder": {"rule": "top-to-bottom", "regions": []},
    }
    report = {"ambiguities": [], "unrepresentable": []}

    # split into sections by ## headings; content before the first ## is header
    sections = []
    current = {"title": None, "lines": []}
    body = document_text.split("\n---\n")[0]  # extraction's meta divider
    for line in body.split("\n"):
        h = HEADING_RE.match(line)
        if h:
            if current["title"] or current["lines"]:
                sections.append(current)
            current = {"title": h.group(1).strip(), "lines": []}
        else:
            current["lines"].append(line)
    sections.append(current)

    # pre-pass: a declared colour mapping may appear in any section (typically
    # the legend section, which follows the board it colours) — scan the whole
    # body BEFORE processing sections, or suffix-stripping runs mappingless
    for line in body.split("\n"):
        cm = COLOUR_LINE_RE.match(line.strip())
        if cm:
            mapping = {}
            for pair in cm.group(1).split(","):
                if "=" in pair:
                    fill, label = pair.split("=", 1)
                    mapping[fill.strip()] = label.strip()
            if mapping:
                ir["colourRole"] = "legend-declared"
                ir["colourMapping"] = mapping

    node_n = 0
    for si, section in enumerate(sections):
        title = (section["title"] or "").strip()
        if title.lower() in META_SECTIONS:
            continue
        text = "\n".join(section["lines"])
        rid = f"region-{si + 1:02d}-" + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") \
            if title else f"region-{si + 1:02d}"
        region_nodes, region_edges = [], []
        mermaid_blocks = MERMAID_RE.findall(text)

        for block in mermaid_blocks:
            m_nodes, m_edges, problems = _parse_mermaid(block)
            report["unrepresentable"] += problems
            local = {}
            existing = {n["text"]: n["id"] for n in ir["nodes"]}
            for mid, label in m_nodes:
                if label in existing:
                    # a Connections section references nodes drawn elsewhere;
                    # reuse them — a node is its text, not its section
                    local[mid] = existing[label]
                    continue
                node_n += 1
                nid = f"n{node_n:03d}"
                local[mid] = nid
                region_nodes.append({"id": nid, "text": label, "region": rid,
                                     "bucket": "observed", "basis": "text"})
            for a, b in m_edges:
                if a in local and b in local:
                    region_edges.append({"from": local[a], "to": local[b],
                                         "directed": True, "bucket": "observed",
                                         "basis": "text"})

        if any(COLOUR_LINE_RE.match(l.strip()) for l in section["lines"]) \
                and not LIST_ITEM_RE.search(text) and not MERMAID_RE.search(text):
            continue  # a pure legend section: the mapping IS its content

        prose = "" if title.lower() == "connections" else MERMAID_RE.sub("", text)
        items = [LIST_ITEM_RE.match(l).group(1).strip()
                 for l in prose.split("\n") if LIST_ITEM_RE.match(l)]
        # a blank line separates nodes; contiguous lines are ONE node's text —
        # this mirrors how extraction lays a multi-line text element into the body
        paragraphs, buf = [], []
        for line in prose.split("\n"):
            stripped = line.strip()
            if LIST_ITEM_RE.match(line) or stripped.startswith(("!", ">", "#")):
                stripped = ""
            if stripped:
                buf.append(stripped)
            elif buf:
                paragraphs.append("\n".join(buf))
                buf = []
        if buf:
            paragraphs.append("\n".join(buf))

        known = {n["text"] for n in region_nodes} | {n["text"] for n in ir["nodes"]}
        labels = set((ir.get("colourMapping") or {}).values())
        for content in items + paragraphs:
            if not content or content in known:
                continue  # already claimed (mermaid or another section); don't double-draw
            colour_value = None
            if labels:
                m = re.match(r"^(.*)\s+\(([^()]+)\)$", content)
                if m and m.group(2) in labels:
                    content, colour_value = m.group(1), m.group(2)
            node_n += 1
            node = {"id": f"n{node_n:03d}", "text": content, "region": rid,
                    "bucket": "observed", "basis": "text"}
            if colour_value:
                node["colourValue"] = colour_value
            region_nodes.append(node)

        if not region_nodes and not region_edges:
            continue
        archetype = ("linear-flow" if region_edges
                     else "prose" if not items else "matrix")
        if region_edges and len(region_nodes) > len({e["from"] for e in region_edges}
                                                    | {e["to"] for e in region_edges}):
            report["ambiguities"].append(
                f"Section {title or rid}: has both a diagram and loose items — the "
                "loose items are drawn as plain nodes, unconnected; if they belong "
                "in the flow the document must say where.")
        ir["nodes"] += region_nodes
        ir["edges"] += region_edges
        if region_nodes:  # an edges-only section (Connections) is not a region
            ir["regions"].append({"id": rid, "name": title or None,
                                  "archetype": archetype,
                                  "elementIds": [], "bucket": "observed",
                                  "basis": "text"})
            ir["readingOrder"]["regions"].append(rid)

    if not ir["nodes"]:
        report["unrepresentable"].append(
            "document contains no headings, lists, or mermaid to draw")
    return ir, report
