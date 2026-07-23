import json
import os
import tempfile
import unittest

from excalikit.runner import load_locked, run_iteration

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@unittest.skipUnless(os.path.isdir(os.path.join(ROOT, "corpus")),
                     "corpus not built (python3 -m excalikit.fixgen fixtures/specs corpus)")
class TestHarnessEndToEnd(unittest.TestCase):
    """The instrument must work before any real skill exists: the stub passes
    every gate while scoring zero on structure, and the naive baseline fails
    gates — proving gates and structure are independent tiers."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        config = {
            "iteration": 1,
            "corpus": os.path.join(ROOT, "corpus"),
            "workspace": cls.tmp.name,
            "with": {"name": "stub",
                     "cmd": "python3 -m excalikit.stubconvert {scene} {outdir}"},
            "without": {"name": "naive",
                        "cmd": "python3 -m excalikit.stubconvert {scene} {outdir} --mode naive"},
            "assertions": {"linear-flow": ["file:document.md", "contains:Ingest"]},
            "deterministic_check": True,
            "include_locked": False,
        }
        cls.config_path = os.path.join(cls.tmp.name, "config.json")
        with open(cls.config_path, "w") as fh:
            json.dump(config, fh)
        os.chdir(ROOT)  # locked.json is resolved relative to the repo root
        cls.out = run_iteration(cls.config_path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_stub_passes_all_gates(self):
        for fixture, r in self.out["results"].items():
            gates = r["with"]["grading"]["gates"]
            self.assertTrue(gates["all_passed"],
                            f"{fixture}: stub failed gates: {gates}")

    def test_stub_scores_zero_structure(self):
        for fixture, r in self.out["results"].items():
            s = r["with"]["grading"]["structure"]
            self.assertEqual(s["nodes"]["f1"], 0.0, fixture)
            truth = json.load(open(os.path.join(ROOT, "corpus", fixture, "truth.json")))
            if truth.get("edges"):
                self.assertEqual(s["edges"]["f1"], 0.0, fixture)

    def test_tiers_are_independent(self):
        # gates 100% + structure 0 in one run = the tiers measure different things
        b = self.out["benchmark"]["run_summary"]["with_skill"]
        self.assertEqual(b["gatePassRate"], 1.0)
        self.assertEqual(b["structure"]["nodeF1"], 0.0)

    def test_naive_baseline_fails_gates(self):
        for fixture, r in self.out["results"].items():
            self.assertFalse(r["without"]["grading"]["gates"]["all_passed"],
                             f"{fixture}: naive baseline unexpectedly passed gates")

    def test_stub_task_grading_splits_not_stated(self):
        # The stub refuses everything: notStated questions pass, stated fail.
        for fixture, r in self.out["results"].items():
            task = r["with"]["grading"]["task"]
            self.assertIsNotNone(task, fixture)
            ns_pass, ns_total = task["notStatedHandled"].split("/")
            self.assertEqual(ns_pass, ns_total, f"{fixture}: refusals must pass notStated")
            self.assertLess(task["passed"], task["total"],
                            f"{fixture}: refusing stated questions must fail them")

    def test_locked_fixtures_excluded(self):
        locked = load_locked()
        self.assertTrue(locked)
        for fixture in self.out["results"]:
            self.assertNotIn(fixture.split("--")[0], locked)
        self.assertTrue(any(s.split("--")[0] in locked for s in self.out["skippedLocked"]))

    def test_scorecard_contract(self):
        with open(self.out["scorecard"], encoding="utf8") as fh:
            card = fh.read()
        for required in ("Baseline delta", "What this does not measure",
                         "Splits (reported separately", "wild: n/a",
                         "accounting, NOT correctness"):
            self.assertIn(required, card)
        self.assertNotIn("overall accuracy", card.lower())

    def test_benchmark_and_feedback_written(self):
        ws = self.out["workspace"]
        self.assertTrue(os.path.exists(os.path.join(ws, "benchmark.json")))
        with open(os.path.join(ws, "feedback.json"), encoding="utf8") as fh:
            feedback = json.load(fh)
        self.assertTrue(all(v == "" for v in feedback.values()))

    def test_determinism_gate_ran(self):
        any_fixture = next(iter(self.out["results"].values()))
        self.assertIn("determinism", any_fixture["with"]["grading"]["gates"])
        self.assertTrue(any_fixture["with"]["grading"]["gates"]["determinism"]["passed"])


if __name__ == "__main__":
    unittest.main()
