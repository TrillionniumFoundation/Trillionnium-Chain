"""Predeclared hand fixtures; never call producer/reader for expected values."""
import hashlib
import json
from .sparse_types import TASK_SCHEMA, DATA_SCHEMA, VOCAB_SCHEMA, CANDIDATE_SCHEMA, FAMILY, PROFILE
from .sparse_types import GROUP_ORDER, REPRESENTATION, QUERY_SCHEMA, QUERY_PROFILE


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def rational(numerator, denominator=1):
    return {"n": str(numerator), "d": str(denominator)}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def fixture(case):
    if case not in ("A", "B", "C", "D"):
        raise ValueError("unknown fixed fixture")
    vocabulary_size = 2 if case == "D" else 50304
    mapping = {"schema": VOCAB_SCHEMA, "encoder_sha256": "0" * 64,
               "vocabulary_size": vocabulary_size,
               "entries": [{"id": i, "token_bytes_base64": "AA==", "role": "ordinary"}
                           for i in range(vocabulary_size)]}
    vocabulary_bytes = canonical(mapping)
    rows = {"A": ((0, 42, 1), (9, 7, 0)),
            "B": ((0, 2, 3), (0, 50000, 1), (9, 7, 0)),
            "C": ((0, 2, 1), (1, 50000, 1)),
            "D": ((0, 0, 1), (0, 1, 1))}[case]
    data = {"schema": DATA_SCHEMA, "encoder_sha256": "0" * 64,
            "vocabulary_manifest_sha256": digest(vocabulary_bytes), "state_dim": 1,
            "vocabulary_size": vocabulary_size,
            "examples": [{"id": "row-" + str(i), "x": [rational(x)], "label": label,
                          "weight": str(weight)} for i, (x, label, weight) in enumerate(rows)]}
    dataset_bytes = canonical(data)
    task = {"schema": TASK_SCHEMA, "kind": "FieldSolve", "family": FAMILY,
            "numeric_profile": PROFILE, "operation_id": "sparse-hand-" + case,
            "dataset_sha256": digest(dataset_bytes), "encoder_sha256": "0" * 64,
            "vocabulary_manifest_sha256": digest(vocabulary_bytes), "state_dim": 1,
            "vocabulary_size": vocabulary_size,
            "delta": rational(1, 8 if case == "D" else 65536), "epsilon": rational(1, 2),
            "physics": {name: rational(1) for name in ("ell", "sigma", "T", "nu")},
            "solver_plan": {"tau": rational(1, 8),
                            "t": rational(1, 1024 if case == "D" else 67108864),
                            "k": 32 if case == "C" else 0, "exp_bits": 32, "gate_bits": 32,
                            "readout_scale_bits": 16 if case == "D" else 19,
                            "neumann_order": 17 if case == "C" else 0, "log_terms": 32},
            "limits": {"input_bits": 256, "temporary_bits": 65536,
                       "work_units": 2000000, "document_bytes": 65536}}
    return canonical(task), dataset_bytes, vocabulary_bytes


def hand_candidate(case):
    """Constants derived on paper; this helper imports no numerical solver."""
    task_bytes, dataset_bytes, vocabulary_bytes = fixture(case)
    task = json.loads(task_bytes)
    data = {
        "A": {"states": [[rational(0)]], "weights": ["1"], "map": [0, None], "labels": [42],
              "Qt": "206045184", "Cq": [["41906495"]], "c0": "3263",
              "QB": "26373783552", "z0": "417664", "Z": [["5364031360"]]},
        "B": {"states": [[rational(0)]], "weights": ["4"], "map": [0, 0, None], "labels": [2, 50000],
              "Qt": "412090368", "Cq": [["62864125", "20955391"]], "c0": "6526",
              "QB": "26373783552", "z0": "417664", "Z": [["4023304000", "1341145024"]]},
        "C": {"states": [[rational(0)], [rational(1)]], "weights": ["1", "1"], "map": [0, 1],
              "labels": [2, 50000], "Qt": "206045184",
              "Cq": [["41906495", "3263"], ["3263", "41906495"]], "c0": "3263",
              "QB": "26373783552", "z0": "417664",
              "Z": [["5364031360", "417664"], ["417664", "5364031360"]]},
        "D": {"states": [[rational(0)]], "weights": ["2"], "map": [0, 0], "labels": [0, 1],
              "Qt": "2", "Cq": [["1", "1"]], "c0": None,
              "QB": "131072", "z0": "22528", "Z": [["65536", "65536"]]},
    }[case]
    gate = [["4294967296", "0"], ["0", "4294967296"]] if case == "C" else [["4294967296"]]
    candidate = {"schema": CANDIDATE_SCHEMA, "family": FAMILY, "numeric_profile": PROFILE,
                 "task_sha256": digest(task_bytes), "dataset_sha256": digest(dataset_bytes),
                 "encoder_sha256": task["encoder_sha256"],
                 "vocabulary_manifest_sha256": digest(vocabulary_bytes),
                 "state_dim": 1, "vocabulary_size": task["vocabulary_size"],
                 "delta": task["delta"], "epsilon": task["epsilon"], "physics": task["physics"],
                 "solver_plan": task["solver_plan"], "group_order": GROUP_ORDER,
                 "states": data["states"], "group_weights": data["weights"],
                 "raw_to_group": data["map"], "scale": rational(32 if case == "C" else 1),
                 "separation_squared": rational(1) if case == "C" else None,
                 "active_label_ids": data["labels"],
                 "inactive_count": task["vocabulary_size"] - len(data["labels"]),
                 "target_denominator": data["Qt"], "active_target_numerators": data["Cq"],
                 "inactive_target_numerator": data["c0"], "gate_numerators": gate,
                 "readout_denominator": data["QB"], "inactive_readout_numerator": data["z0"],
                 "active_readout_numerators": data["Z"], "representation": REPRESENTATION}
    return task_bytes, dataset_bytes, vocabulary_bytes, canonical(candidate)


def query_bytes(context, numerator, denominator=1, kind="active_probabilities", token=None,
                exp_bits=32, gate_bits=32):
    return canonical({
        "schema": QUERY_SCHEMA, "numeric_profile": QUERY_PROFILE, "query_id": "sparse-fixed-query",
        "task_sha256": context.task_sha256, "dataset_sha256": context.dataset_sha256,
        "candidate_sha256": context.candidate_sha256, "encoder_sha256": context.encoder_sha256,
        "vocabulary_manifest_sha256": context.vocabulary_manifest_sha256,
        "t": rational(0), "x": [rational(numerator, denominator)],
        "request": {"kind": kind, "token_id": token},
        "precision": {"exp_bits": exp_bits, "gate_bits": gate_bits},
        "limits": {"input_bits": 256, "temporary_bits": 65536,
                   "work_units": 2000000, "document_bytes": 65536}})
