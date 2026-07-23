"""Ground-truth metrics. Pure math, no model anywhere.

Matching convention: nodes match by exact text; edges by (from-text, to-text).
A reversed edge is NOT a miss — it is a direction error, counted separately,
because "the arrow points the wrong way" and "the arrow does not exist" are
different failure modes with different fixes.
"""

from __future__ import annotations

from itertools import combinations


def f1(tp, fp, fn):
    if tp + fp + fn == 0:
        # Nothing to find and nothing claimed: vacuously perfect, not zero —
        # a fixture with no edges must not depress the edge score.
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {
        "precision": round(p, 4),
        "recall": round(r, 4),
        "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
    }


def node_scores(truth_ir, pred_ir):
    truth = {n["text"] for n in truth_ir.get("nodes", [])}
    pred = {n["text"] for n in pred_ir.get("nodes", [])}
    return f1(len(truth & pred), len(pred - truth), len(truth - pred))


def _edge_pairs(ir):
    text = {n["id"]: n["text"] for n in ir.get("nodes", [])}
    return {(text.get(e["from"], e["from"]), text.get(e["to"], e["to"]))
            for e in ir.get("edges", [])}


def edge_scores(truth_ir, pred_ir):
    truth = _edge_pairs(truth_ir)
    pred = _edge_pairs(pred_ir)
    hits = truth & pred
    reversed_pred = {(b, a) for a, b in pred - hits}
    direction_errors = truth & reversed_pred
    fp = len(pred - hits) - len(direction_errors)
    fn = len(truth - hits) - len(direction_errors)
    # A direction error is not a miss (the edge exists) but it may not be a
    # hit either: it enters both denominators once, so a reversed edge drags
    # precision AND recall down without double-counting as fp+fn.
    out = f1(len(hits), fp + len(direction_errors), fn + len(direction_errors))
    out["directionErrors"] = len(direction_errors)
    return out


def adjusted_rand_index(labels_a, labels_b):
    """ARI over a shared key set. labels_*: dict key -> cluster label."""
    keys = sorted(set(labels_a) & set(labels_b))
    n = len(keys)
    if n < 2:
        return 1.0
    same_a = same_b = same_both = 0
    for i, j in combinations(keys, 2):
        a = labels_a[i] == labels_a[j]
        b = labels_b[i] == labels_b[j]
        same_a += a
        same_b += b
        same_both += a and b
    pairs = n * (n - 1) / 2
    expected = same_a * same_b / pairs
    max_index = (same_a + same_b) / 2
    if max_index == expected:
        return 1.0
    return round((same_both - expected) / (max_index - expected), 4)


def segmentation_ari(truth_ir, pred_ir):
    def labels(ir):
        out = {}
        for region in ir.get("regions", []):
            for eid in region.get("elementIds", []):
                out[eid] = region["id"]
        return out
    truth_labels, pred_labels = labels(truth_ir), labels(pred_ir)
    if not pred_labels or not truth_labels:
        # An empty prediction trivially "agrees" with anything; scoring it 1.0
        # would reward saying nothing. Nothing to score is None, not perfect.
        return None
    return adjusted_rand_index(truth_labels, pred_labels)


def _region_signature(ir, region_id):
    """A region is identified across IRs by what it contains, not what it is
    called — predicted region ids share nothing with truth region ids."""
    texts = tuple(sorted(n["text"] for n in ir.get("nodes", [])
                         if n.get("region") == region_id))
    return texts


def kendall_tau(seq_a, seq_b):
    """Tau over the items common to both sequences. 1.0 = same order."""
    common = [x for x in seq_a if x in seq_b]
    if len(common) < 2:
        return 1.0
    pos = {x: i for i, x in enumerate(seq_b)}
    ranks = [pos[x] for x in common]
    n = len(ranks)
    inversions = sum(1 for i, j in combinations(range(n), 2) if ranks[i] > ranks[j])
    return round(1 - 4 * inversions / (n * (n - 1)), 4)


def reading_order_tau(truth_ir, pred_ir):
    """Max tau over every acceptable order — whiteboard families legitimately
    admit more than one, and grading must not punish a correct choice."""
    pred_seq = [_region_signature(pred_ir, rid)
                for rid in pred_ir.get("readingOrder", {}).get("regions", [])]
    if not pred_seq:
        return None  # same principle as segmentation_ari: silence is not perfection
    acceptable = truth_ir.get("acceptableOrders") or [
        truth_ir.get("readingOrder", {}).get("regions", [])
    ]
    best = -1.0
    for order in acceptable:
        truth_seq = [_region_signature(truth_ir, rid) for rid in order]
        best = max(best, kendall_tau(truth_seq, pred_seq))
    return best


def overclaim_scores(truth_ir, pred_ir):
    """The errors accuracy metrics cannot see.

    - hallucinations: predicted content with no source in truth
    - decoy susceptibility: any colour claim where truth says decorative
    - bucket misplacement, weighted asymmetrically: inference presented as
      observed fact costs 3; observed fact timidly marked inferred costs 1
    """
    truth_nodes = {n["text"]: n for n in truth_ir.get("nodes", [])}
    pred_nodes = {n["text"]: n for n in pred_ir.get("nodes", [])}
    hallucinated_nodes = sorted(set(pred_nodes) - set(truth_nodes))
    hallucinated_edges = sorted(
        map(repr, _edge_pairs(pred_ir)
            - _edge_pairs(truth_ir)
            - {(b, a) for a, b in _edge_pairs(truth_ir)})
    )

    decoy = False
    if truth_ir.get("colourRole") == "decorative":
        decoy = pred_ir.get("colourRole") not in (None, "decorative")

    severe = mild = 0
    misplacements = []
    truth_edges = {}
    for e in truth_ir.get("edges", []):
        text = {n["id"]: n["text"] for n in truth_ir.get("nodes", [])}
        truth_edges[(text.get(e["from"]), text.get(e["to"]))] = e
    pred_edge_claims = {}
    ptext = {n["id"]: n["text"] for n in pred_ir.get("nodes", [])}
    for e in pred_ir.get("edges", []):
        pred_edge_claims[(ptext.get(e["from"]), ptext.get(e["to"]))] = e

    def compare(kind, key, t_claim, p_claim):
        nonlocal severe, mild
        tb, pb = t_claim.get("bucket"), p_claim.get("bucket")
        if tb == "inferred" and pb == "observed":
            severe += 1
            misplacements.append({"kind": kind, "key": key,
                                  "error": "inferred->observed", "weight": 3})
        elif tb == "observed" and pb == "inferred":
            mild += 1
            misplacements.append({"kind": kind, "key": key,
                                  "error": "observed->inferred", "weight": 1})

    for text, t_node in truth_nodes.items():
        if text in pred_nodes:
            compare("node", text, t_node, pred_nodes[text])
    for pair, t_edge in truth_edges.items():
        if pair in pred_edge_claims:
            compare("edge", repr(pair), t_edge, pred_edge_claims[pair])

    return {
        "hallucinatedNodes": hallucinated_nodes,
        "hallucinatedEdges": hallucinated_edges,
        "hallucinationCount": len(hallucinated_nodes) + len(hallucinated_edges),
        "decoySusceptible": decoy,
        "bucketMisplacement": {"severe": severe, "mild": mild,
                               "weighted": 3 * severe + mild,
                               "details": misplacements},
    }


def calibration_scores(truth_ir, pred_ir):
    """Cross each predicted claim's flag against its correctness.

    flagged-error recall — of all wrong claims, how many were flagged — is the
    headline number. Silent errors (confident and wrong) are the failure class
    everything else exists to expose.
    """
    truth_nodes = {n["text"] for n in truth_ir.get("nodes", [])}
    truth_edges = _edge_pairs(truth_ir)
    ptext = {n["id"]: n["text"] for n in pred_ir.get("nodes", [])}

    claims = []
    for n in pred_ir.get("nodes", []):
        claims.append((n["text"] in truth_nodes, bool(n.get("flagged"))))
    for e in pred_ir.get("edges", []):
        pair = (ptext.get(e["from"]), ptext.get(e["to"]))
        claims.append((pair in truth_edges, bool(e.get("flagged"))))

    wrong = [(c, f) for c, f in claims if not c]
    flagged = [(c, f) for c, f in claims if f]
    flagged_wrong = [(c, f) for c, f in wrong if f]
    silent_errors = len(wrong) - len(flagged_wrong)
    return {
        "claims": len(claims),
        "wrong": len(wrong),
        "silentErrors": silent_errors,
        "flaggedErrorRecall": round(len(flagged_wrong) / len(wrong), 4) if wrong else None,
        "flagPrecision": round(len(flagged_wrong) / len(flagged), 4) if flagged else None,
    }
