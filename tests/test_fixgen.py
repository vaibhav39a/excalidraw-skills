import json
import os
import tempfile
import unittest

from excalikit.fixgen import FixtureSpecError, build_all, build_fixture, load_spec
from excalikit.layouts import FAMILIES
from excalikit.selfcheck import SelfCheckError, check_fixture

SPECS_DIR = os.path.join(os.path.dirname(__file__), "..", "fixtures", "specs")


def load_all_specs():
    return [load_spec(os.path.join(SPECS_DIR, f))
            for f in sorted(os.listdir(SPECS_DIR)) if f.endswith(".json")]


class TestFamilies(unittest.TestCase):
    def test_all_seven_families_build_and_selfcheck(self):
        for spec in load_all_specs():
            variants = build_fixture(spec)
            self.assertIn("explicit", variants)
            for variant, (scene, truth) in variants.items():
                meta = {"family": spec["family"], "variant": variant}
                check_fixture(f"{spec['name']}--{variant}", meta, scene, truth)

    def test_determinism_same_seed_same_bytes(self):
        for spec in load_all_specs():
            a = build_fixture(spec)
            b = build_fixture(spec)
            for variant in a:
                self.assertEqual(
                    json.dumps(a[variant][0], sort_keys=True),
                    json.dumps(b[variant][0], sort_keys=True),
                    f"{spec['name']}--{variant} not deterministic",
                )

    def test_different_seed_different_scene(self):
        s1, _ = FAMILIES["messy"](1)
        s2, _ = FAMILIES["messy"](2)
        self.assertNotEqual(json.dumps(s1, sort_keys=True), json.dumps(s2, sort_keys=True))


class TestDegradation(unittest.TestCase):
    def spec(self):
        return next(s for s in load_all_specs() if s["name"] == "linear-flow")

    def test_ladder_preserves_logical_content(self):
        variants = build_fixture(self.spec())
        base = variants["explicit"][1]
        for variant in ("implicit", "ambiguous"):
            truth = variants[variant][1]
            self.assertEqual(
                sorted(n["text"] for n in truth["nodes"]),
                sorted(n["text"] for n in base["nodes"]),
            )
            self.assertEqual(len(truth["edges"]), len(base["edges"]))
            self.assertEqual(truth["readingOrder"]["regions"],
                             base["readingOrder"]["regions"])

    def test_ladder_downgrades_explicitness(self):
        variants = build_fixture(self.spec())
        explicit_edges = variants["explicit"][1]["edges"]
        ambiguous_edges = variants["ambiguous"][1]["edges"]
        self.assertTrue(all(e["bucket"] == "observed" for e in explicit_edges))
        self.assertTrue(all(e["bucket"] == "inferred" for e in ambiguous_edges))
        implicit_regions = variants["implicit"][1]["regions"]
        self.assertTrue(all(r["bucket"] == "inferred" for r in implicit_regions))

    def test_implicit_has_no_frames(self):
        scene = build_fixture(self.spec())["implicit"][0]
        self.assertFalse(any(el["type"] == "frame" for el in scene["elements"]))


class TestSpecValidation(unittest.TestCase):
    def _write_spec(self, spec):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "s.json")
        with open(p, "w") as fh:
            json.dump(spec, fh)
        return p

    def test_missing_not_stated_question_rejected(self):
        p = self._write_spec({
            "name": "x", "family": "messy", "seed": 1, "split": "clean",
            "questions": [{"q": "a?", "answer": "b"}],
        })
        with self.assertRaises(FixtureSpecError):
            load_spec(p)

    def test_unknown_family_rejected(self):
        p = self._write_spec({
            "name": "x", "family": "nope", "seed": 1, "split": "clean",
            "questions": [{"q": "a?", "answer": "b", "notStated": True}],
        })
        with self.assertRaises(FixtureSpecError):
            load_spec(p)


class TestSelfCheckCatchesBugs(unittest.TestCase):
    def test_tampered_truth_is_caught(self):
        # Simulate a generator bug: truth claims a node text the scene lacks.
        scene, truth = FAMILIES["linear-flow"](23)
        truth["nodes"][0]["text"] = "NotOnTheBoard"
        with self.assertRaises(SelfCheckError):
            check_fixture("tampered", {"family": "linear-flow", "variant": "explicit"},
                          scene, truth)

    def test_decoy_without_variety_is_caught(self):
        scene, truth = FAMILIES["colour-decoy"](53)
        for el in scene["elements"]:
            if el["type"] == "rectangle":
                el["backgroundColor"] = "#ffc9c9"  # decoy stops tempting
        with self.assertRaises(SelfCheckError):
            check_fixture("flat-decoy", {"family": "colour-decoy", "variant": "explicit"},
                          scene, truth)


class TestBuildAll(unittest.TestCase):
    def test_build_all_writes_expected_layout(self):
        with tempfile.TemporaryDirectory() as out:
            written = build_all(SPECS_DIR, out)
            # 7 explicit + 4 degradable * 2 ladder variants
            self.assertEqual(len(written), 15)
            for d in written:
                for f in ("scene.excalidraw", "truth.json", "questions.json", "meta.json"):
                    self.assertTrue(os.path.exists(os.path.join(d, f)), f"{d}/{f}")


if __name__ == "__main__":
    unittest.main()
