"""Fixture generation: spec -> scene + ground truth + questions.

A fixture spec is a small JSON file:

    {
      "name": "linear-flow",         // fixture id, also the output dir name
      "family": "linear-flow",       // key into layouts.FAMILIES
      "seed": 7,                     // determinism: same spec+seed -> same bytes
      "split": "clean",              // clean | degraded | adversarial | wild
      "degrade": true,               // also emit the degradation ladder
      "questions": [
        {"q": "...", "answer": "...", "notStated": false},
        {"q": "...", "answer": "the board does not say", "notStated": true}
      ]
    }

Every fixture ships questions for task-based evaluation, and at least one must
be a notStated question — the direct test of "don't answer what the board
doesn't say". Enforced here, at build time.

Usage: python3 -m excalikit.fixgen <specs-dir> <out-dir>
"""

from __future__ import annotations

import json
import os
import sys

from .degrade import LADDER
from .ir import validate_ir
from .layouts import FAMILIES


class FixtureSpecError(Exception):
    pass


def load_spec(path):
    with open(path, encoding="utf8") as fh:
        spec = json.load(fh)
    for key in ("name", "family", "seed", "split", "questions"):
        if key not in spec:
            raise FixtureSpecError(f"{path}: missing {key!r}")
    if spec["family"] not in FAMILIES:
        raise FixtureSpecError(f"{path}: unknown family {spec['family']!r}")
    qs = spec["questions"]
    if not qs or not any(q.get("notStated") for q in qs):
        raise FixtureSpecError(
            f"{path}: every fixture needs questions, including at least one "
            "with notStated=true"
        )
    for q in qs:
        if "q" not in q or "answer" not in q:
            raise FixtureSpecError(f"{path}: question needs 'q' and 'answer'")
    return spec


def build_fixture(spec):
    """Returns {variantName: (scene, truth)} — 'explicit' always, plus the
    degradation ladder when the spec asks for it."""
    scene, truth = FAMILIES[spec["family"]](spec["seed"])
    validate_ir(truth, [el["id"] for el in scene["elements"]])
    variants = {"explicit": (scene, truth)}
    if spec.get("degrade"):
        for variant_name, degrade_fn in LADDER.items():
            v_scene, v_truth = degrade_fn(spec, FAMILIES[spec["family"]])
            validate_ir(v_truth, [el["id"] for el in v_scene["elements"]])
            variants[variant_name] = (v_scene, v_truth)
    return variants


def _dump(path, data):
    with open(path, "w", encoding="utf8") as fh:
        json.dump(data, fh, indent=1, sort_keys=True)
        fh.write("\n")


def write_fixture(spec, out_root):
    variants = build_fixture(spec)
    written = []
    for variant, (scene, truth) in variants.items():
        d = os.path.join(out_root, spec["name"] if variant == "explicit"
                         else f"{spec['name']}--{variant}")
        os.makedirs(d, exist_ok=True)
        _dump(os.path.join(d, "scene.excalidraw"), scene)
        _dump(os.path.join(d, "truth.json"), truth)
        _dump(os.path.join(d, "questions.json"), spec["questions"])
        _dump(os.path.join(d, "meta.json"), {
            "name": spec["name"],
            "variant": variant,
            "family": spec["family"],
            "seed": spec["seed"],
            "split": spec["split"] if variant == "explicit" else "degraded",
        })
        written.append(d)
    return written


def build_all(specs_dir, out_root):
    paths = sorted(
        os.path.join(specs_dir, f) for f in os.listdir(specs_dir) if f.endswith(".json")
    )
    if not paths:
        raise FixtureSpecError(f"no specs in {specs_dir}")
    written = []
    for p in paths:
        written += write_fixture(load_spec(p), out_root)
    return written


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    written = build_all(argv[1], argv[2])
    for d in written:
        print(d)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
