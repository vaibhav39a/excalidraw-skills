"""Trivial converters that prove the instrument before any real skill exists.

`stub` mode is maximally honest and minimally useful: it interprets nothing,
drops every element with a reason, answers every question with a refusal. It
must PASS every gate (coverage, fidelity, no-global-accuracy) while scoring
zero on structure — demonstrating the tiers are independent: gates measure
honesty, structure measures interpretation, and one cannot buy the other.

`naive` mode is the opposite pole for the without-skill baseline: it grabs
every text as a node and calls everything observed without basis — the kind of
output a bare agent produces. It fails IR validation, so it fails gates.

Usage: python3 -m excalikit.stubconvert {scene} {outdir} [--mode stub|naive]
       (accepts and ignores a questions path in argv for runner compatibility)
"""

from __future__ import annotations

import json
import os
import sys

from .unwrap import load_scene


def stub_outputs(scene, source_name):
    elements = {el["id"]: {"bucket": "dropped",
                           "reason": "stub converter does not interpret"}
                for el in scene["elements"]}
    ir = {
        "source": {"file": source_name, "elementCount": len(scene["elements"])},
        "elements": elements,
        "nodes": [], "edges": [], "regions": [], "groups": [],
        "colourRole": None, "legendElementIds": [],
        "readingOrder": {"rule": None, "regions": []},
    }
    doc = [
        f"# {source_name}",
        "",
        f"> Source: {source_name} · {len(scene['elements'])} elements · 0 regions",
        f"> Accounting: observed 0 · inferred 0 · dropped {len(scene['elements'])}",
        "",
        "## Not interpreted",
        "",
    ]
    for el in scene["elements"]:
        doc.append(f"- {el['type']} at ({el['x']:.0f}, {el['y']:.0f}) — stub converter does not interpret")
    return ir, "\n".join(doc) + "\n"


def naive_outputs(scene, source_name):
    """What a bare agent does: every text becomes an observed node, no buckets
    for anything else, no basis anywhere. Invalid IR by design."""
    nodes = [{"id": f"n{i}", "text": el.get("text", ""), "bucket": "observed"}
             for i, el in enumerate(scene["elements"]) if el["type"] == "text"]
    ir = {
        "source": {"file": source_name, "elementCount": len(scene["elements"])},
        "elements": {},  # coverage violation: nothing bucketed
        "nodes": nodes, "edges": [], "regions": [], "groups": [],
        "colourRole": None, "legendElementIds": [],
        "readingOrder": {"rule": None, "regions": []},
    }
    doc = f"# {source_name}\n\n" + "\n".join(f"- {n['text']}" for n in nodes) + "\n"
    return ir, doc


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    mode = "naive" if "--mode" in argv and "naive" in argv else "stub"
    scene_path, outdir = args[0], args[-1]
    scene = load_scene(scene_path)
    name = os.path.basename(os.path.dirname(os.path.abspath(scene_path)))
    ir, doc = (naive_outputs if mode == "naive" else stub_outputs)(scene, name)

    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "ir.json"), "w", encoding="utf8") as fh:
        json.dump(ir, fh, indent=1, sort_keys=True)
    with open(os.path.join(outdir, "document.md"), "w", encoding="utf8") as fh:
        fh.write(doc)
    # Answer every question with a refusal: notStated questions PASS (correct
    # refusal), stated questions FAIL (refused a stated fact) — visible proof
    # the task grader distinguishes the two.
    qpath = os.path.join(os.path.dirname(os.path.abspath(scene_path)), "questions.json")
    if os.path.exists(qpath):
        with open(qpath, encoding="utf8") as fh:
            questions = json.load(fh)
        answers = ["the board does not say (stub converter)" for _ in questions]
        with open(os.path.join(outdir, "answers.json"), "w", encoding="utf8") as fh:
            json.dump(answers, fh, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
