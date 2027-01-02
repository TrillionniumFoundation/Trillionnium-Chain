"""Validate the actual saved compressed matrix and all source bindings."""
from .sparse_reader_codec import (DIGEST, decode, digest, integer, keys, matrix,
                                  rational, small, text, vector)
from .sparse_reader_inputs import FAMILY, GROUP_ORDER, PROFILE, REPRESENTATION, physics, plan

CANDIDATE_KEYS = ("schema", "family", "numeric_profile", "task_sha256",
                  "dataset_sha256", "encoder_sha256", "vocabulary_manifest_sha256",
                  "state_dim", "vocabulary_size", "delta", "epsilon", "physics",
                  "solver_plan", "group_order", "states", "group_weights",
                  "raw_to_group", "scale", "separation_squared", "active_label_ids",
                  "inactive_count", "target_denominator", "active_target_numerators",
                  "inactive_target_numerator", "gate_numerators", "readout_denominator",
                  "inactive_readout_numerator", "active_readout_numerators", "representation")


def read_candidate(raw, parsed, rebuilt, codec, b):
    task = parsed["task"]
    value = keys(decode(raw, task["limits"]["document_bytes"], codec, "candidate"),
                 CANDIDATE_KEYS, codec, "candidate")
    constants = {"schema": "hepta.direct-probability-field.sparse-candidate.v2",
                 "family": FAMILY, "numeric_profile": PROFILE,
                 "group_order": GROUP_ORDER, "representation": REPRESENTATION}
    for name, expected in constants.items():
        codec.require(value[name] == expected, "reader_candidate_identity", name, expected)
    identities = {"task_sha256": task["sha256"], "dataset_sha256": parsed["dataset_sha256"],
                  "encoder_sha256": task["wire"]["encoder_sha256"],
                  "vocabulary_manifest_sha256": parsed["vocabulary"]["sha256"]}
    for name, expected in identities.items():
        text(value[name], DIGEST, codec, "candidate." + name)
        codec.require(value[name] == expected, "reader_candidate_binding", name,
                      "complete original bytes and declared encoder")
    for name, expected, low, high in (("state_dim", task["d"], 1, 8),
                                     ("vocabulary_size", task["V"], 2, 50304)):
        codec.require(small(value[name], low, high, codec, name) == expected,
                      "reader_candidate_shape", name, "same task dimensions")
    for name in ("delta", "epsilon"):
        q = rational(value[name], 8192, codec, "candidate." + name)
        codec.require(q == task[name], "reader_candidate_parameters", name, "same exact value")
    codec.require(physics(value["physics"], 8192, codec) == task["physics"],
                  "reader_candidate_parameters", "physics", "same physical family")
    codec.require(plan(value["solver_plan"], 8192, codec) == task["plan"],
                  "reader_candidate_parameters", "plan", "same finite fixed plan")
    n, c = len(rebuilt["states"]), len(rebuilt["labels"])
    parse_q = lambda x, f: rational(x, 8192, codec, f)
    parse_i = lambda x, f: integer(x, 8192, codec, f, True)
    states = matrix(value["states"], n, task["d"], parse_q, codec, "states")
    codec.require(states == rebuilt["states"], "reader_candidate_states", "states",
                  "first positive exact-state occurrence")
    weights = vector(value["group_weights"], n, parse_i, codec, "group_weights")
    codec.require(weights == rebuilt["weights"], "reader_candidate_counts", "group_weights",
                  "independent raw weight aggregation")
    mapping = vector(value["raw_to_group"], len(parsed["rows"]),
                     lambda x, f: None if x is None else small(x, 0, n-1, codec, f),
                     codec, "raw_to_group")
    codec.require(mapping == rebuilt["raw_to_group"], "reader_candidate_mapping",
                  "raw_to_group", "zero weights map to null")
    labels = vector(value["active_label_ids"], c,
                    lambda x, f: small(x, 0, task["V"]-1, codec, f),
                    codec, "active_label_ids")
    codec.require(labels == rebuilt["labels"], "reader_candidate_support", "active_label_ids",
                  "complete positive support in increasing full IDs")
    inactive = small(value["inactive_count"], 0, task["V"]-1, codec, "inactive_count")
    codec.require(inactive == rebuilt["inactive_count"], "reader_candidate_support",
                  "inactive_count", "full V minus active support")
    scale = parse_q(value["scale"], "scale")
    separation = None if value["separation_squared"] is None else parse_q(
        value["separation_squared"], "separation_squared")
    codec.require(scale == rebuilt["scale"] and separation == rebuilt["separation_squared"],
                  "reader_candidate_geometry", "scale/separation", "independent original states")
    qt = parse_i(value["target_denominator"], "target_denominator")
    cq = matrix(value["active_target_numerators"], n, c, parse_i, codec, "Cq")
    ci = None if value["inactive_target_numerator"] is None else parse_i(
        value["inactive_target_numerator"], "inactive_target_numerator")
    codec.require(qt == rebuilt["Qt"] and cq == rebuilt["Cq"] and
                  ci == rebuilt["inactive_target_numerator"],
                  "reader_candidate_targets", "Q_tau", "independent floor KKT and canonical LCM")
    qb = parse_i(value["readout_denominator"], "QB")
    z0 = parse_i(value["inactive_readout_numerator"], "z0")
    codec.require(qb == rebuilt["QB"] and z0 == rebuilt["z0"],
                  "reader_candidate_grid", "QB/z0", "V-scaled grid and exact beta")
    a = matrix(value["gate_numerators"], n, n, parse_i, codec, "A")
    z = matrix(value["active_readout_numerators"], n, c, parse_i, codec, "Z")
    qg, floor = rebuilt["Qg"], rebuilt["floor_numerator"]
    diagonal = []
    for i, row in enumerate(a):
        b.require(all(0 <= entry <= qg for entry in row) and b.total(row) == qg,
                  "reader_saved_gate_simplex", "A", "nonnegative exact common row sum")
        diagonal.append(b.compare(b.mul(6, b.sub(qg, row[i])), qg) <= 0)
    for row in z:
        b.require(all(floor <= entry <= qb for entry in row),
                  "reader_saved_floor", "Z", "actual stored active probabilities")
        b.require(b.add(b.total(row), b.mul(inactive, z0)) == qb,
                  "reader_saved_simplex", "Z", "active plus every inactive coordinate")
    b.require(floor <= z0 <= qb, "reader_saved_baseline", "z0", "valid grid baseline")
    return {"A": a, "Z": z, "QB": qb, "Qg": qg, "Qt": qt, "z0": z0,
            "candidate_sha256": digest(raw, codec, "candidate"),
            "candidate_bytes": len(raw), "neumann_contraction_observed": all(diagonal)}
