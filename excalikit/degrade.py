"""Degradation ladder: strip structural signal, keep logical content.

Each pass takes a freshly built (scene, truth) and removes one class of explicit
signal, downgrading the corresponding truth claims from observed to inferred —
because after degradation, a correct converter can only *infer* those facts, and
grading must expect exactly that. The logical content (node texts, edge pairs,
region membership, reading order) never changes across the ladder.

Ladder:
  implicit   = strip frames + strip groups        (structure by proximity only)
  ambiguous  = implicit + unbind arrows + jitter  (hostile)
"""

from __future__ import annotations

import random


def _strip_frames(scene, truth):
    frame_ids = {el["id"] for el in scene["elements"] if el["type"] == "frame"}
    scene["elements"] = [el for el in scene["elements"] if el["id"] not in frame_ids]
    for el in scene["elements"]:
        el["frameId"] = None
    for fid in frame_ids:
        truth["elements"].pop(fid, None)
    for region in truth["regions"]:
        region["elementIds"] = [e for e in region["elementIds"] if e not in frame_ids]
        if region.get("basis") == "frameId":
            region["bucket"] = "inferred"
            region["basis"] = "proximity"
            region.pop("name", None)  # the frame's name died with the frame


def _strip_groups(scene, truth):
    had_groups = any(el.get("groupIds") for el in scene["elements"])
    for el in scene["elements"]:
        el["groupIds"] = []
    if had_groups:
        for region in truth["regions"]:
            if region.get("basis") == "groupIds":
                region["bucket"] = "inferred"
                region["basis"] = "proximity"
        truth["groups"] = []


def _unbind_arrows(scene, truth):
    for el in scene["elements"]:
        if el["type"] == "arrow":
            el["startBinding"] = None
            el["endBinding"] = None
            entry = truth["elements"].get(el["id"])
            if entry and entry["bucket"] == "observed":
                truth["elements"][el["id"]] = {"bucket": "inferred",
                                               "basis": "arrowhead-geometry"}
        if el.get("boundElements"):
            el["boundElements"] = [b for b in el["boundElements"] if b["type"] != "arrow"] or None
    for edge in truth["edges"]:
        if edge.get("basis") in ("startBinding", "endBinding"):
            edge["bucket"] = "inferred"
            edge["basis"] = "arrowhead-geometry"
            edge["flagged"] = True


def _jitter(scene, seed, amount=15):
    rng = random.Random(seed * 7919 + 13)
    for el in scene["elements"]:
        el["x"] += rng.uniform(-amount, amount)
        el["y"] += rng.uniform(-amount, amount)


def make_implicit(spec, family_fn):
    scene, truth = family_fn(spec["seed"])
    _strip_frames(scene, truth)
    _strip_groups(scene, truth)
    truth["source"]["elementCount"] = len(scene["elements"])
    return scene, truth


def make_ambiguous(spec, family_fn):
    scene, truth = make_implicit(spec, family_fn)
    _unbind_arrows(scene, truth)
    _jitter(scene, spec["seed"])
    if truth["readingOrder"]["rule"] in ("column-major", "row-major"):
        # Jitter erodes the alignment the rule rests on; grading should accept
        # the fallback as well as the original rule's order.
        truth["orderRuleRelaxed"] = True
    return scene, truth


LADDER = {
    "implicit": make_implicit,
    "ambiguous": make_ambiguous,
}
