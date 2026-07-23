import json
import os
import tempfile
import unittest

from excalikit.extract.colour import classify_colour, find_legend
from excalikit.extract.crops import CropFidelityError, check_fidelity, crop_scene, write_crop
from excalikit.extract.mermaid import MermaidError, flowchart, validate_subset
from excalikit.extract.pipeline import extract, run
from excalikit.fixgen import build_fixture, load_spec
from excalikit.grading import score_structure
from excalikit.ir import validate_ir
from excalikit.unwrap import load_scene

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPECS = os.path.join(ROOT, "fixtures", "specs")


def fixture(name):
    spec = load_spec(os.path.join(SPECS, f"{name.split('--')[0]}.json"))
    variants = build_fixture(spec)
    variant = name.split("--")[1] if "--" in name else "explicit"
    return variants[variant]


class TestPipelineOnCorpus(unittest.TestCase):
    def _score(self, name):
        scene, truth = fixture(name)
        ir, ctx = extract(scene, name)
        validate_ir(ir, [el["id"] for el in scene["elements"]])
        return score_structure(truth, ir), ir, ctx

    def test_clean_fixtures_score_perfect(self):
        for name in ("linear-flow", "doc-layout", "mixed-canvas",
                     "nested-containment", "legend-colour", "colour-decoy"):
            s, _, _ = self._score(name)
            self.assertEqual(s["nodes"]["f1"], 1.0, name)
            self.assertEqual(s["edges"]["f1"], 1.0, name)
            self.assertEqual(s["segmentationARI"], 1.0, name)
            self.assertEqual(s["readingOrderTau"], 1.0, name)
            self.assertEqual(s["overclaim"]["hallucinationCount"], 0, name)
            self.assertEqual(s["calibration"]["silentErrors"], 0, name)

    def test_decoy_yields_silence(self):
        _, ir, ctx = self._score("colour-decoy")
        self.assertEqual(ir["colourRole"], "decorative")
        self.assertNotIn("groups", ctx["colour"])

    def test_legend_promotes_colour_to_observed(self):
        _, ir, ctx = self._score("legend-colour")
        self.assertEqual(ir["colourRole"], "legend-declared")
        self.assertTrue(ir["legendElementIds"])
        for eid in ir["legendElementIds"]:
            self.assertEqual(ir["elements"][eid], {"bucket": "observed", "basis": "legend"})
        self.assertEqual(set(ctx["colour"]["mapping"].values()),
                         {"done", "at-risk", "blocked"})

    def test_messy_errors_are_flagged_not_silent(self):
        s, ir, _ = self._score("messy")
        c = s["calibration"]
        if c["wrong"]:
            self.assertEqual(c["silentErrors"], 0,
                             "wrong claims on the messy board must be flagged")
            self.assertEqual(c["flaggedErrorRecall"], 1.0)

    def test_messy_scribble_dropped_with_reason(self):
        _, ir, ctx = self._score("messy")
        dropped = [e for e in ir["elements"].values() if e["bucket"] == "dropped"]
        self.assertTrue(any("freedraw" in e.get("reason", "") for e in dropped))
        self.assertTrue(ctx["dropped"])

    def test_unbound_arrows_are_inferred_and_reviewed(self):
        _, ir, ctx = self._score("linear-flow--ambiguous")
        arrow_entries = [e for eid, e in ir["elements"].items()
                         if ir["elements"][eid].get("basis") == "arrowhead-geometry"]
        self.assertTrue(arrow_entries)
        self.assertTrue(all(e["bucket"] == "inferred" for e in arrow_entries))
        self.assertTrue(any("no binding" in item for item in ctx["needsReview"]))


class TestDeterminismAndAnchors(unittest.TestCase):
    def test_same_scene_same_output(self):
        scene, _ = fixture("mixed-canvas")
        ir1, _ = extract(scene, "x")
        ir2, _ = extract(scene, "x")
        self.assertEqual(json.dumps(ir1, sort_keys=True), json.dumps(ir2, sort_keys=True))

    def test_frame_anchored_region_ids_are_stable_names(self):
        scene, _ = fixture("linear-flow")
        ir, _ = extract(scene, "x")
        self.assertIn("region-frame-pipeline", [r["id"] for r in ir["regions"]])

    def test_local_edit_changes_only_its_region(self):
        scene, _ = fixture("doc-layout")
        with tempfile.TemporaryDirectory() as tmp:
            p1, p2 = os.path.join(tmp, "a"), os.path.join(tmp, "b")
            spath = os.path.join(tmp, "scene.excalidraw")
            with open(spath, "w") as fh:
                json.dump(scene, fh)
            run(spath, p1)
            # edit one text in Column 3 only
            for el in scene["elements"]:
                if el.get("text") == "Wild is never tuned on.":
                    el["text"] = el["originalText"] = "Wild stays untouched."
            with open(spath, "w") as fh:
                json.dump(scene, fh)
            run(spath, p2)
            d1 = open(os.path.join(p1, "document.md")).read()
            d2 = open(os.path.join(p2, "document.md")).read()
            sections1 = d1.split("\n## ")
            sections2 = d2.split("\n## ")
            self.assertEqual(len(sections1), len(sections2))
            changed = [i for i, (a, b) in enumerate(zip(sections1, sections2)) if a != b]
            self.assertEqual(len(changed), 1, f"only Column 3 should change, got {changed}")
            self.assertIn("Column 3", sections2[changed[0]])


class TestCrops(unittest.TestCase):
    def test_crop_roundtrips_through_unwrap(self):
        scene, _ = fixture("linear-flow")
        ids = [el["id"] for el in scene["elements"]][:3]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "region.excalidraw.svg")
            write_crop(scene, ids, path)
            recovered = load_scene(path)
            self.assertEqual({el["id"] for el in recovered["elements"]}, set(ids))
            # lossless: recovered elements byte-identical to source
            src = {el["id"]: el for el in scene["elements"]}
            for el in recovered["elements"]:
                self.assertEqual(json.dumps(el, sort_keys=True),
                                 json.dumps(src[el["id"]], sort_keys=True))

    def test_fidelity_check_rejects_modification(self):
        scene, _ = fixture("linear-flow")
        crop, _ = crop_scene(scene, [scene["elements"][0]["id"]])
        crop["elements"][0] = dict(crop["elements"][0], x=999)  # a "redraw"
        with self.assertRaises(CropFidelityError):
            check_fidelity(crop, scene)

    def test_image_files_carried_and_dangling_reported(self):
        scene, _ = fixture("linear-flow")
        scene["files"] = {"f1": {"mimeType": "image/png", "dataURL": "data:,x"}}
        scene["elements"].append({"id": "img1", "type": "image", "x": 0, "y": 0,
                                  "width": 10, "height": 10, "fileId": "f1"})
        scene["elements"].append({"id": "img2", "type": "image", "x": 5, "y": 5,
                                  "width": 10, "height": 10, "fileId": "GONE"})
        crop, missing = crop_scene(scene, ["img1", "img2"])
        self.assertIn("f1", crop["files"])
        self.assertEqual(missing, ["GONE"])


class TestMermaid(unittest.TestCase):
    def test_emitted_flowchart_validates(self):
        mm = flowchart([("n1", "Ingest"), ("n2", "Validate [fast]")],
                       [("n1", "n2")])
        self.assertTrue(validate_subset(mm))

    def test_validator_rejects_outside_grammar(self):
        with self.assertRaises(MermaidError):
            validate_subset("flowchart LR\n    click A callback")

    def test_validator_rejects_undefined_node(self):
        with self.assertRaises(MermaidError):
            validate_subset('flowchart LR\n    a["A"]\n    a --> ghost')


class TestColour(unittest.TestCase):
    def test_no_legend_without_labels(self):
        swatch = {"id": "s", "type": "rectangle", "x": 0, "y": 0, "width": 20,
                  "height": 20, "backgroundColor": "#f00"}
        self.assertIsNone(find_legend([swatch]))

    def test_varied_fills_without_pattern_is_decorative(self):
        els = [{"id": f"r{i}", "type": "rectangle", "x": i * 100, "y": 0,
                "width": 80, "height": 40, "backgroundColor": c}
               for i, c in enumerate(["#f00", "#0f0", "#00f", "#ff0", "#f0f"])]
        self.assertEqual(classify_colour(els)["role"], "decorative")

    def test_document_contract(self):
        scene, _ = fixture("messy")
        with tempfile.TemporaryDirectory() as tmp:
            spath = os.path.join(tmp, "scene.excalidraw")
            with open(spath, "w") as fh:
                json.dump(scene, fh)
            _, doc = run(spath, tmp)
        for section in ("## Inferred", "## Not interpreted", "## Needs review",
                        "## Alternative readings", "Accounting: observed"):
            self.assertIn(section, doc)
        import re
        self.assertIsNone(re.search(r"\b(accuracy|success)\b[^.\n]{0,40}?\d{1,3}\s*%",
                                    doc, re.I))


if __name__ == "__main__":
    unittest.main()
