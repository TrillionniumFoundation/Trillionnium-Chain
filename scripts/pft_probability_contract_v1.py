"""New byte-bound probability task namespace. No old FieldTask contract is extended."""
from fractions import Fraction
import math
import sys

from pft_probability_types_v1 import (
    PROFILE, PROFILE_SHA256, BASE_SCHEMA, BASE_FAMILY, BASE_PROFILE, DATA_SCHEMA,
    PARTITION_SCHEMA, QUERY_SCHEMA, OUTPUTS, ValidatedProbabilityTask, canonical,
    decode, digest, fields, identifier, integer, matrix, rational, real, require, sha, vector,
)


def artifact(value):
    fields(value, {"schema", "family", "numeric_profile", "class_ids", "base_field"}, "ARTIFACT_FIELDS")
    require((value["schema"], value["family"], value["numeric_profile"]) ==
            (PROFILE["artifact_schema"], PROFILE["family"], PROFILE["producer_profile"]), "ARTIFACT_IDENTITY")
    base = value["base_field"]
    fields(base, {"schema", "family", "numeric_profile", "centers", "masses", "readout",
                  "ell2", "sigma", "nu", "T"}, "BASE_FIELDS")
    require((base["schema"], base["family"], base["numeric_profile"]) ==
            (BASE_SCHEMA, BASE_FAMILY, BASE_PROFILE), "BASE_IDENTITY")
    centers = matrix(base["centers"], max_rows=PROFILE["max_basis_count"],
                     max_columns=PROFILE["max_state_dimension"])
    k, d = len(centers), len(centers[0])
    readout = matrix(base["readout"], k, max_rows=k, max_columns=PROFILE["max_classes"])
    v = len(readout[0])
    require(all(x > 0 for row in readout for x in row), "POSITIVE_PROBABILITY_COEFFICIENT")
    for row in readout:
        residual = abs(sum((Fraction(x) for x in row), Fraction()) - 1)
        require(residual <= Fraction(str(PROFILE["simplex_absolute_tolerance"])), "SIMPLEX_RESIDUAL")
    classes = value["class_ids"]
    require(type(classes) is list and len(classes) == v, "CLASS_SHAPE")
    for item in classes:
        identifier(item, 64)
    require(len(set(classes)) == v, "DUPLICATE_CLASS")
    masses = vector(base["masses"], k, nonnegative=True)
    require(any(x > 0 for x in masses), "ZERO_MASS")
    scalars = {name: real(base[name]) for name in ("ell2", "sigma", "nu", "T")}
    require(min(scalars.values()) > 0, "BASE_POSITIVE_SCALAR")
    sigma2 = real(scalars["sigma"] * scalars["sigma"])
    require(sigma2 > 0 and real(sigma2 / scalars["nu"]) > 0, "BASE_SCALE")
    real(scalars["ell2"] + sigma2 * scalars["T"])
    normalized = dict(base, centers=centers, masses=masses, readout=readout, **scalars)
    return dict(value, class_ids=list(classes), base_field=normalized)


def same_basis(parent, candidate):
    before, after = artifact(parent), artifact(candidate)
    a, b = dict(before["base_field"]), dict(after["base_field"])
    a.pop("readout")
    b.pop("readout")
    require(canonical(a) == canonical(b) and before["class_ids"] == after["class_ids"],
            "FIXED_BASIS_OR_CLASS_CHANGED")
    require(len(before["base_field"]["readout"]) == len(after["base_field"]["readout"]),
            "READOUT_SHAPE_CHANGED")
    return before, after


def dataset(value, wrapper):
    fields(value, {"schema", "source_id", "class_ids", "rows"}, "DATASET_FIELDS")
    require(value["schema"] == DATA_SCHEMA, "DATASET_SCHEMA")
    identifier(value["source_id"])
    require(value["class_ids"] == wrapper["class_ids"], "DATASET_CLASS_ORDER")
    raw_rows = value["rows"]
    require(type(raw_rows) is list and 1 <= len(raw_rows) <= PROFILE["max_training_rows"],
            "TRAINING_ROWS_BUDGET", budget=True)
    d, v = len(wrapper["base_field"]["centers"][0]), len(wrapper["class_ids"])
    rows, index, hashes = [], {}, {}
    for row in raw_rows:
        fields(row, {"sample_id", "x", "label", "weight"}, "ROW_FIELDS")
        sample = identifier(row["sample_id"])
        require(sample not in index, "DUPLICATE_SAMPLE")
        x = vector(row["x"], d)
        label = integer(row["label"], 0, v - 1, "LABEL_RANGE")
        weight = real(row["weight"])
        require(weight >= 0, "NEGATIVE_WEIGHT")
        normalized = dict(row, x=x, label=label, weight=weight)
        rows.append(normalized)
        index[sample], hashes[sample] = normalized, sha(canonical(row))
    try:
        real(math.fsum(row["weight"] for row in rows))
    except (OverflowError, ValueError) as error:
        raise ValueError("RAW_WEIGHT_TOTAL_NOT_REPRESENTABLE") from error
    return rows, index, hashes


def partition(value, row_by_id, row_hashes):
    fields(value, {"schema", "ordered_shards"}, "PARTITION_FIELDS")
    require(value["schema"] == PARTITION_SCHEMA, "PARTITION_SCHEMA")
    raw = value["ordered_shards"]
    require(type(raw) is list and 1 <= len(raw) <= PROFILE["max_shards"], "SHARD_BUDGET", budget=True)
    shards, shard_ids, covered = [], set(), set()
    for item in raw:
        fields(item, {"shard_id", "ordered_sample_ids"}, "SHARD_FIELDS")
        shard_id = identifier(item["shard_id"])
        require(shard_id not in shard_ids, "DUPLICATE_SHARD")
        shard_ids.add(shard_id)
        ids = item["ordered_sample_ids"]
        require(type(ids) is list and 1 <= len(ids) <= len(row_by_id), "SHARD_ROW_SHAPE")
        for sample in ids:
            identifier(sample)
            require(sample in row_by_id, "EXTRA_PARTITION_SAMPLE")
            require(sample not in covered, "REPEATED_PARTITION_SAMPLE")
            covered.add(sample)
        shards.append(dict(item, ordered_sample_ids=list(ids),
                           ordered_row_contents_sha256=sha(canonical([row_hashes[sample] for sample in ids]))))
    require(covered == set(row_by_id), "MISSING_PARTITION_SAMPLE")
    return shards


def query(value, wrapper):
    fields(value, {"schema", "t", "x"}, "QUERY_FIELDS")
    require(value["schema"] == QUERY_SCHEMA, "QUERY_SCHEMA")
    t = real(value["t"])
    require(0 <= t <= wrapper["base_field"]["T"], "QUERY_TIME")
    x = matrix(value["x"], columns=len(wrapper["base_field"]["centers"][0]),
               max_rows=PROFILE["max_query_rows"], max_columns=PROFILE["max_state_dimension"])
    return dict(value, t=t, x=x)


def _validate(manifest_raw, expected_manifest_sha256, payloads):
    require((sys.float_info.radix, sys.float_info.mant_dig, sys.float_info.max_exp, sys.float_info.min_exp)
            == (2, 53, 1024, -1021), "IEEE_BINARY64_RUNTIME_REQUIRED")
    require(type(manifest_raw) is bytes and 0 < len(manifest_raw) <= PROFILE["max_manifest_bytes"],
            "MANIFEST_BYTE_BUDGET", budget=True)
    require(sha(manifest_raw) == digest(expected_manifest_sha256), "MANIFEST_PIN")
    manifest = decode(manifest_raw, PROFILE["max_manifest_bytes"])
    fields(manifest, {"schema", "profile_sha256", "task_id", "task_kind", "family", "numeric_profile",
        "reader_profile", "base_code_sha256", "probability_code_sha256", "class_ids_sha256",
        "input_semantics", "terminal_semantics", "output_semantics", "objective", "domain",
        "retention", "required_floor", "acceptance_policy", "bindings", "budget"}, "MANIFEST_FIELDS")
    require(manifest["schema"] == PROFILE["manifest_schema"], "MANIFEST_SCHEMA")
    require(manifest["profile_sha256"] == PROFILE_SHA256
            and sha(canonical(PROFILE)) == PROFILE_SHA256, "FROZEN_PROFILE")
    digest(manifest["task_id"])
    kind = manifest["task_kind"]
    require(type(kind) is str and kind in ("FieldUpdate", "FieldEvaluate"), "TASK_KIND")
    for name, expected in (("family", PROFILE["family"]), ("numeric_profile", PROFILE["producer_profile"]),
            ("reader_profile", PROFILE["reader_profile"]), ("base_code_sha256", PROFILE["base_code_sha256"]),
            ("probability_code_sha256", PROFILE["probability_code_sha256"]),
            ("input_semantics", PROFILE["input_semantics"]), ("terminal_semantics", PROFILE["terminal_semantics"]),
            ("acceptance_policy", PROFILE["acceptance_policy"])):
        require(manifest[name] == expected, "CONTRACT_DISCRIMINANT", {"field": name})
    require(type(manifest["output_semantics"]) is str and manifest["output_semantics"] in OUTPUTS, "OUTPUT_SEMANTICS")
    expected_objective = PROFILE["update_objective" if kind == "FieldUpdate" else "evaluate_objective"]
    require(manifest["objective"] == expected_objective, "OBJECTIVE")
    names = {"parent", "dataset", "partition", "query"} if kind == "FieldUpdate" else {"field", "query"}
    fields(manifest["bindings"], names, "BINDING_NAMES")
    fields(payloads, names, "PAYLOAD_NAMES")
    parsed, total_bytes = {}, 0
    for name in sorted(names):
        raw = payloads[name]
        require(type(raw) is bytes and 0 < len(raw) <= PROFILE["max_payload_bytes"],
                "PAYLOAD_BYTE_BUDGET", budget=True)
        require(sha(raw) == digest(manifest["bindings"][name]), "PAYLOAD_PIN", {"payload": name})
        parsed[name] = decode(raw)
        total_bytes += len(raw)
    require(total_bytes <= PROFILE["max_total_payload_bytes"], "TOTAL_PAYLOAD_BUDGET", budget=True)
    wrapper = artifact(parsed["parent" if kind == "FieldUpdate" else "field"])
    require(sha(canonical(wrapper["class_ids"])) == digest(manifest["class_ids_sha256"]), "CLASS_BINDING")
    base = wrapper["base_field"]
    k, d, v = len(base["centers"]), len(base["centers"][0]), len(base["readout"][0])
    fields(manifest["domain"], {"state_dimension", "output_dimension", "time_interval", "fit_time"}, "DOMAIN_FIELDS")
    require(integer(manifest["domain"]["state_dimension"], 1, 32) == d
            and integer(manifest["domain"]["output_dimension"], 1, 32) == v, "DOMAIN_DIMENSIONS")
    interval = vector(manifest["domain"]["time_interval"], 2)
    require(interval == [0.0, base["T"]] and real(manifest["domain"]["fit_time"]) == 0, "DOMAIN_TIME")
    q = query(parsed["query"], wrapper)
    rows, by_id, row_hashes, shards = [], {}, {}, []
    if kind == "FieldUpdate":
        c = real(manifest["retention"])
        require(0 < c < 1, "RETENTION")
        floor = rational(manifest["required_floor"])
        require(0 <= floor <= 1, "REQUIRED_FLOOR")
        rows, by_id, row_hashes = dataset(parsed["dataset"], wrapper)
        shards = partition(parsed["partition"], by_id, row_hashes)
    else:
        require(manifest["retention"] is None and manifest["required_floor"] is None, "EVALUATE_UPDATE_FIELDS")
    n, nq, ns = len(rows), len(q["x"]), len(shards)
    parameters = k * (d + v + 1)
    # Both producer output semantics execute probability_outputs, which computes Z.
    query_work = nq * (3*k*d + k*v*d + d*d + v*d + k*(d+v))
    work = n*k*(d + 6) + ns*k*v + k*v + query_work
    require(max(n*k, n*d, nq*v*d, k*v, nq*k*d) <= PROFILE["max_array_elements"],
            "ARRAY_BUDGET", budget=True)
    require(n*k*d <= PROFILE["max_work_terms"] and query_work <= PROFILE["max_work_terms"],
            "PRODUCER_ALLOCATION_WORK_BUDGET", budget=True)
    producer_bytes = 131072 + (ns+1)*k*v*32 + parameters*32 + nq*v*(d+1)*32 + n*256
    reader_bytes = 131072 + (ns+1)*k*v*128 + n*(k*32+256) + nq*v*(d+1)*32 + k*512 + k*v*32
    budget = manifest["budget"]
    fields(budget, {"max_rows", "max_parameters", "max_work_terms", "max_result_bytes",
                    "max_reference_checkpoints"}, "BUDGET_FIELDS")
    for name, cap in (("max_rows", 256), ("max_parameters", PROFILE["max_parameters"]),
            ("max_work_terms", PROFILE["max_work_terms"]), ("max_result_bytes", PROFILE["max_result_bytes"]),
            ("max_reference_checkpoints", PROFILE["max_reference_checkpoints"])):
        integer(budget[name], 1, cap)
    require(max(n, nq) <= budget["max_rows"] and parameters <= budget["max_parameters"]
            and work <= budget["max_work_terms"], "DECLARED_WORK_BUDGET", budget=True)
    require(max(producer_bytes, reader_bytes) <= budget["max_result_bytes"], "EVIDENCE_BYTE_ADMISSION", budget=True)
    ctx = {"wrapper": wrapper, "base": base, "query": q, "rows": rows, "row_by_id": by_id,
           "row_hashes": row_hashes, "shards": shards, "k": k, "d": d, "v": v,
           "parent_internal_sha256": sha(canonical(base)), "work_terms": work,
           "estimated_producer_bytes": producer_bytes, "estimated_reader_bytes": reader_bytes}
    return manifest, parsed, ctx


def validate_task(manifest_raw, expected_manifest_sha256, payloads):
    _validate(manifest_raw, expected_manifest_sha256, payloads)
    return ValidatedProbabilityTask(manifest_raw, expected_manifest_sha256, tuple(sorted(payloads.items())))


def unpack(task):
    require(type(task) is ValidatedProbabilityTask, "VALIDATED_PROBABILITY_TASK_REQUIRED")
    require(type(task.payloads) is tuple and 2 <= len(task.payloads) <= 4
            and all(type(item) is tuple and len(item) == 2 for item in task.payloads),
            "IMMUTABLE_PAYLOAD_RECORD")
    payloads = dict(task.payloads)
    require(len(payloads) == len(task.payloads), "DUPLICATE_PAYLOAD_RECORD")
    return _validate(task.manifest_raw, task.expected_manifest_sha256, payloads)
