"""Benchmark aggregation and the scorecard.

The scorecard's two structural rules, straight from the spec:
- tiers are never averaged into a global number, and coverage is described as
  accounting, not correctness
- every scorecard ends with the fixed "what this does not measure" section
"""

from __future__ import annotations

import json
import os

NOT_MEASURED = """\
## What this does not measure

- Whether the document matches the author's actual intent — only the intent the
  fixture spec encoded.
- Generalisation beyond the covered families.
- Prose quality (needs a judge, not this harness).
- Wild-set performance until real boards are annotated; no synthetic score here
  predicts it.
"""


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 4) if xs else None


def _config_summary(results, config_name):
    gates_passed = []
    node_f1, edge_f1, ari, tau = [], [], [], []
    halluc, severe_misplace = 0, 0
    silent, wrong, flagged_recalls = 0, 0, []
    task_pass = task_total = 0
    not_stated_pass = not_stated_total = 0
    durations = []
    tokens = []
    decoy_hits = 0

    for fixture, r in results.items():
        run = r.get(config_name)
        if not run:
            continue
        g = run["grading"]
        gates_passed.append(bool(g["gates"].get("all_passed")))
        s = g.get("structure")
        if s:
            node_f1.append(s["nodes"]["f1"])
            edge_f1.append(s["edges"]["f1"])
            ari.append(s["segmentationARI"])
            tau.append(s["readingOrderTau"])
            halluc += s["overclaim"]["hallucinationCount"]
            severe_misplace += s["overclaim"]["bucketMisplacement"]["severe"]
            decoy_hits += bool(s["overclaim"]["decoySusceptible"])
            c = s["calibration"]
            silent += c["silentErrors"]
            wrong += c["wrong"]
            if c["flaggedErrorRecall"] is not None:
                flagged_recalls.append(c["flaggedErrorRecall"])
        t = g.get("task")
        if t:
            task_pass += t["passed"]
            task_total += t["total"]
            ns_pass, ns_total = t["notStatedHandled"].split("/")
            not_stated_pass += int(ns_pass)
            not_stated_total += int(ns_total)
        timing = run.get("timing", {})
        if timing.get("duration_ms") is not None:
            durations.append(timing["duration_ms"])
        if timing.get("total_tokens") is not None:
            tokens.append(timing["total_tokens"])

    n = len(gates_passed)
    return {
        "runs": n,
        "gatePassRate": round(sum(gates_passed) / n, 4) if n else None,
        "structure": {"nodeF1": _mean(node_f1), "edgeF1": _mean(edge_f1),
                      "segmentationARI": _mean(ari), "readingOrderTau": _mean(tau)},
        "overclaim": {"hallucinations": halluc,
                      "severeBucketMisplacements": severe_misplace,
                      "decoySusceptibleFixtures": decoy_hits},
        "calibration": {"silentErrors": silent, "wrongClaims": wrong,
                        "flaggedErrorRecall": _mean(flagged_recalls)},
        "task": {"passed": task_pass, "total": task_total,
                 "notStated": f"{not_stated_pass}/{not_stated_total}"},
        "cost": {"meanDurationMs": _mean(durations),
                 "meanTokens": _mean(tokens)},
    }


def _delta(a, b):
    if a is None or b is None:
        return None
    return round(a - b, 4)


def write_benchmark(ws, results):
    with_summary = _config_summary(results, "with")
    without_summary = _config_summary(results, "without")
    benchmark = {
        "run_summary": {
            "with_skill": with_summary,
            "without_skill": without_summary,
            "delta": {
                "gatePassRate": _delta(with_summary["gatePassRate"],
                                       without_summary["gatePassRate"]),
                "nodeF1": _delta(with_summary["structure"]["nodeF1"],
                                 without_summary["structure"]["nodeF1"]),
                "edgeF1": _delta(with_summary["structure"]["edgeF1"],
                                 without_summary["structure"]["edgeF1"]),
                "meanDurationMs": _delta(with_summary["cost"]["meanDurationMs"],
                                         without_summary["cost"]["meanDurationMs"]),
            },
        }
    }
    os.makedirs(ws, exist_ok=True)
    with open(os.path.join(ws, "benchmark.json"), "w", encoding="utf8") as fh:
        json.dump(benchmark, fh, indent=1, sort_keys=True)
    return benchmark


def _splits(results, config_name):
    by_split = {}
    for fixture, r in results.items():
        run = r.get(config_name)
        if not run or not run["grading"].get("structure"):
            continue
        s = run["grading"]["structure"]
        by_split.setdefault(r["split"], []).append(s["nodes"]["f1"])
    return {split: _mean(v) for split, v in sorted(by_split.items())}


def _nondiscriminating(results):
    """Assertions that pass in both configurations (inflate without informing)
    or fail in both (possibly broken)."""
    both_pass, both_fail = [], []
    for fixture, r in results.items():
        w = r.get("with", {}).get("grading", {}).get("assertions")
        wo = r.get("without", {}).get("grading", {}).get("assertions")
        if not w or not wo:
            continue
        wo_map = {a["text"]: a["passed"] for a in wo["assertion_results"]}
        for a in w["assertion_results"]:
            other = wo_map.get(a["text"])
            if a["passed"] is True and other is True:
                both_pass.append((fixture, a["text"]))
            if a["passed"] is False and other is False:
                both_fail.append((fixture, a["text"]))
    return both_pass, both_fail


def render_scorecard(ws, config, results, benchmark, skipped_locked):
    b = benchmark["run_summary"]
    w, wo, d = b["with_skill"], b["without_skill"], b["delta"]
    lines = [
        f"# Scorecard — iteration {config['iteration']}",
        "",
        "## Baseline delta (the headline)",
        "",
        "| | with skill | without | delta |",
        "|---|---|---|---|",
        f"| gate pass rate | {w['gatePassRate']} | {wo['gatePassRate']} | {d['gatePassRate']} |",
        f"| node F1 | {w['structure']['nodeF1']} | {wo['structure']['nodeF1']} | {d['nodeF1']} |",
        f"| edge F1 | {w['structure']['edgeF1']} | {wo['structure']['edgeF1']} | {d['edgeF1']} |",
        f"| mean duration ms | {w['cost']['meanDurationMs']} | {wo['cost']['meanDurationMs']} | {d['meanDurationMs']} |",
        f"| mean tokens | {w['cost']['meanTokens']} | {wo['cost']['meanTokens']} | — |",
        "",
        "## Gates (provable: pass/fail, no scoring)",
        "",
        f"Coverage & fidelity gates pass rate (with skill): {w['gatePassRate']}.",
        "A passing gate means nothing was silently dropped or misquoted — it is",
        "accounting, NOT correctness.",
        "",
        "## Calibration (headline accuracy metric)",
        "",
        f"- flagged-error recall: {w['calibration']['flaggedErrorRecall']}",
        f"- silent errors (confident AND wrong): {w['calibration']['silentErrors']}",
        f"- wrong claims: {w['calibration']['wrongClaims']}",
        "",
        "## Structure (estimated vs fixture ground truth; never averaged into one number)",
        "",
        f"- node F1: {w['structure']['nodeF1']}",
        f"- edge F1: {w['structure']['edgeF1']}",
        f"- segmentation ARI: {w['structure']['segmentationARI']}",
        f"- reading-order tau: {w['structure']['readingOrderTau']}",
        "",
        "## Over-claiming",
        "",
        f"- hallucinated nodes/edges: {w['overclaim']['hallucinations']}"
        + (" ← investigate, target is 0" if w['overclaim']['hallucinations'] else ""),
        f"- severe bucket misplacements (inferred→observed): {w['overclaim']['severeBucketMisplacements']}"
        + (" ← worst error class" if w['overclaim']['severeBucketMisplacements'] else ""),
        f"- decoy-susceptible fixtures: {w['overclaim']['decoySusceptibleFixtures']}",
        "",
        "## Task-based",
        "",
        f"- questions passed: {w['task']['passed']}/{w['task']['total']}",
        f"- \"board does not say\" handled: {w['task']['notStated']}",
        "",
        "## Splits (reported separately, never averaged)",
        "",
    ]
    for split, score in _splits(results, "with").items():
        lines.append(f"- {split}: node F1 {score}")
    if not _splits(results, "with"):
        lines.append("- (no structural scores)")
    lines += ["- wild: n/a — no annotated real boards yet", ""]
    if skipped_locked:
        lines += [f"Locked fixtures excluded from this iteration: {', '.join(skipped_locked)}", ""]

    both_pass, both_fail = _nondiscriminating(results)
    lines += ["## Assertion discrimination report", ""]
    if both_pass:
        lines.append("Pass in BOTH configs (remove or replace — they inflate without informing):")
        lines += [f"- {f}: {t}" for f, t in both_pass]
    if both_fail:
        lines.append("Fail in BOTH configs (investigate as possibly broken):")
        lines += [f"- {f}: {t}" for f, t in both_fail]
    if not both_pass and not both_fail:
        lines.append("None detected this iteration.")
    lines += ["", NOT_MEASURED]

    path = os.path.join(ws, "scorecard.md")
    with open(path, "w", encoding="utf8") as fh:
        fh.write("\n".join(lines))
    return path
