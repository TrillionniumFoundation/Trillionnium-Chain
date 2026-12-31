#!/usr/bin/env python3
"""Strict compatible-Q24 projection and label-free prospective enrollment.

This exporter never changes an encoder, fits parameters, reads retained labels,
runs a worker, imports a result, or grants evaluation/adoption/settlement rights.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import struct

import dev_native_head_cluster_review as clusters
import dev_native_head_evaluation as native

SOURCE = "trnm-q24-retained-compatible-source-v1"
FEATURES = "trnm-q24-retained-feature-contract-v1"
PROJECTION = "trnm-q24-retained-compatible-projection-v1"
ENROLLMENT = "trnm-q24-retained-prospective-enrollment-v1"
PAIR = "trnm-hepta-cell-head-signed-dual-pair-replay-v1"
RECIPE = "owner-supplied-signed-q24-identity-features-v1"
ACTION_RULE = "argmax-lowest-unless-abstain-v1"
MAX_BYTES = 2_097_152
ARTIFACTS = ("parent.json", "candidate.json", "pair.json", "worker.json")
FLAGS = {key: False for key in (
    "training_lineage_verified", "source_permission_verified",
    "statistical_independence_established", "global_provenance_exposure_guard",
    "evaluation_permission_issued", "useful_work_authorized",
    "candidate_adoption_authorized", "final_use_authorized",
    "settlement_authorized", "production_activation")}
require = native.require


def wire(value):
    return native.canonical(value)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def retained_wire(value):
    # Preserve the existing producer struct/tuple order, including byte arrays.
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()


def decoded(raw, expected, schema):
    native.hex_pin(expected, "independently retained input")
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES
            and sha(raw) == expected, "Q24_INPUT_PIN_OR_BOUND")

    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "Q24_DUPLICATE_KEY")
            result[key] = value
        return result

    value = json.loads(raw, object_pairs_hook=unique)
    require(type(value) is dict and value.get("schema") == schema
            and wire(value) == raw, "Q24_CANONICAL_INPUT")
    return value


def identity_encoder(source_profile_digest, width):
    """Exact existing signed-dual identity ABI; no inverse or retag operation."""
    return sha(
        b"hepta.cell-head-dual-identity.feature-space.v1\0"
        b"cell-head-dual-signed-identity-q24-v1\0"
        + RECIPE.encode() + b"\0" + bytes.fromhex(source_profile_digest)
        + struct.pack("<Q", width))


def projected_head(head):
    # Only JSON representation changes. Every original Q24/head identity is kept.
    return dict(profile="cell-head-affine-q24-v1", cell_id=head["cell_id"],
                generation=head["generation"],
                encoder_digest=list(bytes.fromhex(head["encoder_digest"])),
                head_digest=list(bytes.fromhex(head["head_digest"])),
                input_width=head["input_width"], action_width=head["action_width"],
                weights_q24=list(head["weights_q24"]), bias_q24=list(head["bias_q24"]),
                abstain_threshold_q24=head["abstain_threshold_q24"])


def binding(head, artifact, source, action_ids):
    # Exact eleven-field tuple in hepta_cell_head_signed_dual.rs.
    return list(bytes.fromhex(sha(retained_wire([
        "cell-head-dual-owner-identity-feature-binding-v1", RECIPE,
        list(bytes.fromhex(artifact)), list(bytes.fromhex(source)),
        head["input_width"], action_ids, head["cell_id"], head["generation"],
        head["encoder_digest"], head["head_digest"], head["input_width"]]))))


def observation_id(row):
    return sha(wire(dict(schema=PROJECTION + "/observation",
                         source_event_sha256=row["source_event_sha256"],
                         outcome_receipt_sha256=row["outcome_receipt_sha256"],
                         feature_digest=row["feature_digest"])))


def prepare(source_raw, expected_source_sha256):
    source = decoded(source_raw, expected_source_sha256, SOURCE)
    native.fields(source, ("schema", "source_pair", "feature_contract",
                           "parent", "candidate", "rows"), "compatible source")
    native.fields(source["source_pair"], ("chain", "hepta"), "source pair")
    require(all(type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value)
                for value in source["source_pair"].values()), "Q24_SOURCE_PAIR")
    contract = source["feature_contract"]
    native.fields(contract, ("schema", "input_recipe", "input_width",
                             "action_rule", "semantic_pins"), "feature contract")
    require(contract["schema"] == FEATURES and contract["input_recipe"] == RECIPE
            and contract["action_rule"] == ACTION_RULE, "Q24_FEATURE_RULE")
    native.fields(contract["semantic_pins"], native.PINS, "semantic pins")
    for value in contract["semantic_pins"].values():
        native.hex_pin(value, "semantic pin")
        require(value != "0" * 64, "Q24_EMPTY_SEMANTIC_PIN")
    parent, candidate = source["parent"], source["candidate"]
    native.validate_head(parent)
    native.validate_head(candidate)
    for key in ("cell_id", "encoder_digest", "input_width", "action_width", "action_ids"):
        require(parent[key] == candidate[key], "Q24_PARENT_RELATION")
    require(parent["generation"] + 1 == candidate["generation"], "Q24_GENERATION")
    width, actions = parent["input_width"], parent["action_width"]
    require(type(contract["input_width"]) is int and contract["input_width"] == width,
            "Q24_FEATURE_WIDTH")
    require(parent["weights_q24"][actions * width:] == candidate["weights_q24"][actions * width:]
            and parent["bias_q24"][actions:] == candidate["bias_q24"][actions:]
            and parent["abstain_threshold_q24"] == candidate["abstain_threshold_q24"],
            "Q24_FROZEN_AUXILIARY")
    feature_pin = sha(wire(contract))
    require(parent["encoder_digest"] == identity_encoder(feature_pin, width),
            "Q24_ENCODER_NOT_COMPATIBLE")

    rows = source["rows"]
    require(type(rows) is list and 2 <= len(rows) <= 64, "Q24_ROWS")
    seen_tasks, seen_observations = set(), set()
    for row in rows:
        native.fields(row, ("partition", "task_id", "cluster_id", "source_event_sha256",
                            "outcome_receipt_sha256", "features_q24", "feature_digest"),
                      "label-free row")
        require(row["partition"] in ("future", "retention"), "Q24_PARTITION")
        native.stable_id(row["task_id"], "task")
        native.stable_id(row["cluster_id"], "cluster")
        for key in ("source_event_sha256", "outcome_receipt_sha256", "feature_digest"):
            native.hex_pin(row[key], key)
        native.vector(row["features_q24"], width, "features")
        require(native.feature_digest(row["features_q24"]) == row["feature_digest"],
                "Q24_FEATURE_DIGEST")
        identifier = observation_id(row)
        require(row["task_id"] not in seen_tasks and identifier not in seen_observations,
                "Q24_DUPLICATE_OBSERVATION")
        seen_tasks.add(row["task_id"])
        seen_observations.add(identifier)
    partitions = [row["partition"] for row in rows]
    require(set(partitions) == {"future", "retention"}
            and partitions == sorted(partitions), "Q24_PANEL_ORDER")
    components = clusters.input_components(rows, check_targets=False)

    heads = {arm: projected_head(source[arm]) for arm in ("parent", "candidate")}
    artifacts = {arm + ".json": retained_wire(head) for arm, head in heads.items()}
    artifact_pins = {name: sha(raw) for name, raw in artifacts.items()}
    pair = dict(profile=PAIR,
                parent_sha256=list(bytes.fromhex(artifact_pins["parent.json"])),
                candidate_sha256=list(bytes.fromhex(artifact_pins["candidate.json"])),
                source_profile_digest=list(bytes.fromhex(feature_pin)),
                parent_binding_digest=binding(heads["parent"], artifact_pins["parent.json"],
                                              feature_pin, parent["action_ids"]),
                candidate_binding_digest=binding(heads["candidate"], artifact_pins["candidate.json"],
                                                 feature_pin, parent["action_ids"]),
                candidate_ids=list(parent["action_ids"]),
                rows=[dict(request_id=row["task_id"], input_q24=list(row["features_q24"]))
                      for row in rows])
    artifacts["pair.json"] = retained_wire(pair)
    artifacts["worker.json"] = retained_wire(dict(
        profile="trnm-hepta-head-panel-input-v1",
        pair_contract_sha256=list(bytes.fromhex(sha(artifacts["pair.json"]))),
        panels=[dict(panel=partition, request_ids=[row["task_id"] for row in rows
                                                   if row["partition"] == partition])
                for partition in ("future", "retention")]))
    require(all(len(raw) <= 1_048_576 for raw in artifacts.values()), "Q24_NATIVE_INPUT_BOUND")
    projection = dict(schema=PROJECTION, source_sha256=expected_source_sha256,
                      source=copy.deepcopy(source), feature_contract_sha256=feature_pin,
                      artifacts_sha256={name: sha(raw) for name, raw in artifacts.items()},
                      action_rule=ACTION_RULE, components=components,
                      observation_ids=[observation_id(row) for row in rows],
                      same_q24_head_identity=True, new_training=False, **FLAGS)
    return projection, artifacts


def checked_projection(value):
    require(type(value) is dict and "source" in value and "source_sha256" in value,
            "Q24_PROJECTION_FIELDS")
    expected, artifacts = prepare(wire(value["source"]), value["source_sha256"])
    require(wire(value) == wire(expected), "Q24_PROJECTION_CHANGED")
    return expected, artifacts


def make_enrollment(spec, risk_namespace_sha256, projections):
    from dev_retained_panel_ledger import checked_spec
    checked_spec(spec)
    native.hex_pin(risk_namespace_sha256, "risk namespace")
    require(type(spec) is dict and type(spec.get("members")) is list
            and type(projections) is list and len(projections) == len(spec["members"])
            and 1 <= len(projections) <= 64, "Q24_ENROLLMENT_MEMBERS")
    members, rows, tasks, observations, roots = [], [], set(), set(), set()
    common = None
    for member, projection in zip(spec["members"], projections, strict=True):
        checked, _ = checked_projection(projection)
        root = member["root"]
        native.absolute(root)
        require(root not in roots, "Q24_DUPLICATE_ROOT")
        roots.add(root)
        pins = checked["artifacts_sha256"]
        geometry = (pins["parent.json"], pins["candidate.json"],
                    checked["feature_contract_sha256"], checked["action_rule"],
                    wire(checked["source"]["source_pair"]))
        require(common is None or common == geometry, "Q24_MIXED_CANDIDATES")
        common = geometry
        for row, identifier in zip(checked["source"]["rows"], checked["observation_ids"], strict=True):
            require(row["task_id"] not in tasks and identifier not in observations,
                    "Q24_REUSED_BATCH_OBSERVATION")
            tasks.add(row["task_id"])
            observations.add(identifier)
            rows.append(row)
        members.append(dict(root=root, projection=checked))
    # Cross-member links cannot conceal future/retention overlap either.
    components = clusters.input_components(rows, check_targets=False)
    return dict(schema=ENROLLMENT, risk_namespace_sha256=risk_namespace_sha256,
                spec=copy.deepcopy(spec), members=members, components=components, **FLAGS)


def checked_enrollment(raw, expected_sha256, spec, risk_namespace_sha256):
    value = decoded(raw, expected_sha256, ENROLLMENT)
    require(type(value.get("members")) is list
            and all(type(row) is dict and set(row) == {"root", "projection"}
                    for row in value["members"]), "Q24_ENROLLMENT_FIELDS")
    expected = make_enrollment(spec, risk_namespace_sha256,
                               [row["projection"] for row in value["members"]])
    require(wire(value) == wire(expected), "Q24_ENROLLMENT_CHANGED")
    return expected


def match_descriptor(descriptor, member):
    require(descriptor["root"] == member["root"], "Q24_MEMBER_ROOT_CHANGED")
    expected = member["projection"]["artifacts_sha256"]
    require(all(descriptor["source_sha256"].get("inputs/" + name) == expected[name]
                for name in ARTIFACTS), "Q24_RETAINED_INPUT_CHANGED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    prepare_cli = sub.add_parser("prepare")
    prepare_cli.add_argument("--source", type=Path, required=True)
    prepare_cli.add_argument("--source-sha256", required=True)
    prepare_cli.add_argument("--output", type=Path, required=True)
    bind_cli = sub.add_parser("bind")
    bind_cli.add_argument("--spec", type=Path, required=True)
    bind_cli.add_argument("--risk-namespace-sha256", required=True)
    bind_cli.add_argument("--projection", type=Path, action="append", required=True)
    bind_cli.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "prepare":
        projection, artifacts = prepare(native.owned.read_bytes(args.source, MAX_BYTES),
                                        args.source_sha256)
        output = Path(native.absolute(str(args.output)))
        require(output.parent.resolve(strict=True) == output.parent, "Q24_OUTPUT_PARENT")
        output.mkdir(mode=0o700)
        for name, raw in artifacts.items():
            native.write_raw_new(output / name, raw)
        native.write_raw_new(output / "PROJECTION.json", wire(projection))
        result = dict(schema=PROJECTION, projection_sha256=sha(wire(projection)), **FLAGS)
    else:
        import dev_retained_panel_ledger as join
        spec = join.strict_json(join.read(args.spec))
        join.checked_spec(spec)
        projections = [join.strict_json(join.read(path)) for path in args.projection]
        record = make_enrollment(spec, args.risk_namespace_sha256, projections)
        native.write_raw_new(args.output, wire(record))
        result = dict(schema=ENROLLMENT, enrollment_sha256=sha(wire(record)), **FLAGS)
    print(wire(result).decode(), flush=True)


if __name__ == "__main__":
    main()
