"""Fixed handwritten cases. No builder is called at preparation or import."""
import hashlib
import json

TEST_ORDER = (
    "test_01_single_state_and_three_class_tie",
    "test_02_separated_labels_and_signed_algebra",
    "test_03_exact_collision_and_zero_weight",
    "test_04_identity_schema_and_zero_total_refusals",
    "test_05_invalid_fixed_numerical_plans",
    "test_06_budget_and_late_serialization_refusals",
)


def raw(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def rat(numerator, denominator=1):
    return {"n": str(numerator), "d": str(denominator)}


def make_fixture(kind):
    if kind not in ("single", "two_hard", "collision", "three_tie"):
        raise ValueError("only predeclared handwritten fixtures")
    vocabulary = 3 if kind == "three_tie" else 2
    if kind == "single":
        entries = (("s0", 0, 0, 1),)
    elif kind == "two_hard":
        entries = (("h0", 0, 0, 1), ("h1", 1, 1, 1))
    elif kind == "collision":
        entries = (("c0", 0, 0, 3), ("c1", 0, 1, 1), ("c2", 1, 1, 1), ("z0", 9, 1, 0))
    else:
        entries = (("t0", 0, 0, 1), ("t1", 0, 1, 1))
    examples = [{"id": name, "x": [rat(x)], "label": label, "weight": str(weight)}
                for name, x, label, weight in entries]
    data = {"schema": "hepta.direct-probability-field.dataset.v1",
            "encoder_sha256": "1" * 64, "state_dim": 1,
            "vocabulary_size": vocabulary, "examples": examples}
    data_bytes = raw(data)
    constant = kind in ("single", "three_tie")
    task = {
        "schema": "hepta.direct-probability-field.solve-task.v1", "kind": "FieldSolve",
        "family": "fixed-encoder-rbf-probability-neumann-v1",
        "numeric_profile": "exact-rational-neumann-dyadic-v1",
        "operation_id": "direct-fixed-" + kind, "dataset_sha256": digest(data_bytes),
        "encoder_sha256": data["encoder_sha256"], "state_dim": 1, "vocabulary_size": vocabulary,
        "delta": rat(1, 8), "epsilon": rat(1, 2),
        "physics": {"ell": rat(1), "sigma": rat(1), "T": rat(1), "nu": rat(1)},
        "solver_plan": {"tau": rat(1, 8), "t": rat(1, 256), "k": 0 if constant else 32,
                        "exp_bits": 32, "gate_bits": 32, "readout_bits": 10,
                        "neumann_order": 0 if constant else 6},
        "limits": {"input_bits": 64, "temporary_bits": 8192,
                   "work_units": 2000000, "document_bytes": 65536},
    }
    return raw(task), data_bytes


def rebind_data(task_bytes, data):
    data_bytes = raw(data)
    task = json.loads(task_bytes)
    task["dataset_sha256"] = digest(data_bytes)
    return raw(task), data_bytes
