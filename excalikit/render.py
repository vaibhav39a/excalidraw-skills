"""Minimal geometric SVG preview of a scene. Stdlib only.

Not a faithful excalidraw renderer (no roughness, no fonts): a preview that is
geometrically honest — positions, sizes, fills, bindings, frame boundaries —
which is what corpus QA and render-success checks need. The heavyweight
faithful path (excalidraw-diagram-skill's Playwright renderer) stays available
for anything where looks matter.
"""

from __future__ import annotations

import html


def _rect(el):
    return (f'<rect x="{el["x"]:.1f}" y="{el["y"]:.1f}" width="{el["width"]:.1f}" '
            f'height="{el["height"]:.1f}" rx="6" fill="{el["backgroundColor"]}" '
            f'stroke="{el["strokeColor"]}" stroke-width="{el["strokeWidth"]}"'
            + (' stroke-dasharray="8 4"' if el.get("strokeStyle") == "dashed" else "")
            + "/>")


def _frame(el):
    label = html.escape(el.get("name") or "")
    return (f'<rect x="{el["x"]:.1f}" y="{el["y"]:.1f}" width="{el["width"]:.1f}" '
            f'height="{el["height"]:.1f}" fill="none" stroke="#868e96" '
            f'stroke-width="1.5" stroke-dasharray="4 4"/>'
            f'<text x="{el["x"] + 4:.1f}" y="{el["y"] - 6:.1f}" font-size="12" '
            f'fill="#868e96" font-family="monospace">{label}</text>')


def _text(el):
    size = el.get("fontSize", 16)
    out = []
    for i, line in enumerate(el.get("text", "").split("\n")):
        out.append(f'<text x="{el["x"]:.1f}" y="{el["y"] + size + i * size * 1.25:.1f}" '
                   f'font-size="{size}" fill="{el["strokeColor"]}" '
                   f'font-family="sans-serif">{html.escape(line)}</text>')
    return "".join(out)


def _arrow(el):
    pts = el.get("points", [[0, 0], [el["width"], el["height"]]])
    x0, y0 = el["x"], el["y"]
    path = " ".join(f"{x0 + p[0]:.1f},{y0 + p[1]:.1f}" for p in pts)
    return (f'<polyline points="{path}" fill="none" stroke="{el["strokeColor"]}" '
            f'stroke-width="{el["strokeWidth"]}" marker-end="url(#arr)"/>')


def _freedraw(el):
    pts = el.get("points", [])
    if not pts:
        return ""
    x0, y0 = el["x"], el["y"]
    path = " ".join(f"{x0 + p[0]:.1f},{y0 + p[1]:.1f}" for p in pts)
    return (f'<polyline points="{path}" fill="none" stroke="{el["strokeColor"]}" '
            f'stroke-width="1.5" opacity="0.7"/>')


DISPATCH = {
    "rectangle": _rect,
    "frame": _frame,
    "text": _text,
    "arrow": _arrow,
    "freedraw": _freedraw,
}


def scene_to_svg(scene, pad=40):
    els = [el for el in scene["elements"] if not el.get("isDeleted")]
    if not els:
        return '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>'
    x0 = min(el["x"] for el in els) - pad
    y0 = min(el["y"] for el in els) - pad
    x1 = max(el["x"] + el["width"] for el in els) + pad
    y1 = max(el["y"] + el["height"] for el in els) + pad
    body = []
    # frames first so content draws on top of their boundary
    for el in sorted(els, key=lambda e: 0 if e["type"] == "frame" else 1):
        fn = DISPATCH.get(el["type"])
        if fn:
            body.append(fn(el))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{x0:.0f} {y0:.0f} {x1 - x0:.0f} {y1 - y0:.0f}" '
        f'width="{x1 - x0:.0f}" height="{y1 - y0:.0f}">'
        '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" '
        'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        '<path d="M 0 0 L 10 5 L 0 10 z" fill="#1e1e1e"/></marker></defs>'
        f'<rect x="{x0:.0f}" y="{y0:.0f}" width="{x1 - x0:.0f}" height="{y1 - y0:.0f}" fill="#ffffff"/>'
        + "".join(body)
        + "</svg>"
    )


def render_to_file(scene, out_path):
    svg = scene_to_svg(scene)
    with open(out_path, "w", encoding="utf8") as fh:
        fh.write(svg)
    return out_path
