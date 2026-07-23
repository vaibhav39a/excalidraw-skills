import unittest

from excalikit.ir import (
    IRValidationError,
    empty_ir,
    ir_diff,
    ir_equal,
    validate_ir,
)


def make_valid_ir():
    ir = empty_ir("board.excalidraw", 3)
    ir["elements"] = {
        "a": {"bucket": "observed", "basis": "text"},
        "b": {"bucket": "inferred", "basis": "proximity"},
        "c": {"bucket": "dropped", "reason": "freedraw scribble"},
    }
    ir["nodes"] = [
        {"id": "n1", "text": "Auth", "region": "r1", "elementIds": ["a"], "bucket": "observed", "basis": "text"},
        {"id": "n2", "text": "Cache", "region": "r1", "elementIds": ["b"], "bucket": "inferred", "basis": "proximity"},
    ]
    ir["edges"] = [
        {"from": "n1", "to": "n2", "directed": True, "elementIds": ["a"], "bucket": "observed", "basis": "startBinding"},
    ]
    ir["regions"] = [
        {"id": "r1", "archetype": "linear-flow", "elementIds": ["a", "b"], "bucket": "observed", "basis": "frameId"},
    ]
    ir["readingOrder"] = {"rule": "top-to-bottom", "regions": ["r1"]}
    return ir


class TestValidation(unittest.TestCase):
    def test_valid_ir_passes(self):
        self.assertTrue(validate_ir(make_valid_ir(), {"a", "b", "c"}))

    def test_element_in_zero_buckets_fails(self):
        ir = make_valid_ir()
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, {"a", "b", "c", "ghost"})
        self.assertTrue(any("ghost" in e and "coverage" in e for e in ctx.exception.errors))

    def test_element_not_in_scene_fails(self):
        ir = make_valid_ir()
        ir["elements"]["extra"] = {"bucket": "dropped", "reason": "x"}
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, {"a", "b", "c"})
        self.assertTrue(any("extra" in e and "not in scene" in e for e in ctx.exception.errors))

    def test_claim_contradicting_bucket_fails(self):
        # The "two buckets" smuggle: a live claim citing a dropped element.
        ir = make_valid_ir()
        ir["nodes"].append(
            {"id": "n3", "text": "Ghost", "elementIds": ["c"], "bucket": "observed", "basis": "text"}
        )
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, {"a", "b", "c"})
        self.assertTrue(any("dropped element c" in e for e in ctx.exception.errors))

    def test_inferred_without_basis_fails(self):
        ir = make_valid_ir()
        ir["elements"]["b"] = {"bucket": "inferred"}
        with self.assertRaises(IRValidationError):
            validate_ir(ir, {"a", "b", "c"})

    def test_observed_with_judgement_basis_fails(self):
        # Inference laundered as fact at the schema level: observed citing proximity.
        ir = make_valid_ir()
        ir["elements"]["a"] = {"bucket": "observed", "basis": "proximity"}
        with self.assertRaises(IRValidationError):
            validate_ir(ir, {"a", "b", "c"})

    def test_dropped_without_reason_fails(self):
        ir = make_valid_ir()
        ir["elements"]["c"] = {"bucket": "dropped"}
        with self.assertRaises(IRValidationError):
            validate_ir(ir, {"a", "b", "c"})

    def test_legend_declared_requires_legend_ids(self):
        ir = make_valid_ir()
        ir["colourRole"] = "legend-declared"
        with self.assertRaises(IRValidationError):
            validate_ir(ir, {"a", "b", "c"})
        ir["legendElementIds"] = ["a"]
        self.assertTrue(validate_ir(ir, {"a", "b", "c"}))

    def test_reading_order_unknown_region_fails(self):
        ir = make_valid_ir()
        ir["readingOrder"]["regions"] = ["r1", "r-missing"]
        with self.assertRaises(IRValidationError):
            validate_ir(ir, {"a", "b", "c"})

    def test_all_violations_reported_not_just_first(self):
        ir = make_valid_ir()
        ir["elements"]["b"] = {"bucket": "inferred"}
        ir["elements"]["c"] = {"bucket": "dropped"}
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, {"a", "b", "c"})
        self.assertGreaterEqual(len(ctx.exception.errors), 2)


class TestEquality(unittest.TestCase):
    def test_identical_irs_equal(self):
        self.assertTrue(ir_equal(make_valid_ir(), make_valid_ir()))

    def test_geometry_free_by_construction(self):
        # Different element ids and buckets, same content: still equal.
        # A regenerated board has fresh ids and better buckets; neither may
        # count against round-trip equality.
        a = make_valid_ir()
        b = make_valid_ir()
        b["elements"] = {
            "x1": {"bucket": "observed", "basis": "text"},
            "x2": {"bucket": "observed", "basis": "text"},
            "x3": {"bucket": "dropped", "reason": "n/a"},
        }
        for n, eid in zip(b["nodes"], ["x1", "x2"]):
            n["elementIds"] = [eid]
        b["nodes"][1]["bucket"] = "observed"
        b["nodes"][1]["basis"] = "text"
        b["edges"][0]["elementIds"] = ["x1"]
        b["regions"][0]["elementIds"] = ["x1", "x2"]
        self.assertTrue(ir_equal(a, b))

    def test_reversed_edge_not_equal(self):
        b = make_valid_ir()
        b["edges"][0]["from"], b["edges"][0]["to"] = b["edges"][0]["to"], b["edges"][0]["from"]
        self.assertFalse(ir_equal(make_valid_ir(), b))
        self.assertTrue(any(d.startswith("edges") for d in ir_diff(make_valid_ir(), b)))

    def test_missing_node_not_equal(self):
        b = make_valid_ir()
        b["nodes"].pop()
        self.assertFalse(ir_equal(make_valid_ir(), b))

    def test_different_archetype_not_equal(self):
        b = make_valid_ir()
        b["regions"][0]["archetype"] = "swimlanes"
        self.assertFalse(ir_equal(make_valid_ir(), b))


if __name__ == "__main__":
    unittest.main()
