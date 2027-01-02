"""Predeclared rational reader fixtures; no producer calls or generated solver goldens."""
import base64
import hashlib
import json
from fractions import Fraction

FAMILY = "fixed-encoder-rbf-sparse-probability-neumann-v2"
PROFILE = "exact-rational-neumann-vocabulary-scaled-grid-v2"
ENCODER = "1" * 64


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rat(n, d=1):
    q = Fraction(n, d)
    return {"n": str(q.numerator), "d": str(q.denominator)}


def _vocabulary(v):
    entries = [{"id": i,
                "token_bytes_base64": base64.b64encode(("token-" + str(i)).encode("ascii")).decode("ascii"),
                "role": "special" if i == v-1 else "ordinary"} for i in range(v)]
    return {"schema": "hepta.direct-probability-field.vocabulary.v2",
            "encoder_sha256": ENCODER, "vocabulary_size": v, "entries": entries}


def fixture(name):
    if name == "one_active_zero_weight":
        v, delta, tau, tolerance = 8, rat(1, 32), rat(1, 16), rat(1, 512)
        k, order, exp_bits, gate_bits, p = 0, 0, 8, 8, 9
        raw = [("a", 0, 2, 2), ("b", 0, 2, 1), ("zero", 5, 7, 0)]
        states, weights, mapping, active = [[rat(0)]], ["3"], [0, 0, None], [2]
        qt, cq, ci, qb, z0, z = "512", [["379"]], "19", "4096", "152", [["3032"]]
        a, scale, separation = [["256"]], rat(1), None
    elif name == "full_support_signed":
        v, delta, tau, tolerance = 2, rat(1, 8), rat(1, 16), rat(1, 256)
        k, order, exp_bits, gate_bits, p = 0, 0, 8, 8, 10
        raw = [("class0", 0, 0, 2), ("class1", 0, 1, 1)]
        states, weights, mapping, active = [[rat(0)]], ["3"], [0, 0], [0, 1]
        qt, cq, ci = "32", [["21", "11"]], None
        qb, z0, z = "2048", "304", [["1344", "704"]]
        a, scale, separation = [["256"]], rat(1), None
    elif name in ("two_state_exact_target", "two_state_inconclusive"):
        v, delta, tau, tolerance = 2, rat(1, 8), rat(1, 8), rat(1, 256)
        k, order, exp_bits, gate_bits, p = 16, 6, 16, 24, 12
        raw = [("left", 0, 0, 1), ("right", 1, 1, 1)]
        states, weights, mapping, active = [[rat(0)], [rat(1)]], ["1", "1"], [0, 1], [0, 1]
        qt, cq, ci = "64", [["53", "11"], ["11", "53"]], None
        qb, z0 = "8192", "1408"
        z = [["6784", "1408"], ["1408", "6784"]]
        if name == "two_state_inconclusive":
            z = [["4096", "4096"], ["4096", "4096"]]
        a, scale, separation = [["16777216", "0"], ["0", "16777216"]], rat(16), rat(1)
    else:
        raise ValueError("unknown predeclared fixture")
    vocabulary = _vocabulary(v)
    vb = encode(vocabulary)
    examples = [{"id": identifier, "x": [rat(x)], "label": label, "weight": str(weight)}
                for identifier, x, label, weight in raw]
    dataset = {"schema": "hepta.direct-probability-field.sparse-dataset.v2",
               "encoder_sha256": ENCODER, "vocabulary_manifest_sha256": sha(vb),
               "state_dim": 1, "vocabulary_size": v, "examples": examples}
    db = encode(dataset)
    plan = {"tau": tau, "t": tolerance, "k": k, "exp_bits": exp_bits,
            "gate_bits": gate_bits, "readout_scale_bits": p,
            "neumann_order": order, "log_terms": 32}
    physics = {name: rat(1) for name in ("ell", "sigma", "T", "nu")}
    task = {"schema": "hepta.direct-probability-field.sparse-task.v2",
            "kind": "FieldSolve", "family": FAMILY, "numeric_profile": PROFILE,
            "operation_id": name, "dataset_sha256": sha(db), "encoder_sha256": ENCODER,
            "vocabulary_manifest_sha256": sha(vb), "state_dim": 1, "vocabulary_size": v,
            "delta": delta, "epsilon": rat(1, 2), "physics": physics, "solver_plan": plan,
            "limits": {"input_bits": 256, "temporary_bits": 65536,
                       "work_units": 20000000, "document_bytes": 262144}}
    tb = encode(task)
    candidate = {"schema": "hepta.direct-probability-field.sparse-candidate.v2",
                 "family": FAMILY, "numeric_profile": PROFILE, "task_sha256": sha(tb),
                 "dataset_sha256": sha(db), "encoder_sha256": ENCODER,
                 "vocabulary_manifest_sha256": sha(vb), "state_dim": 1, "vocabulary_size": v,
                 "delta": delta, "epsilon": rat(1, 2), "physics": physics, "solver_plan": plan,
                 "group_order": "first-positive-occurrence-exact-rational-v1",
                 "states": states, "group_weights": weights, "raw_to_group": mapping,
                 "scale": scale, "separation_squared": separation,
                 "active_label_ids": active, "inactive_count": v-len(active),
                 "target_denominator": qt, "active_target_numerators": cq,
                 "inactive_target_numerator": ci, "gate_numerators": a,
                 "readout_denominator": qb, "inactive_readout_numerator": z0,
                 "active_readout_numerators": z,
                 "representation": "canonical-derived-rational-log-mass-heat-t0-sparse-support-v2"}
    return tb, db, vb, encode(candidate)


def rebind(task, dataset, vocabulary, candidate):
    """Only rebuild byte identities after a declared malformed-fixture edit."""
    vb = encode(vocabulary)
    dataset["vocabulary_manifest_sha256"] = sha(vb)
    db = encode(dataset)
    task["dataset_sha256"] = sha(db)
    task["vocabulary_manifest_sha256"] = sha(vb)
    tb = encode(task)
    candidate["task_sha256"], candidate["dataset_sha256"] = sha(tb), sha(db)
    candidate["vocabulary_manifest_sha256"] = sha(vb)
    return tb, db, vb, encode(candidate)
