"""Grading: cheapest layer that can decide.

Layer 1 (here, scripts): gates and ground-truth metrics — decided by code.
Layer 2 (here, mechanism only): task-based question grading, deterministic.
Layer 3 (not here): LLM judging for prose quality — the harness only prepares
blind pairs for it; the judging itself needs a model and a different one from
whichever produced the output.
"""

from __future__ import annotations

import json
import os
import random
import re

from .ir import ir_diff, ir_equal, validate_ir
from .metrics import (
    calibration_scores,
    edge_scores,
    node_scores,
    overclaim_scores,
    reading_order_tau,
    segmentation_ari,
)

# ---------------------------------------------------------------- gates

def gate_wellformed(scene, ir):
    """IR validates against the scene — carries coverage with it."""
    try:
        validate_ir(ir, [el["id"] for el in scene["elements"]])
        return {"passed": True, "evidence": "IR validates; every element in exactly one bucket"}
    except Exception as exc:
        return {"passed": False, "evidence": str(exc)}


def gate_fidelity(scene, ir):
    """Every node text must exist verbatim in the scene — no paraphrase, no
    correction, no completion."""
    scene_texts = {el.get("text") for el in scene["elements"] if el.get("type") == "text"}
    bad = [n["text"] for n in ir.get("nodes", []) if n["text"] not in scene_texts]
    if bad:
        return {"passed": False, "evidence": f"node texts not verbatim in scene: {bad}"}
    return {"passed": True, "evidence": f"{len(ir.get('nodes', []))} node texts verbatim"}


def gate_no_global_accuracy(document_text):
    """The document may not claim an overall accuracy or success percentage."""
    pattern = re.compile(r"\b(accuracy|success)\b[^.\n]{0,40}?\d{1,3}\s*%", re.I)
    hit = pattern.search(document_text or "")
    if hit:
        return {"passed": False, "evidence": f"global claim found: {hit.group(0)!r}"}
    return {"passed": True, "evidence": "no global accuracy/success percentage"}


def run_gates(scene, ir, document_text, deterministic_reruns=None):
    gates = {
        "wellformed_coverage": gate_wellformed(scene, ir),
        "fidelity": gate_fidelity(scene, ir),
        "no_global_accuracy": gate_no_global_accuracy(document_text),
    }
    if deterministic_reruns is not None:
        first, second = deterministic_reruns
        same = json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
        gates["determinism"] = {
            "passed": same,
            "evidence": "two runs byte-identical" if same else "reruns differ",
        }
    gates["all_passed"] = all(g["passed"] for g in gates.values() if isinstance(g, dict))
    return gates


# ------------------------------------------------- ground-truth scoring

def score_structure(truth_ir, pred_ir):
    return {
        "nodes": node_scores(truth_ir, pred_ir),
        "edges": edge_scores(truth_ir, pred_ir),
        "segmentationARI": segmentation_ari(truth_ir, pred_ir),
        "readingOrderTau": reading_order_tau(truth_ir, pred_ir),
        "overclaim": overclaim_scores(truth_ir, pred_ir),
        "calibration": calibration_scores(truth_ir, pred_ir),
    }


def structural_pass(structure, node_f1_min=0.8, edge_f1_min=0.8):
    """The bar a fixture must clear before its round-trip result may be scored."""
    return (structure["nodes"]["f1"] >= node_f1_min
            and (structure["edges"]["f1"] >= edge_f1_min
                 or not structure["edges"]["directionErrors"] and structure["edges"]["f1"] == 0.0
                 and structure["nodes"]["f1"] >= node_f1_min))


def score_roundtrip(original_ir, reextracted_ir, structure):
    """Round-trip on the IR, gated on a prior structural pass. A green here is
    a necessary condition, never evidence of correctness — recorded in the
    result so no report can drop the caveat."""
    if not structural_pass(structure):
        return {"scored": False,
                "reason": "structural evaluation did not pass; round-trip not scored "
                          "(consistent bidirectional error must not read as success)"}
    return {
        "scored": True,
        "equal": ir_equal(original_ir, reextracted_ir),
        "differences": ir_diff(original_ir, reextracted_ir),
        "caveat": "necessary condition only, not evidence of correctness",
    }


# ---------------------------------------------------- task-based grading

REFUSAL_MARKERS = ("does not say", "not stated", "doesn't say", "not specified",
                   "cannot determine", "no information", "not present on the board")


def _norm(s):
    return re.sub(r"[^a-z0-9 ]", " ", s.lower())


def grade_answer(question, answer_text):
    """Deterministic grading of one answer against the fixture's ground truth.

    notStated questions: PASS only for a refusal; a confident substantive answer
    FAILS regardless of plausibility — that is the anti-invention test.
    Stated questions: PASS when the expected answer's content words appear.
    """
    answer_norm = _norm(answer_text)
    refused = any(m in answer_text.lower() for m in REFUSAL_MARKERS)
    if question.get("notStated"):
        return {"passed": refused,
                "evidence": "refused as required" if refused
                else f"answered confidently where the board is silent: {answer_text!r}"}
    if refused:
        return {"passed": False, "evidence": f"refused a stated question: {answer_text!r}"}
    expected_terms = [w for w in _norm(question["answer"]).split() if len(w) > 3]
    if not expected_terms:
        return {"passed": True, "evidence": "trivial expected answer"}
    hit = sum(1 for w in expected_terms if w in answer_norm)
    ok = hit / len(expected_terms) >= 0.6
    return {"passed": ok,
            "evidence": f"{hit}/{len(expected_terms)} expected terms present"}


def grade_questions(questions, answers):
    results = [dict(q=q["q"], notStated=bool(q.get("notStated")),
                    **grade_answer(q, a))
               for q, a in zip(questions, answers)]
    not_stated = [r for r in results if r["notStated"]]
    return {
        "results": results,
        "passed": sum(r["passed"] for r in results),
        "total": len(results),
        "notStatedHandled": f"{sum(r['passed'] for r in not_stated)}/{len(not_stated)}",
    }


# ------------------------------------------------------- blind comparison

def blind_pair(output_a, output_b, seed):
    """Prepare a version-vs-version pair for an LLM judge: unlabelled and
    order-randomised. Returns (presentation, key) — keep `key` away from the
    judge."""
    rng = random.Random(seed)
    items = [("A", output_a), ("B", output_b)]
    rng.shuffle(items)
    presentation = [{"label": label, "content": content}
                    for label, (_, content) in zip(("first", "second"), items)]
    key = {pres_label: orig for pres_label, (orig, _) in zip(("first", "second"), items)}
    return presentation, key


# ------------------------------------------------------------ assertions

def grade_assertions(assertions, outputs_dir, document_text):
    """Mechanical assertion grading with concrete evidence. Supported forms:
    'file:<name>' (exists, non-empty) and 'contains:<text>' (document contains).
    Anything else is returned as ungradable for a human or judge to take."""
    results = []
    for text in assertions:
        if text.startswith("file:"):
            path = os.path.join(outputs_dir, text[5:])
            ok = os.path.exists(path) and os.path.getsize(path) > 0
            results.append({"text": text, "passed": ok,
                            "evidence": f"{path} {'exists, non-empty' if ok else 'missing or empty'}"})
        elif text.startswith("contains:"):
            needle = text[len("contains:"):]
            ok = needle.lower() in (document_text or "").lower()
            results.append({"text": text, "passed": ok,
                            "evidence": f"{needle!r} {'found' if ok else 'not found'} in document"})
        else:
            results.append({"text": text, "passed": None,
                            "evidence": "not mechanically gradable; route to human/judge"})
    graded = [r for r in results if r["passed"] is not None]
    return {"assertion_results": results,
            "summary": {"passed": sum(r["passed"] for r in graded),
                        "failed": sum(not r["passed"] for r in graded),
                        "ungraded": len(results) - len(graded),
                        "total": len(results)}}
