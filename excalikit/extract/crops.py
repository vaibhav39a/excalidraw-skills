"""Crops: lossless projections of the source scene.

A crop is a SUBSET of original elements at ORIGINAL coordinates — never a
redraw. That is what makes it provable: every element in the crop must match
its source element byte-for-byte (id, version, properties). Re-laying-out is
interpretation and belongs nowhere near the faithful body.

Emitted as .excalidraw.svg — one artifact, both audiences: the SVG renders
inline for humans, the embedded payload carries the scene for agents. The
embed is the exact inverse of unwrap's chain.
"""

from __future__ import annotations

import base64
import json
import zlib

from ..render import scene_to_svg


class CropFidelityError(Exception):
    pass


def crop_scene(scene, element_ids):
    """Subset the scene to element_ids, carrying the files entries referenced
    by any image elements — a crop whose images dangle renders broken."""
    wanted = set(element_ids)
    elements = [el for el in scene["elements"] if el["id"] in wanted]
    file_ids = {el.get("fileId") for el in elements
                if el["type"] == "image" and el.get("fileId")}
    missing = {fid for fid in file_ids if fid not in scene.get("files", {})}
    files = {fid: scene["files"][fid] for fid in file_ids if fid not in missing}
    return {
        "type": "excalidraw",
        "version": 2,
        "source": scene.get("source", "excalikit-crop"),
        "elements": elements,
        "appState": {"viewBackgroundColor": "#ffffff"},
        "files": files,
    }, sorted(missing)


def embed_payload(svg_text, scene):
    """Embed the scene as excalidraw does: scene JSON -> zlib -> latin-1
    bstring envelope -> base64 between payload markers."""
    compressed = zlib.compress(json.dumps(scene).encode("utf8"))
    envelope = json.dumps({
        "version": "1", "encoding": "bstring", "compressed": True,
        "encoded": compressed.decode("latin1"),
    })
    b64 = base64.b64encode(envelope.encode("latin1")).decode("ascii")
    marker = ("<metadata><!-- payload-type:application/vnd.excalidraw+json -->"
              f"<!-- payload-version:2 --><!-- payload-start -->{b64}"
              "<!-- payload-end --></metadata>")
    head, _, tail = svg_text.partition(">")
    return head + ">" + marker + tail


def check_fidelity(crop, source_scene):
    """Every crop element must be identical to its source element, and every
    image's file entry must be present. Raises CropFidelityError."""
    source = {el["id"]: el for el in source_scene["elements"]}
    problems = []
    for el in crop["elements"]:
        src = source.get(el["id"])
        if src is None:
            problems.append(f"element {el['id']} not in source scene")
        elif json.dumps(el, sort_keys=True) != json.dumps(src, sort_keys=True):
            problems.append(f"element {el['id']} differs from source (crop must not modify)")
        if el["type"] == "image" and el.get("fileId") not in crop.get("files", {}):
            problems.append(f"image element {el['id']} references absent file entry")
    if problems:
        raise CropFidelityError("; ".join(problems))
    return True


def write_crop(scene, element_ids, out_path):
    """Emit a region crop as .excalidraw.svg. Returns list of missing file ids
    (for the dropped bucket) — missing files degrade, they don't crash."""
    crop, missing_files = crop_scene(scene, element_ids)
    check_fidelity(crop, scene)
    svg = embed_payload(scene_to_svg(crop), crop)
    with open(out_path, "w", encoding="utf8") as fh:
        fh.write(svg)
    return missing_files
