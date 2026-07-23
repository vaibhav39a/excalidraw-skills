"""Round-trip: board -> extract -> document -> generate -> re-extract -> compare.

Compared on the IR, never on geometry (generation invents every coordinate).
Scored only where the first extraction already passed structural evaluation
against ground truth — a converter consistently wrong in both directions
round-trips perfectly, and that must not read as success. The result carries
the caveat in-band: necessary condition, not evidence of correctness.

    python3 -m excalikit.generate.roundtrip <fixture-dir> <outdir>
"""

from __future__ import annotations

import json
import os
import sys

from ..extract.pipeline import extract, run as extract_run
from ..grading import score_roundtrip, score_structure
from ..unwrap import load_scene
from .pipeline import run as generate_run


def roundtrip_fixture(fixture_dir, outdir):
    os.makedirs(outdir, exist_ok=True)
    scene_path = os.path.join(fixture_dir, "scene.excalidraw")
    truth_path = os.path.join(fixture_dir, "truth.json")

    # leg 1: board -> IR + document
    ir1, _doc = extract_run(scene_path, os.path.join(outdir, "extract1"))
    with open(truth_path, encoding="utf8") as fh:
        truth = json.load(fh)
    structure = score_structure(truth, ir1)

    # leg 2: document -> board
    generate_run(os.path.join(outdir, "extract1", "document.md"),
                 os.path.join(outdir, "generated"))

    # leg 3: regenerated board -> IR again
    regen_scene = load_scene(os.path.join(outdir, "generated", "scene.excalidraw"))
    ir2, _ = extract(regen_scene, "regenerated")

    result = {
        "structure": {"nodeF1": structure["nodes"]["f1"],
                      "edgeF1": structure["edges"]["f1"]},
        "roundtrip": score_roundtrip(ir1, ir2, structure),
    }
    with open(os.path.join(outdir, "roundtrip.json"), "w", encoding="utf8") as fh:
        json.dump(result, fh, indent=1, sort_keys=True)
    return result


def sweep(corpus_dir, outdir):
    """Round-trip every fixture in the corpus; write a summary that keeps the
    three outcomes separate (equal / different / not-scored) — they mean
    different things and must not blend into one rate."""
    summary = {"equal": [], "different": {}, "notScored": {}}
    for name in sorted(os.listdir(corpus_dir)):
        fdir = os.path.join(corpus_dir, name)
        if not os.path.isfile(os.path.join(fdir, "scene.excalidraw")):
            continue
        result = roundtrip_fixture(fdir, os.path.join(outdir, name))
        rt = result["roundtrip"]
        if not rt["scored"]:
            summary["notScored"][name] = rt["reason"]
        elif rt["equal"]:
            summary["equal"].append(name)
        else:
            summary["different"][name] = rt["differences"]
    summary["caveat"] = ("equal means stable through doc->board->doc on the IR: "
                         "a necessary condition, not evidence of correctness")
    with open(os.path.join(outdir, "roundtrip-summary.json"), "w", encoding="utf8") as fh:
        json.dump(summary, fh, indent=1, sort_keys=True)
    return summary


def main(argv):
    if len(argv) == 4 and argv[1] == "--sweep":
        summary = sweep(argv[2], argv[3])
        print(json.dumps({k: (v if k != "different" else list(v))
                          for k, v in summary.items()}, indent=1))
        return 0
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    result = roundtrip_fixture(argv[1], argv[2])
    print(json.dumps(result["roundtrip"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
