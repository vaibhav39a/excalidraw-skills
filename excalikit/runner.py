"""Eval runner: paired with/without runs over the corpus, graded and reported.

Converter contract — any converter (stub, script, or an agent wrapper) is a
shell command template with placeholders:

    {scene}      path to scene.excalidraw
    {questions}  path to questions.json
    {outdir}     directory to write into

and must write into {outdir}:

    ir.json       Scene IR
    document.md   the human-facing document
    answers.json  list of answer strings, one per question (optional)

Eval config (evals/harness.json):

    {
      "iteration": 1,
      "corpus": "corpus",
      "workspace": "workspace",
      "with": {"name": "stub", "cmd": "python3 -m excalikit.stubconvert {scene} {outdir}"},
      "without": {"name": "none", "cmd": "..."},        // or a previous-version snapshot
      "assertions": {"<fixture>": ["file:document.md", "contains:..."], ...},
      "deterministic_check": true,
      "include_locked": false
    }

The paired run is the point: the reported result is the delta, not either
absolute number. Runs get clean context by construction — each is a fresh
subprocess with only the fixture as input.

Usage: python3 -m excalikit.runner evals/harness.json
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import time

from .grading import grade_assertions, grade_questions, run_gates, score_structure
from .report import render_scorecard, write_benchmark
from .unwrap import load_scene

LOCKED_FILE = os.path.join("fixtures", "locked.json")


def load_locked():
    if os.path.exists(LOCKED_FILE):
        with open(LOCKED_FILE, encoding="utf8") as fh:
            return set(json.load(fh)["locked"])
    return set()


def _fixtures(corpus_dir, include_locked):
    locked = load_locked()
    skipped = []
    out = []
    for name in sorted(os.listdir(corpus_dir)):
        d = os.path.join(corpus_dir, name)
        if not os.path.isdir(d):
            continue
        base = name.split("--")[0]
        if not include_locked and base in locked:
            skipped.append(name)
            continue
        out.append(name)
    return out, skipped


def _run_converter(cmd_template, scene_path, questions_path, outdir):
    os.makedirs(outdir, exist_ok=True)
    cmd = cmd_template.format(scene=shlex.quote(scene_path),
                              questions=shlex.quote(questions_path),
                              outdir=shlex.quote(outdir))
    t0 = time.monotonic()
    proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=600)
    duration_ms = int((time.monotonic() - t0) * 1000)
    timing = {"duration_ms": duration_ms, "total_tokens": None,
              "note": "tokens unknown for subprocess converters; agent wrappers "
                      "should write timing.json themselves"}
    timing_path = os.path.join(outdir, "timing.json")
    if not os.path.exists(timing_path):
        with open(timing_path, "w", encoding="utf8") as fh:
            json.dump(timing, fh, indent=1)
    return proc.returncode, proc.stderr[-2000:] if proc.stderr else ""


def _read_json(path, default=None):
    if os.path.exists(path):
        with open(path, encoding="utf8") as fh:
            return json.load(fh)
    return default


def _read_text(path):
    if os.path.exists(path):
        with open(path, encoding="utf8") as fh:
            return fh.read()
    return ""


def _grade_run(fixture_dir, outdir, assertions, deterministic_pair):
    scene = load_scene(os.path.join(fixture_dir, "scene.excalidraw"))
    truth = _read_json(os.path.join(fixture_dir, "truth.json"))
    questions = _read_json(os.path.join(fixture_dir, "questions.json"), [])
    ir = _read_json(os.path.join(outdir, "ir.json"))
    document = _read_text(os.path.join(outdir, "document.md"))
    answers = _read_json(os.path.join(outdir, "answers.json"))

    if ir is None:
        grading = {"gates": {"all_passed": False,
                             "wellformed_coverage": {"passed": False,
                                                     "evidence": "no ir.json produced"}},
                   "structure": None, "task": None}
    else:
        grading = {
            "gates": run_gates(scene, ir, document, deterministic_pair),
            "structure": score_structure(truth, ir),
            "task": grade_questions(questions, answers) if answers else None,
        }
    if assertions:
        grading["assertions"] = grade_assertions(assertions, outdir, document)
    with open(os.path.join(outdir, "grading.json"), "w", encoding="utf8") as fh:
        json.dump(grading, fh, indent=1, sort_keys=True)
    return grading


def run_iteration(config_path):
    with open(config_path, encoding="utf8") as fh:
        config = json.load(fh)
    corpus = config["corpus"]
    iteration = config["iteration"]
    ws = os.path.join(config["workspace"], f"iteration-{iteration}")
    fixtures, skipped = _fixtures(corpus, config.get("include_locked", False))

    results = {}
    for fixture in fixtures:
        fdir = os.path.join(corpus, fixture)
        scene_path = os.path.join(fdir, "scene.excalidraw")
        questions_path = os.path.join(fdir, "questions.json")
        meta = _read_json(os.path.join(fdir, "meta.json"), {})
        results[fixture] = {"split": meta.get("split", "clean")}
        for config_name in ("with", "without"):
            spec = config.get(config_name)
            if not spec:
                continue
            outdir = os.path.join(ws, f"eval-{fixture}", f"{config_name}_skill", "outputs")
            rc, err = _run_converter(spec["cmd"], scene_path, questions_path, outdir)
            deterministic_pair = None
            if config.get("deterministic_check"):
                outdir2 = outdir + "-rerun"
                _run_converter(spec["cmd"], scene_path, questions_path, outdir2)
                deterministic_pair = (_read_json(os.path.join(outdir, "ir.json")),
                                      _read_json(os.path.join(outdir2, "ir.json")))
            grading = _grade_run(fdir, outdir, config.get("assertions", {}).get(fixture),
                                 deterministic_pair)
            results[fixture][config_name] = {
                "returncode": rc, "stderr": err,
                "grading": grading,
                "timing": _read_json(os.path.join(outdir, "timing.json"), {}),
            }

    # feedback.json scaffold: one empty slot per fixture; empty means "looked fine"
    feedback_path = os.path.join(ws, "feedback.json")
    if not os.path.exists(feedback_path):
        os.makedirs(ws, exist_ok=True)
        with open(feedback_path, "w", encoding="utf8") as fh:
            json.dump({f: "" for f in fixtures}, fh, indent=1, sort_keys=True)

    benchmark = write_benchmark(ws, results)
    scorecard_path = render_scorecard(ws, config, results, benchmark, skipped)
    return {"workspace": ws, "results": results, "benchmark": benchmark,
            "scorecard": scorecard_path, "skippedLocked": skipped}


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    out = run_iteration(argv[1])
    print(out["scorecard"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
