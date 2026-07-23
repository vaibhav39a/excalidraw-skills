import json
import os
import tempfile
import unittest

from excalikit.extract.pipeline import extract
from excalikit.fixgen import build_fixture, load_spec
from excalikit.generate.layout import layout
from excalikit.generate.plan import plan
from excalikit.generate.pipeline import generate
from excalikit.generate.quality import check_scene
from excalikit.generate.roundtrip import roundtrip_fixture
from excalikit.unwrap import load_scene

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPECS = os.path.join(ROOT, "fixtures", "specs")

DOC = """# board

## 1. Pipeline

```mermaid
flowchart LR
    a["Ingest"]
    b["Publish"]
    a --> b
```

## 2. Notes

First note paragraph.

Second note
spanning two lines.
"""


class TestPlan(unittest.TestCase):
    def test_mermaid_populates_directly(self):
        ir, report = plan(DOC)
        texts = {n["text"] for n in ir["nodes"]}
        self.assertIn("Ingest", texts)
        self.assertEqual(len(ir["edges"]), 1)
        self.assertFalse(report["unrepresentable"])

    def test_paragraphs_are_nodes_lines_are_not(self):
        ir, _ = plan(DOC)
        texts = {n["text"] for n in ir["nodes"]}
        self.assertIn("Second note\nspanning two lines.", texts)
        self.assertNotIn("Second note", texts)

    def test_no_edges_invented_from_prose(self):
        ir, _ = plan("## S\n\nAuth service.\n\nBilling service.\n")
        self.assertEqual(ir["edges"], [])

    def test_ambiguity_reported_not_resolved(self):
        doc = ("## Flow\n\n```mermaid\nflowchart LR\n    a[\"A\"]\n    b[\"B\"]\n"
               "    a --> b\n```\n\nLoose item outside the flow.\n")
        ir, report = plan(doc)
        self.assertTrue(report["ambiguities"])
        # the loose item exists as a node but gained no edge
        self.assertEqual(len(ir["edges"]), 1)

    def test_meta_sections_not_drawn(self):
        doc = DOC + "\n---\n\n## Inferred\n\n- something\n\n## Needs review\n\n- x\n"
        ir, _ = plan(doc)
        self.assertNotIn("something", {n["text"] for n in ir["nodes"]})

    def test_colour_line_prepass_strips_suffixes(self):
        doc = ("## Board\n\n- SSO (blocked)\n- Login (done)\n\n"
               "## Legend\n\nColour (legend-declared): #ffc9c9 = blocked, #b2f2bb = done\n")
        ir, _ = plan(doc)
        by_text = {n["text"]: n for n in ir["nodes"]}
        self.assertIn("SSO", by_text)
        self.assertEqual(by_text["SSO"]["colourValue"], "blocked")
        self.assertEqual(ir["colourRole"], "legend-declared")

    def test_empty_document_reported(self):
        _, report = plan("")
        self.assertTrue(report["unrepresentable"])


class TestLayout(unittest.TestCase):
    def test_deterministic(self):
        ir, _ = plan(DOC)
        s1, _ = layout(ir, seed=7)
        s2, _ = layout(ir, seed=7)
        self.assertEqual(json.dumps(s1, sort_keys=True), json.dumps(s2, sort_keys=True))

    def test_explicit_structure_emitted(self):
        ir, _ = plan(DOC)
        scene, _ = layout(ir)
        arrows = [el for el in scene["elements"] if el["type"] == "arrow"]
        self.assertTrue(arrows)
        for a in arrows:
            self.assertTrue(a["startBinding"] and a["endBinding"])
        frames = [el for el in scene["elements"] if el["type"] == "frame"]
        self.assertTrue(all(f.get("name") for f in frames))
        labels = [el for el in scene["elements"]
                  if el["type"] == "text" and el.get("containerId")]
        self.assertTrue(labels)

    def test_meaningful_colour_gets_a_legend(self):
        doc = ("## Board\n\n- SSO (blocked)\n- Login (done)\n\n"
               "## Legend\n\nColour (legend-declared): #ffc9c9 = blocked, #b2f2bb = done\n")
        ir, _ = plan(doc)
        scene, _ = layout(ir)
        fills = {el["backgroundColor"] for el in scene["elements"]
                 if el["type"] == "rectangle" and el["backgroundColor"] != "transparent"}
        self.assertIn("#ffc9c9", fills)
        swatches = [el for el in scene["elements"] if el["type"] == "rectangle"
                    and el["width"] <= 40]
        self.assertEqual(len(swatches), 2, "legend must be drawn when colour means something")

    def test_no_colour_role_means_neutral(self):
        ir, _ = plan(DOC)
        scene, _ = layout(ir)
        for el in scene["elements"]:
            if el["type"] == "rectangle":
                self.assertEqual(el["backgroundColor"], "transparent")


class TestQuality(unittest.TestCase):
    def test_generated_scenes_pass(self):
        scene, _, report = generate(DOC)
        self.assertTrue(report["quality"]["passed"], report["quality"]["problems"])

    def test_overlap_detected(self):
        scene = {"elements": [
            {"id": "a", "type": "rectangle", "x": 0, "y": 0, "width": 100,
             "height": 50, "backgroundColor": "transparent"},
            {"id": "b", "type": "rectangle", "x": 50, "y": 20, "width": 100,
             "height": 50, "backgroundColor": "transparent"},
        ], "files": {}}
        r = check_scene(scene)
        self.assertFalse(r["passed"])
        self.assertTrue(any("overlap" in p for p in r["problems"]))

    def test_schema_gap_detected(self):
        r = check_scene({"elements": [{"id": "t", "type": "text", "x": 0, "y": 0}],
                         "files": {}})
        self.assertTrue(any("missing" in p for p in r["problems"]))

    def test_escaped_label_detected(self):
        scene = {"elements": [
            {"id": "c", "type": "rectangle", "x": 0, "y": 0, "width": 60,
             "height": 30, "backgroundColor": "transparent"},
            {"id": "t", "type": "text", "x": 200, "y": 200, "width": 50,
             "height": 20, "text": "far away", "fontSize": 14, "containerId": "c"},
        ], "files": {}}
        r = check_scene(scene)
        self.assertTrue(any("escapes" in p for p in r["problems"]))


class TestRoundTrip(unittest.TestCase):
    """The learnings pass: every scored fixture round-trips EQUAL on the IR,
    and the structurally-failing fixture is refused, not scored."""

    def _fixture_dir(self, name):
        spec = load_spec(os.path.join(SPECS, f"{name.split('--')[0]}.json"))
        variant = name.split("--")[1] if "--" in name else "explicit"
        scene, truth = build_fixture(spec)[variant]
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "scene.excalidraw"), "w") as fh:
            json.dump(scene, fh)
        with open(os.path.join(d, "truth.json"), "w") as fh:
            json.dump(truth, fh)
        return d

    def test_all_scored_fixtures_roundtrip_equal(self):
        for name in ("linear-flow", "mixed-canvas", "doc-layout",
                     "nested-containment", "legend-colour", "colour-decoy",
                     "linear-flow--ambiguous", "doc-layout--implicit"):
            with tempfile.TemporaryDirectory() as out:
                result = roundtrip_fixture(self._fixture_dir(name), out)
                self.assertTrue(result["roundtrip"]["scored"], name)
                self.assertTrue(result["roundtrip"]["equal"],
                                f"{name}: {result['roundtrip']['differences']}")
                self.assertIn("necessary condition", result["roundtrip"]["caveat"])

    def test_structural_failure_gates_roundtrip(self):
        with tempfile.TemporaryDirectory() as out:
            result = roundtrip_fixture(self._fixture_dir("messy"), out)
            self.assertFalse(result["roundtrip"]["scored"])
            self.assertIn("must not read as success", result["roundtrip"]["reason"])

    def test_regenerated_board_reads_back_as_observed(self):
        # the machine-readable-by-construction claim, verified
        with tempfile.TemporaryDirectory() as out:
            roundtrip_fixture(self._fixture_dir("linear-flow"), out)
            regen = load_scene(os.path.join(out, "generated", "scene.excalidraw"))
            ir2, _ = extract(regen, "regen")
            for e in ir2["edges"]:
                self.assertEqual(e["bucket"], "observed")
            for r in ir2["regions"]:
                self.assertEqual(r["bucket"], "observed", r)


if __name__ == "__main__":
    unittest.main()
