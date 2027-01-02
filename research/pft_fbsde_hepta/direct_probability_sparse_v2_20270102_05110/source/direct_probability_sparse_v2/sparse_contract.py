"""Decode original task/data and separately account complete vocabulary bytes."""
from common_dyadic_heat_v1.heat_independent_budget import require_budget
from .sparse_types import (TASK_SCHEMA, DATA_SCHEMA, FAMILY, PROFILE, TASK_KEYS, PLAN_KEYS,
    MAX_RAW_ROWS, MAX_DIMENSION, MAX_VOCABULARY, MAX_INPUT_BITS,
    MAX_TASK_BYTES, MAX_DOCUMENT_BYTES, RawRow, Plan, Limits, ParsedInput)
from .sparse_codec import keys, small, rat, decimal, identifier, load_object
from .sparse_manifest import verify_vocabulary_bytes

def decode_inputs(task_bytes, dataset_bytes, vocabulary_bytes, budget, vocabulary_budget):
    b = require_budget(budget)
    obj, task_sha = load_object(task_bytes, MAX_TASK_BYTES, b, "task")
    keys(obj, TASK_KEYS, b, "task")
    b.require(obj["schema"] == TASK_SCHEMA and obj["kind"] == "FieldSolve" and
              obj["family"] == FAMILY and obj["numeric_profile"] == PROFILE,
              "sparse_task_family", "task", "registered direct field solve")
    identifier(obj["operation_id"], b, "operation_id")
    encoder = identifier(obj["encoder_sha256"], b, "encoder_sha256", True)
    data_binding = identifier(obj["dataset_sha256"], b, "dataset_sha256", True)
    vocabulary_binding = identifier(obj["vocabulary_manifest_sha256"], b,
                                    "vocabulary_manifest_sha256", True)
    dim = small(obj["state_dim"], 1, MAX_DIMENSION, b, "state_dim")
    vocabulary = small(obj["vocabulary_size"], 2, MAX_VOCABULARY, b, "vocabulary_size")
    lim = keys(obj["limits"], ("input_bits", "temporary_bits", "work_units", "document_bytes"), b, "limits")
    limits = Limits(small(lim["input_bits"], 8, MAX_INPUT_BITS, b, "input_bits"),
                    small(lim["temporary_bits"], 512, 65536, b, "temporary_bits"),
                    small(lim["work_units"], 1, 20000000, b, "work_units"),
                    small(lim["document_bytes"], 1024, MAX_DOCUMENT_BYTES, b, "document_bytes"))
    bits = limits.input_bits
    delta, epsilon = rat(obj["delta"], bits, b, "delta"), rat(obj["epsilon"], bits, b, "epsilon")
    b.require(delta.numerator > 0 and epsilon.numerator > 0,
              "sparse_positive_contract", "delta/epsilon", "strictly positive")
    physics = keys(obj["physics"], ("ell", "sigma", "T", "nu"), b, "physics")
    physical = tuple(rat(physics[name], bits, b, name) for name in ("ell", "sigma", "T", "nu"))
    b.require(all(value.numerator > 0 for value in physical),
              "sparse_physical_positive", "physics", "ell,sigma,T,nu>0")
    p = keys(obj["solver_plan"], PLAN_KEYS, b, "solver_plan")
    plan = Plan(rat(p["tau"], bits, b, "tau"), rat(p["t"], bits, b, "t"),
                small(p["k"], 0, 256, b, "k"), small(p["exp_bits"], 1, 128, b, "exp_bits"),
                small(p["gate_bits"], 1, 128, b, "gate_bits"),
                small(p["readout_scale_bits"], 1, 53, b, "readout_scale_bits"),
                small(p["neumann_order"], 0, 128, b, "neumann_order"),
                small(p["log_terms"], 32, 32, b, "log_terms"))
    data, data_sha = load_object(dataset_bytes, limits.document_bytes, b, "dataset")
    keys(data, ("schema", "encoder_sha256", "vocabulary_manifest_sha256", "state_dim", "vocabulary_size", "examples"), b, "dataset")
    b.require(data_sha == data_binding and data["schema"] == DATA_SCHEMA and
              data["encoder_sha256"] == encoder and data["vocabulary_manifest_sha256"] == vocabulary_binding and
              type(data["state_dim"]) is int and
              data["state_dim"] == dim and type(data["vocabulary_size"]) is int and
              data["vocabulary_size"] == vocabulary,
              "sparse_dataset_binding", "dataset", "actual bytes and fixed encoder/d/V")
    examples = data["examples"]
    b.require(type(examples) is list and 1 <= len(examples) <= MAX_RAW_ROWS,
              "sparse_dataset_rows", "examples", "fixed raw row cap")
    rows, seen, total_weight = [], set(), 0
    for i, item in enumerate(examples):
        keys(item, ("id", "x", "label", "weight"), b, "example." + str(i))
        name = identifier(item["id"], b, "example.id")
        b.require(name not in seen, "sparse_duplicate_id", "example.id", "unique raw row ID")
        seen.add(name)
        b.require(type(item["x"]) is list and len(item["x"]) == dim,
                  "sparse_state_shape", "x", "complete rational vector")
        state = tuple(rat(value, bits, b, "x." + str(i)) for value in item["x"])
        label = small(item["label"], 0, vocabulary - 1, b, "label")
        weight = decimal(item["weight"], bits, b, "weight", True)
        total_weight = b.add(total_weight, weight)
        rows.append(RawRow(name, state, label, weight))
    b.require(total_weight > 0, "sparse_zero_total_weight", "dataset", "mean objective undefined")
    vocabulary_report = verify_vocabulary_bytes(vocabulary_bytes, encoder, vocabulary,
                                                 vocabulary_binding, vocabulary_budget)
    request = ParsedInput(task_bytes, dataset_bytes, vocabulary_bytes, task_sha, data_sha,
                          vocabulary_binding, obj, tuple(rows), encoder, dim, vocabulary,
                          delta, epsilon, physical, plan, limits)
    return request, vocabulary_report


