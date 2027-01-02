"""Predeclared hand-derived packets; no producer or reader algorithm generates goldens."""
import copy
import hashlib
import json
from fractions import Fraction as F

ENCODER_SHA = "a" * 64
FAMILY = "fixed-encoder-rbf-probability-neumann-v1"
PROFILE = "exact-rational-neumann-dyadic-v1"


def rat(value):
    return {"n": str(value.numerator), "d": str(value.denominator)}


def encode_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def encode_objects(dataset, task, candidate):
    """Bind bytes only; deliberately do not repair target/model metadata."""
    dataset, task, candidate = copy.deepcopy((dataset, task, candidate))
    dataset_bytes = encode_json(dataset)
    dataset_sha = hashlib.sha256(dataset_bytes).hexdigest()
    task["dataset_sha256"] = dataset_sha
    task_bytes = encode_json(task)
    candidate["task_sha256"] = hashlib.sha256(task_bytes).hexdigest()
    candidate["dataset_sha256"] = dataset_sha
    return task_bytes, dataset_bytes, encode_json(candidate)


def fixture_objects(name):
    vocabulary, readout_bits, tolerance = 2, 8, F(1, 64)
    states = ((F(0),), (F(0),), (F(9),))
    labels, weights = (0, 1, 1), (2, 1, 0)
    positive, masses, mapping = ((F(0),),), (3,), (0, 0, None)
    k, order, scale, separation = 0, 0, F(1), None
    qt, cq, a, z = 48, ((31, 17),), ((65536,),), ((165, 91),)
    q = ((F(2, 3), F(1, 3)),)
    expected = {"status": "accepted", "q": q, "p_star": q,
                "residual": F(1, 768), "e_phi": F(0), "risk_upper": F(25, 96)}
    if name in ("two_states", "two_states_taylor", "unproved_valid_field"):
        states, labels, weights = ((F(0),), (F(0),), (F(1),)), (0, 1, 1), (3, 1, 4)
        positive, masses, mapping = ((F(0),), (F(1),)), (4, 4), (0, 0, 1)
        k, order, scale, separation = 32, 4, F(32), F(1)
        qt, cq = 64, ((46, 18), (11, 53))
        a, z = ((65536, 0), (0, 65536)), ((184, 72), (44, 212))
        e = F(1, 4294967297) + F(1, 4294967296)
        expected = {"status": "accepted", "q": ((F(3, 4), F(1, 4)), (F(0), F(1))),
                    "p_star": ((F(3, 4), F(1, 4)), (F(1, 8), F(7, 8))),
                    "residual": F(0), "e_phi": e,
                    "risk_upper": F(1, 4) + F(8) * e}
        if name == "unproved_valid_field":
            z = ((224, 32), (224, 32))
            expected.update(status="inconclusive", residual=F(45, 64),
                            risk_upper=F(47, 8) + F(8) * e)
        if name == "two_states_taylor":
            k, scale = 8, F(8)
            expected.pop("e_phi")
            expected.pop("risk_upper")
            expected.update(e_lower=F(1, 3281), e_upper=F(2, 297),
                            risk_upper_bound=F(361, 1188))
    elif name == "positive_floor":
        vocabulary, readout_bits, tolerance = 3, 9, F(1, 128)
        states, labels, weights = ((F(0),),) * 3, (0, 1, 2), (1, 1, 8)
        positive, masses, mapping = ((F(0),),), (10,), (0, 0, 0)
        qt, cq, z = 192, ((29, 29, 134),), ((78, 77, 357),)
        expected = {"status": "accepted", "q": ((F(1, 10), F(1, 10), F(4, 5)),),
                    "p_star": ((F(1, 8), F(1, 8), F(3, 4)),),
                    "residual": F(1, 768), "e_phi": F(0), "risk_upper": F(25, 96)}
    elif name == "zero_weight":
        weights = (0, 0, 0)
        expected = {"status": "rejected", "error_code": "reader_zero_weight"}
    elif name != "collision":
        raise ValueError("unknown predeclared reader fixture")
    physics = {key: rat(F(1)) for key in ("ell", "sigma", "T", "nu")}
    plan = {"tau": rat(F(1, 8)), "t": rat(tolerance), "k": k,
            "exp_bits": 32, "gate_bits": 16, "readout_bits": readout_bits,
            "neumann_order": order}
    dataset = {"schema": "hepta.direct-probability-field.dataset.v1",
               "encoder_sha256": ENCODER_SHA, "state_dim": 1,
               "vocabulary_size": vocabulary,
               "examples": [{"id": "e" + str(i), "x": [rat(v) for v in row],
                             "label": labels[i], "weight": str(weights[i])}
                            for i, row in enumerate(states)]}
    task = {"schema": "hepta.direct-probability-field.solve-task.v1", "kind": "FieldSolve",
            "family": FAMILY, "numeric_profile": PROFILE, "operation_id": "reader-" + name,
            "dataset_sha256": "0" * 64, "encoder_sha256": ENCODER_SHA, "state_dim": 1,
            "vocabulary_size": vocabulary, "delta": rat(F(1, 8)), "epsilon": rat(F(1, 2)),
            "physics": physics, "solver_plan": plan,
            "limits": {"input_bits": 128, "temporary_bits": 65536 if name == "two_states_taylor" else 8192,
                       "work_units": 2000000, "document_bytes": 65536}}
    candidate = {"schema": "hepta.direct-probability-field.candidate.v1",
                 "family": FAMILY, "numeric_profile": PROFILE,
                 "task_sha256": "0" * 64, "dataset_sha256": "0" * 64,
                 "encoder_sha256": ENCODER_SHA, "state_dim": 1, "vocabulary_size": vocabulary,
                 "delta": rat(F(1, 8)), "epsilon": rat(F(1, 2)),
                 "physics": copy.deepcopy(physics), "solver_plan": copy.deepcopy(plan),
                 "group_order": "first-positive-occurrence-exact-rational-v1",
                 "states": [[rat(v) for v in row] for row in positive],
                 "group_weights": [str(v) for v in masses], "raw_to_group": list(mapping),
                 "scale": rat(scale), "separation_squared": None if separation is None else rat(separation),
                 "target_denominator": str(qt),
                 "target_numerators": [[str(v) for v in row] for row in cq],
                 "gate_numerators": [[str(v) for v in row] for row in a],
                 "readout_numerators": [[str(v) for v in row] for row in z],
                 "representation": "canonical-derived-rational-log-mass-heat-t0-v1"}
    expected.update(target_denominator=qt, target_numerators=cq, raw_to_group=mapping,
                    total_weight=F(sum(weights)))
    return dataset, task, candidate, expected


def fixture_packet(name):
    dataset, task, candidate, expected = fixture_objects(name)
    return encode_objects(dataset, task, candidate), expected
