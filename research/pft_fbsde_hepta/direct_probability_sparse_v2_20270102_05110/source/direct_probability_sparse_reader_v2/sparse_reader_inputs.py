"""Independent closed-schema task, source dataset and complete vocabulary parsing."""
from .sparse_reader_codec import (DIGEST, IDENTIFIER, base64_token, decode,
                                  digest, integer, keys, rational, small, text, vector)

FAMILY = "fixed-encoder-rbf-sparse-probability-neumann-v2"
PROFILE = "exact-rational-neumann-vocabulary-scaled-grid-v2"
REPRESENTATION = "canonical-derived-rational-log-mass-heat-t0-sparse-support-v2"
GROUP_ORDER = "first-positive-occurrence-exact-rational-v1"
TASK_KEYS = ("schema", "kind", "family", "numeric_profile", "operation_id",
             "dataset_sha256", "encoder_sha256", "vocabulary_manifest_sha256",
             "state_dim", "vocabulary_size", "delta", "epsilon", "physics",
             "solver_plan", "limits")
PLAN_KEYS = ("tau", "t", "k", "exp_bits", "gate_bits", "readout_scale_bits",
             "neumann_order", "log_terms")


def dyadic(q, b, field):
    b.start("codec_dyadic_check")
    d = q.denominator
    result = d > 0 and (d & (d - 1)) == 0
    b.finish("codec_dyadic_check", d.bit_length())
    b.require(result, "reader_dyadic", field, "power-of-two denominator")
    return q


def positive(value, bits, b, field):
    q = rational(value, bits, b, field)
    b.require(q.numerator > 0, "reader_positive_rational", field, "strict positivity")
    return q


def physics(value, bits, b):
    keys(value, ("ell", "sigma", "T", "nu"), b, "physics")
    return {name: positive(value[name], bits, b, "physics." + name) for name in value}


def plan(value, bits, b):
    keys(value, PLAN_KEYS, b, "solver_plan")
    out = {name: dyadic(positive(value[name], bits, b, name), b, name)
           for name in ("tau", "t")}
    ranges = {"k": (0, 256), "exp_bits": (1, 128), "gate_bits": (1, 128),
              "readout_scale_bits": (1, 53), "neumann_order": (0, 128),
              "log_terms": (32, 32)}
    for name, bounds in ranges.items():
        out[name] = small(value[name], *bounds, b, "solver_plan." + name)
    return out


def _task(raw, b):
    value = keys(decode(raw, 65536, b, "task"), TASK_KEYS, b, "task")
    required = {"schema": "hepta.direct-probability-field.sparse-task.v2",
                "kind": "FieldSolve", "family": FAMILY, "numeric_profile": PROFILE}
    for name, expected in required.items():
        b.require(value[name] == expected, "reader_task_identity", name, expected)
    text(value["operation_id"], IDENTIFIER, b, "operation_id")
    for name in ("dataset_sha256", "encoder_sha256", "vocabulary_manifest_sha256"):
        text(value[name], DIGEST, b, name)
    d = small(value["state_dim"], 1, 8, b, "state_dim")
    v = small(value["vocabulary_size"], 2, 50304, b, "vocabulary_size")
    limits = keys(value["limits"], ("input_bits", "temporary_bits", "work_units",
                                  "document_bytes"), b, "limits")
    bounds = {"input_bits": (8, 256), "temporary_bits": (512, 65536),
              "work_units": (1, 20000000), "document_bytes": (1024, 262144)}
    limits = {k: small(limits[k], *bounds[k], b, "limits." + k) for k in bounds}
    bits = limits["input_bits"]
    delta = dyadic(positive(value["delta"], bits, b, "delta"), b, "delta")
    epsilon = positive(value["epsilon"], bits, b, "epsilon")
    return {"wire": value, "sha256": digest(raw, b, "task"), "d": d, "V": v,
            "limits": limits, "delta": delta, "epsilon": epsilon,
            "physics": physics(value["physics"], bits, b),
            "plan": plan(value["solver_plan"], bits, b)}


def _dataset(raw, task, b):
    names = ("schema", "encoder_sha256", "vocabulary_manifest_sha256",
             "state_dim", "vocabulary_size", "examples")
    value = keys(decode(raw, task["limits"]["document_bytes"], b, "dataset"),
                 names, b, "dataset")
    b.require(value["schema"] == "hepta.direct-probability-field.sparse-dataset.v2",
              "reader_dataset_schema", "dataset", "sparse v2")
    sha = digest(raw, b, "dataset")
    b.require(sha == task["wire"]["dataset_sha256"], "reader_dataset_binding",
              "dataset", "actual original bytes must match task")
    for name in ("encoder_sha256", "vocabulary_manifest_sha256"):
        text(value[name], DIGEST, b, "dataset." + name)
        b.require(value[name] == task["wire"][name], "reader_dataset_binding",
                  name, "same declared source identity")
    b.require(small(value["state_dim"], 1, 8, b, "dataset.state_dim") == task["d"]
              and small(value["vocabulary_size"], 2, 50304, b,
                        "dataset.vocabulary_size") == task["V"],
              "reader_dataset_shape", "dataset", "task dimensions")
    rows = value["examples"]
    b.require(type(rows) is list and 1 <= len(rows) <= 128,
              "reader_raw_rows", "examples", "1..128 raw rows")
    result, seen = [], set()
    bits = task["limits"]["input_bits"]
    for i, row in enumerate(rows):
        name = "examples[" + str(i) + "]"
        keys(row, ("id", "x", "label", "weight"), b, name)
        identifier = text(row["id"], IDENTIFIER, b, name + ".id")
        b.require(identifier not in seen, "reader_duplicate_id", name, "unique raw ID")
        seen.add(identifier)
        state = vector(row["x"], task["d"],
                       lambda x, f: rational(x, bits, b, f), b, name + ".x")
        label = small(row["label"], 0, task["V"] - 1, b, name + ".label")
        weight = integer(row["weight"], bits, b, name + ".weight", True)
        result.append((identifier, state, label, weight))
    return tuple(result), sha


def _vocabulary(raw, task, b):
    names = ("schema", "encoder_sha256", "vocabulary_size", "entries")
    value = keys(decode(raw, 4194304, b, "vocabulary"), names, b, "vocabulary")
    b.require(value["schema"] == "hepta.direct-probability-field.vocabulary.v2",
              "reader_vocabulary_schema", "vocabulary", "v2 complete mapping")
    sha = digest(raw, b, "vocabulary")
    b.require(sha == task["wire"]["vocabulary_manifest_sha256"],
              "reader_vocabulary_binding", "vocabulary", "actual complete bytes")
    text(value["encoder_sha256"], DIGEST, b, "vocabulary.encoder_sha256")
    b.require(value["encoder_sha256"] == task["wire"]["encoder_sha256"],
              "reader_vocabulary_binding", "encoder", "same declared identity")
    v = small(value["vocabulary_size"], 2, 50304, b, "vocabulary.vocabulary_size")
    b.require(v == task["V"], "reader_vocabulary_shape", "V", "task V")
    entries = value["entries"]
    b.require(type(entries) is list and len(entries) == v,
              "reader_vocabulary_coverage", "entries", "every ID in 0..V-1")
    decoded_bytes = 0
    for i, entry in enumerate(entries):
        name = "vocabulary.entries[" + str(i) + "]"
        keys(entry, ("id", "token_bytes_base64", "role"), b, name)
        b.require(small(entry["id"], 0, v - 1, b, name + ".id") == i,
                  "reader_vocabulary_order", name, "exact increasing full IDs")
        b.require(type(entry["role"]) is str and entry["role"] in ("ordinary", "special"),
                  "reader_vocabulary_role", name, "ordinary or special")
        decoded_bytes = b.add(decoded_bytes,
                             base64_token(entry["token_bytes_base64"], b, name))
    return {"sha256": sha, "entries": v, "decoded_token_bytes": decoded_bytes,
            "original_bytes": len(raw), "token_mapping_bytes_verified": True,
            "tokenizer_behavior_authenticated": False}


def parse_inputs(task_bytes, dataset_bytes, vocabulary_bytes, codec, vocabulary_codec):
    task = _task(task_bytes, codec)
    rows, dataset_sha = _dataset(dataset_bytes, task, codec)
    vocabulary = _vocabulary(vocabulary_bytes, task, vocabulary_codec)
    return {"task": task, "rows": rows, "dataset_sha256": dataset_sha,
            "vocabulary": vocabulary, "encoder_semantics_authenticated": False}
