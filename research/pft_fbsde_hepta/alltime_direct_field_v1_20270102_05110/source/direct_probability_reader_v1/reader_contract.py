"""Reader-owned closed wire decoder for the locked dense direct-field profile."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_reference_log_bounds import qmul
from heat_gate_origin_v1.origin_rational_exp import qcmp
from .reader_bytes import (
    decode_object, exact_keys, rational_value, rational_rows, decimal_integer,
    integer_rows, MAX_REQUEST_BYTES,
)

DATASET_SCHEMA = "hepta.direct-probability-field.dataset.v1"
TASK_SCHEMA = "hepta.direct-probability-field.solve-task.v1"
CANDIDATE_SCHEMA = "hepta.direct-probability-field.candidate.v1"
FAMILY = "fixed-encoder-rbf-probability-neumann-v1"
NUMERIC_PROFILE = "exact-rational-neumann-dyadic-v1"
REPRESENTATION = "canonical-derived-rational-log-mass-heat-t0-v1"
GROUP_ORDER = "first-positive-occurrence-exact-rational-v1"
DERIVED_BITS = 8192
TASK_KEYS = ("schema", "kind", "family", "numeric_profile", "operation_id",
             "dataset_sha256", "encoder_sha256", "state_dim", "vocabulary_size",
             "delta", "epsilon", "physics", "solver_plan", "limits")
CANDIDATE_KEYS = ("schema", "family", "numeric_profile", "task_sha256",
                  "dataset_sha256", "encoder_sha256", "state_dim", "vocabulary_size",
                  "delta", "epsilon", "physics", "solver_plan", "group_order",
                  "states", "group_weights", "raw_to_group", "scale",
                  "separation_squared", "target_denominator", "target_numerators",
                  "gate_numerators", "readout_numerators", "representation")


def _small(value, low, high, b, field):
    b.require(type(value) is int and low <= value <= high,
              "reader_small_integer", field, "closed integer range; bool refused")
    return value


def _identifier(value, b, field):
    allowed = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.:-"
    b.require(type(value) is str and 1 <= len(value) <= 64 and
              all(ch in allowed for ch in value),
              "reader_identifier", field, "1..64 declared ASCII identifier characters")
    return value


def _sha(value, b, field):
    b.require(type(value) is str and len(value) == 64 and
              all(ch in "0123456789abcdef" for ch in value),
              "reader_sha256", field, "64 lowercase hexadecimal characters")
    return value


def _dyadic(value, b, field):
    d = value.denominator
    previous = b.sub(d, 1)
    b.start("dyadic_denominator_mask", d.bit_length())
    mask = b.finish("dyadic_denominator_mask", d & previous)
    b.require(value.numerator > 0 and mask == 0,
              "reader_positive_dyadic", field, "strictly positive dyadic Fraction")
    return value


def _physics(obj, bits, b):
    exact_keys(obj, ("ell", "sigma", "T", "nu"), b, "physics")
    result = {key: rational_value(obj[key], bits, b, "physics." + key)
              for key in ("ell", "sigma", "T", "nu")}
    for key, value in result.items():
        b.require(value.numerator > 0, "reader_physics_positive", key, "strict positive")
    return result


def _plan(obj, bits, b):
    names = ("tau", "t", "k", "exp_bits", "gate_bits", "readout_bits", "neumann_order")
    exact_keys(obj, names, b, "solver_plan")
    result = {key: _dyadic(rational_value(obj[key], bits, b, "solver_plan." + key), b, key)
              for key in ("tau", "t")}
    ranges = {"k": (0, 256), "exp_bits": (1, 128), "gate_bits": (1, 128),
              "readout_bits": (1, 53), "neumann_order": (0, 128)}
    for key, (low, high) in ranges.items():
        result[key] = _small(obj[key], low, high, b, "solver_plan." + key)
    return result


def decode_task_bytes(raw, budget):
    b = budget
    obj, digest = decode_object(raw, MAX_REQUEST_BYTES, b, "task")
    exact_keys(obj, TASK_KEYS, b, "task")
    b.require(obj["schema"] == TASK_SCHEMA and obj["kind"] == "FieldSolve" and
              obj["family"] == FAMILY and obj["numeric_profile"] == NUMERIC_PROFILE,
              "reader_task_domain", "task", "locked dense v1 identities")
    limits_obj = obj["limits"]
    exact_keys(limits_obj, ("input_bits", "temporary_bits", "work_units", "document_bytes"),
               b, "limits")
    ranges = {"input_bits": (8, 256), "temporary_bits": (512, 65536),
              "work_units": (1, 20000000), "document_bytes": (1024, 262144)}
    limits = {key: _small(limits_obj[key], low, high, b, "limits." + key)
              for key, (low, high) in ranges.items()}
    bits = limits["input_bits"]
    vocabulary = _small(obj["vocabulary_size"], 2, 32, b, "vocabulary_size")
    dimension = _small(obj["state_dim"], 1, 8, b, "state_dim")
    delta = _dyadic(rational_value(obj["delta"], bits, b, "delta"), b, "delta")
    epsilon = rational_value(obj["epsilon"], bits, b, "epsilon")
    b.require(epsilon.numerator > 0 and
              qcmp(qmul(Fraction(vocabulary), delta, b), Fraction(1), b) < 0,
              "reader_task_probability_domain", "task", "epsilon>0 and V delta<1")
    plan = _plan(obj["solver_plan"], bits, b)
    b.require(qcmp(plan["tau"], Fraction(1, 2), b) <= 0,
              "reader_smoothing", "tau", "at most one half")
    return {"sha256": digest, "operation_id": _identifier(obj["operation_id"], b, "operation_id"),
            "dataset_sha256": _sha(obj["dataset_sha256"], b, "dataset_sha256"),
            "encoder_sha256": _sha(obj["encoder_sha256"], b, "encoder_sha256"),
            "dimension": dimension, "vocabulary": vocabulary, "delta": delta,
            "epsilon": epsilon, "physics": _physics(obj["physics"], bits, b),
            "plan": plan, "limits": limits}

def decode_dataset_bytes(raw, task, budget):
    b = budget
    obj, digest = decode_object(raw, task["limits"]["document_bytes"], b, "dataset")
    exact_keys(obj, ("schema", "encoder_sha256", "state_dim", "vocabulary_size", "examples"),
               b, "dataset")
    b.require(obj["schema"] == DATASET_SCHEMA and digest == task["dataset_sha256"],
              "reader_dataset_binding", "dataset", "actual original bytes bound to task")
    encoder = _sha(obj["encoder_sha256"], b, "dataset.encoder_sha256")
    dimension = _small(obj["state_dim"], 1, 8, b, "dataset.state_dim")
    vocabulary = _small(obj["vocabulary_size"], 2, 32, b, "dataset.vocabulary_size")
    b.require(encoder == task["encoder_sha256"] and dimension == task["dimension"] and
              vocabulary == task["vocabulary"], "reader_dataset_identity", "dataset",
              "encoder, dimension and full vocabulary match")
    examples = obj["examples"]
    b.require(type(examples) is list and 1 <= len(examples) <= 128,
              "reader_dataset_rows", "examples", "1..128 complete original rows")
    ids, states, labels, weights, integer_weights = [], [], [], [], []
    seen = set()
    bits = task["limits"]["input_bits"]
    for i, row in enumerate(examples):
        exact_keys(row, ("id", "x", "label", "weight"), b, "example." + str(i))
        example_id = _identifier(row["id"], b, "example.id")
        b.require(example_id not in seen, "reader_duplicate_example_id", example_id,
                  "IDs are unique across the complete dataset")
        seen.add(example_id)
        state = rational_rows([row["x"]], 1, dimension, bits, b, "example.x")[0]
        label = _small(row["label"], 0, vocabulary - 1, b, "example.label")
        weight = decimal_integer(row["weight"], bits, b, "example.weight", True)
        ids.append(example_id); states.append(state); labels.append(label)
        integer_weights.append(weight); weights.append(b.ratio(weight, 1))
    return {"sha256": digest, "ids": tuple(ids), "states": tuple(states),
            "labels": tuple(labels), "raw_weights": tuple(weights),
            "raw_integer_weights": tuple(integer_weights)}


def decode_candidate_bytes(raw, task, dataset, budget):
    b = budget
    obj, digest = decode_object(raw, task["limits"]["document_bytes"], b, "candidate")
    exact_keys(obj, CANDIDATE_KEYS, b, "candidate")
    b.require(obj["schema"] == CANDIDATE_SCHEMA and obj["family"] == FAMILY and
              obj["numeric_profile"] == NUMERIC_PROFILE and
              obj["group_order"] == GROUP_ORDER and obj["representation"] == REPRESENTATION,
              "reader_candidate_domain", "candidate", "locked actual saved representation")
    for key, expected in (("task_sha256", task["sha256"]),
                          ("dataset_sha256", dataset["sha256"]),
                          ("encoder_sha256", task["encoder_sha256"])):
        actual = _sha(obj[key], b, "candidate." + key)
        b.require(actual == expected, "reader_candidate_binding", key, "actual bytes identity")
    dimension = _small(obj["state_dim"], 1, 8, b, "candidate.state_dim")
    vocabulary = _small(obj["vocabulary_size"], 2, 32, b, "candidate.vocabulary_size")
    b.require(dimension == task["dimension"] and vocabulary == task["vocabulary"],
              "reader_candidate_shape_identity", "candidate", "same original state and class domain")
    bits = task["limits"]["input_bits"]
    delta = _dyadic(rational_value(obj["delta"], bits, b, "candidate.delta"), b, "delta")
    epsilon = rational_value(obj["epsilon"], bits, b, "candidate.epsilon")
    physics = _physics(obj["physics"], bits, b)
    plan = _plan(obj["solver_plan"], bits, b)
    b.require(delta == task["delta"] and epsilon == task["epsilon"] and
              physics == task["physics"] and plan == task["plan"],
              "reader_candidate_task_parameters", "candidate", "all task parameters match")
    states_obj = obj["states"]
    b.require(type(states_obj) is list and 1 <= len(states_obj) <= 16,
              "reader_candidate_state_count", "states", "1..16 declared distinct states")
    count = len(states_obj)
    states = rational_rows(states_obj, count, dimension, bits, b, "candidate.states")
    group_obj = obj["group_weights"]
    b.require(type(group_obj) is list and len(group_obj) == count,
              "reader_group_weight_shape", "group_weights", "one exact mass per state")
    group_weights = tuple(decimal_integer(value, DERIVED_BITS, b, "group_weight", True)
                          for value in group_obj)
    b.require(all(value > 0 for value in group_weights), "reader_group_weight_positive",
              "group_weights", "positive-state groups")
    mapping = obj["raw_to_group"]
    b.require(type(mapping) is list and len(mapping) == len(dataset["states"]),
              "reader_mapping_shape", "raw_to_group", "includes all zero-weight original rows")
    for value in mapping:
        b.require(value is None or (type(value) is int and 0 <= value < count),
                  "reader_mapping_index", "raw_to_group", "null or valid group index")
    scale = rational_value(obj["scale"], DERIVED_BITS, b, "candidate.scale")
    b.require(scale.numerator > 0, "reader_candidate_scale", "scale", "positive")
    if count == 1:
        b.require(obj["separation_squared"] is None,
                  "reader_constant_separation", "separation_squared", "null for one state")
        separation = None
    else:
        separation = rational_value(obj["separation_squared"], DERIVED_BITS, b,
                                    "candidate.separation_squared")
        b.require(separation.numerator > 0, "reader_candidate_separation",
                  "separation_squared", "positive for distinct states")
    denominator = decimal_integer(obj["target_denominator"], DERIVED_BITS, b, "Qt", True)
    b.require(denominator > 0, "reader_target_denominator", "Qt", "positive")
    target = integer_rows(obj["target_numerators"], count, vocabulary, DERIVED_BITS, b, "Cq")
    gates = integer_rows(obj["gate_numerators"], count, count, plan["gate_bits"] + 1, b, "A")
    readout = integer_rows(obj["readout_numerators"], count, vocabulary,
                           plan["readout_bits"] + 1, b, "Z")
    return {"sha256": digest, "states": states, "group_weights": group_weights,
            "raw_to_group": tuple(mapping), "scale": scale, "separation_squared": separation,
            "target_denominator": denominator, "target_numerators": target,
            "gate_numerators": gates, "readout_numerators": readout,
            "physics": physics, "plan": plan, "representation": REPRESENTATION}
