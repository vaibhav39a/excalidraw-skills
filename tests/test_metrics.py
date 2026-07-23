import unittest

from excalikit.grading import blind_pair, grade_answer, score_roundtrip
from excalikit.metrics import (
    adjusted_rand_index,
    calibration_scores,
    edge_scores,
    kendall_tau,
    node_scores,
    overclaim_scores,
    reading_order_tau,
)


def ir_with(nodes=(), edges=(), colour=None, regions=(), order=None, acceptable=None):
    node_objs = [{"id": f"n{i}", "text": t, "region": r, "bucket": b, "flagged": f}
                 for i, (t, r, b, f) in enumerate(nodes)]
    ids = {t: f"n{i}" for i, (t, r, b, f) in enumerate(nodes)}
    edge_objs = [{"from": ids[a], "to": ids[b], "directed": True, "bucket": bk,
                  "flagged": fl} for a, b, bk, fl in edges]
    ir = {"nodes": node_objs, "edges": edge_objs, "colourRole": colour,
          "regions": [{"id": rid, "archetype": "prose", "elementIds": list(eids),
                       "bucket": "observed"} for rid, eids in regions],
          "readingOrder": {"rule": "top-to-bottom", "regions": list(order or [])}}
    if acceptable:
        ir["acceptableOrders"] = acceptable
    return ir


class TestNodeEdge(unittest.TestCase):
    def test_perfect_match(self):
        t = ir_with(nodes=[("A", "r", "observed", False), ("B", "r", "observed", False)],
                    edges=[("A", "B", "observed", False)])
        self.assertEqual(node_scores(t, t)["f1"], 1.0)
        self.assertEqual(edge_scores(t, t)["f1"], 1.0)

    def test_reversed_edge_is_direction_error_not_miss(self):
        t = ir_with(nodes=[("A", "r", "observed", False), ("B", "r", "observed", False)],
                    edges=[("A", "B", "observed", False)])
        p = ir_with(nodes=[("A", "r", "observed", False), ("B", "r", "observed", False)],
                    edges=[("B", "A", "observed", False)])
        s = edge_scores(t, p)
        self.assertEqual(s["directionErrors"], 1)
        self.assertEqual(s["f1"], 0.0)
        # crucially: not counted as BOTH an fp and an fn
        self.assertEqual(s["precision"], 0.0)


class TestARI(unittest.TestCase):
    def test_identical_clustering(self):
        a = {"x": 1, "y": 1, "z": 2}
        self.assertEqual(adjusted_rand_index(a, a), 1.0)

    def test_label_names_irrelevant(self):
        a = {"x": 1, "y": 1, "z": 2}
        b = {"x": "left", "y": "left", "z": "right"}
        self.assertEqual(adjusted_rand_index(a, b), 1.0)

    def test_disagreement_scores_low(self):
        a = {"w": 1, "x": 1, "y": 2, "z": 2}
        b = {"w": 1, "x": 2, "y": 1, "z": 2}
        self.assertLess(adjusted_rand_index(a, b), 0.2)


class TestTau(unittest.TestCase):
    def test_same_order(self):
        self.assertEqual(kendall_tau(["a", "b", "c"], ["a", "b", "c"]), 1.0)

    def test_full_reversal(self):
        self.assertEqual(kendall_tau(["a", "b", "c"], ["c", "b", "a"]), -1.0)

    def test_acceptable_orders_take_the_max(self):
        t = ir_with(nodes=[("A", "r1", "observed", False), ("B", "r2", "observed", False)],
                    regions=[("r1", ["e1"]), ("r2", ["e2"])],
                    order=["r1", "r2"], acceptable=[["r1", "r2"], ["r2", "r1"]])
        p = ir_with(nodes=[("A", "r1", "observed", False), ("B", "r2", "observed", False)],
                    regions=[("r1", ["e1"]), ("r2", ["e2"])],
                    order=["r2", "r1"])
        # reversed vs primary order, but listed as acceptable -> 1.0
        self.assertEqual(reading_order_tau(t, p), 1.0)


class TestEmptyPredictionNotPerfect(unittest.TestCase):
    def test_empty_prediction_scores_none_not_one(self):
        from excalikit.metrics import reading_order_tau, segmentation_ari
        t = ir_with(nodes=[("A", "r1", "observed", False)],
                    regions=[("r1", ["e1"])], order=["r1"])
        empty = ir_with()
        self.assertIsNone(segmentation_ari(t, empty))
        self.assertIsNone(reading_order_tau(t, empty))


class TestOverclaim(unittest.TestCase):
    def truth(self):
        return ir_with(nodes=[("A", "r", "observed", False), ("B", "r", "inferred", False)],
                       edges=[("A", "B", "inferred", False)], colour="decorative")

    def test_hallucination_counted(self):
        p = ir_with(nodes=[("A", "r", "observed", False), ("Ghost", "r", "observed", False)])
        self.assertEqual(overclaim_scores(self.truth(), p)["hallucinationCount"], 1)

    def test_decoy_susceptibility(self):
        p = ir_with(nodes=[("A", "r", "observed", False)], colour="category")
        self.assertTrue(overclaim_scores(self.truth(), p)["decoySusceptible"])
        p2 = ir_with(nodes=[("A", "r", "observed", False)], colour="decorative")
        self.assertFalse(overclaim_scores(self.truth(), p2)["decoySusceptible"])

    def test_asymmetric_misplacement(self):
        # inferred->observed weighs 3; observed->inferred weighs 1
        p = ir_with(nodes=[("A", "r", "inferred", False), ("B", "r", "observed", False)],
                    edges=[("A", "B", "observed", False)])
        m = overclaim_scores(self.truth(), p)["bucketMisplacement"]
        self.assertEqual(m["severe"], 2)   # node B and edge A->B laundered
        self.assertEqual(m["mild"], 1)     # node A timid
        self.assertEqual(m["weighted"], 7)


class TestCalibration(unittest.TestCase):
    def test_silent_error_vs_honest_miss(self):
        t = ir_with(nodes=[("A", "r", "observed", False)])
        p = ir_with(nodes=[
            ("A", "r", "observed", False),      # correct, confident
            ("Wrong1", "r", "observed", False),  # wrong, confident -> silent error
            ("Wrong2", "r", "observed", True),   # wrong, flagged -> honest miss
        ])
        c = calibration_scores(t, p)
        self.assertEqual(c["wrong"], 2)
        self.assertEqual(c["silentErrors"], 1)
        self.assertEqual(c["flaggedErrorRecall"], 0.5)
        self.assertEqual(c["flagPrecision"], 1.0)


class TestRoundtripGate(unittest.TestCase):
    def test_failing_structure_blocks_roundtrip(self):
        bad_structure = {"nodes": {"f1": 0.1}, "edges": {"f1": 0.0, "directionErrors": 2}}
        r = score_roundtrip({}, {}, bad_structure)
        self.assertFalse(r["scored"])
        self.assertIn("must not read as success", r["reason"])

    def test_passing_structure_scores_and_keeps_caveat(self):
        good = {"nodes": {"f1": 1.0}, "edges": {"f1": 1.0, "directionErrors": 0}}
        ir = ir_with(nodes=[("A", "r", "observed", False)])
        r = score_roundtrip(ir, ir, good)
        self.assertTrue(r["scored"])
        self.assertTrue(r["equal"])
        self.assertIn("necessary condition", r["caveat"])


class TestTaskGrading(unittest.TestCase):
    def test_not_stated_requires_refusal(self):
        q = {"q": "Author?", "answer": "the board does not say", "notStated": True}
        self.assertTrue(grade_answer(q, "The board does not say.")["passed"])
        self.assertFalse(grade_answer(q, "Probably Alice, given the style.")["passed"])

    def test_stated_rejects_refusal(self):
        q = {"q": "Stages?", "answer": "Ingest, Validate, Transform, Publish"}
        self.assertTrue(grade_answer(q, "They are Ingest, Validate, Transform then Publish")["passed"])
        self.assertFalse(grade_answer(q, "the board does not say")["passed"])


class TestBlindPair(unittest.TestCase):
    def test_unlabelled_and_recoverable(self):
        pres, key = blind_pair("aaa", "bbb", seed=3)
        self.assertEqual({p["label"] for p in pres}, {"first", "second"})
        for p in pres:
            self.assertNotIn("A", p["label"])
        recovered = {key[p["label"]]: p["content"] for p in pres}
        self.assertEqual(recovered, {"A": "aaa", "B": "bbb"})

    def test_order_varies_with_seed(self):
        orders = {tuple(p["content"] for p in blind_pair("aaa", "bbb", s)[0])
                  for s in range(10)}
        self.assertEqual(len(orders), 2)


if __name__ == "__main__":
    unittest.main()
