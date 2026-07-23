"""Generation pipeline CLI: document.md -> scene(.excalidraw + .excalidraw.svg).

    python3 -m excalikit.generate.pipeline <document.md> <outdir> [--seed N]

Writes:
    scene.excalidraw        plain scene JSON
    scene.excalidraw.svg    rendered + embedded payload (both audiences)
    planned-ir.json         the IR the document was planned into
    generation-report.json  quality checks, ambiguities, unrepresentable content
"""

from __future__ import annotations

import json
import os
import sys

from ..extract.crops import embed_payload
from ..render import scene_to_svg
from .layout import layout
from .plan import plan
from .quality import check_scene


def generate(document_text, seed=7):
    ir, report = plan(document_text)
    scene, node_map = layout(ir, seed=seed)
    # the planned IR's synthetic ids now have real elements; record the mapping
    quality = check_scene(scene, crossing_bound=max(2, len(ir.get("edges", []))))
    report["quality"] = quality
    report["nodeElementMap"] = node_map
    return scene, ir, report


def run(document_path, outdir, seed=7):
    with open(document_path, encoding="utf8") as fh:
        text = fh.read()
    scene, ir, report = generate(text, seed=seed)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "scene.excalidraw"), "w", encoding="utf8") as fh:
        json.dump(scene, fh, indent=1, sort_keys=True)
    with open(os.path.join(outdir, "scene.excalidraw.svg"), "w", encoding="utf8") as fh:
        fh.write(embed_payload(scene_to_svg(scene), scene))
    with open(os.path.join(outdir, "planned-ir.json"), "w", encoding="utf8") as fh:
        json.dump(ir, fh, indent=1, sort_keys=True)
    with open(os.path.join(outdir, "generation-report.json"), "w", encoding="utf8") as fh:
        json.dump(report, fh, indent=1, sort_keys=True)
    return scene, ir, report


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    seed = 7
    if "--seed" in argv:
        seed = int(argv[argv.index("--seed") + 1])
    if len(args) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    _, _, report = run(args[0], args[1], seed=seed)
    if not report["quality"]["passed"]:
        print("\n".join(report["quality"]["problems"]), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
