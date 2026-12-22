#!/usr/bin/env python3
"""Explicit current V49 Cargo authority for two inactive Worker declarations.

All 31 original manifest/lock inputs remain required. The entire V42 authority
and its five preceding generation extensions stay byte-frozen. Exactly two
Worker feature declarations are added; no package, lock, default feature or
resolved metadata edge may change. These source/metadata checks do not execute
or qualify the Worker decisions feature or any other native component.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import stat
import subprocess
import tomllib
import types

SCHEMA = "trnm.worker-decisions-producer-graph.v49"
BASE_COMMIT = "b77f9783e0b8c6dfbfda4770347f9082ff5f9f54"
BASE_DOCUMENT_IDENTITIES = "a83daae90381b5bee979ee18ec835911a72d91a4d62a8f72dec127dc630176f7"
BASE_LOCK = "994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87"
V33_ADMISSION_SHA256 = "5556a67a3f245558ed108dd9c8f38c823da1b8d6b44df67579b8bf8f8284fc9d"
WORKSPACE = "trillionnium/Cargo.toml"
LOCK = "trillionnium/Cargo.lock"
PACKAGE = "trnm-generation-prepare-boundary"
MEMBER = "crates/" + PACKAGE
BOUNDARY = "trillionnium/" + MEMBER + "/Cargo.toml"
M12 = "trillionnium/crates/trnm-service-settlement/Cargo.toml"
NODE = "trillionnium/crates/trnm-pon-node/Cargo.toml"
BULK = "hia-generation-checked-bulk-fold-native"
VERIFY = "hia-generation-verify-native"
DISPATCH = "hia-generation-dispatch-native"
PAYMENT = "hia-generation-payment-native"
FEATURE = "hia-generation-settlement-native"
V42_ADMISSION_SHA256 = "0580067ab340239309ea42b10cf0cb8433bdce6c7f79280c79223b532213396c"
WORKER = "trillionnium/crates/trnm-worker-agent/Cargo.toml"
WORKER_BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml"
WORKER_FEATURE_DELTAS = {
    WORKER: ("worker-decisions-candidate", ["dep:trnm-worker-task-state-boundary", "trnm-worker-task-state-boundary/decisions-candidate"]),
    WORKER_BOUNDARY: ("decisions-candidate", []),
}
V41_ADMISSION_SHA256 = "55b95ad92e2d16de92d53e07601005d66d32412f2633f5d793daceb969b88783"
V40_ADMISSION_SHA256 = "6f15e523f0646250b507e4adc300a7f4363c9e78d6c3bae4eb928d350ec51d3a"
V39_ADMISSION_SHA256 = "a3ce724ab46d6e654d2816b84f9bbf761429655ccea17274b68dfad9f69d2e0c"
V37_ADMISSION_SHA256 = "f1a382bfb508e71b4e5a01adb1427661b528b7b6e527e7546f165c81ff7e4481"
RETAINED_FEATURE_DELTAS = {
    BOUNDARY: ("checked-bulk-fold", ["native"]),
    M12: (BULK, ["hia-generation-prepare-native",
                    "hia-generation-local-mutation-native",
                    PACKAGE + "/checked-bulk-fold"]),
    NODE: (BULK, ["hia-generation-prepare-native",
                     "hia-generation-local-mutation-native",
                     "trnm-service-settlement/" + BULK]),
}
RETAINED_V39_FEATURE_DELTAS = {
    BOUNDARY: ("verify", ["native", "checked-bulk-fold"]),
    M12: (VERIFY, [BULK, PACKAGE + "/verify"]),
    NODE: (VERIFY, [BULK, "trnm-service-settlement/" + VERIFY]),
}
RETAINED_V40_FEATURE_DELTAS = {
    BOUNDARY: ("dispatch", ["native", "checked-bulk-fold"]),
    M12: (DISPATCH, [BULK, PACKAGE + "/dispatch"]),
    NODE: (DISPATCH, [BULK, "trnm-service-settlement/" + DISPATCH]),
}
RETAINED_V41_FEATURE_DELTAS = {
    BOUNDARY: ("payment", ["native", "checked-bulk-fold"]),
    M12: (PAYMENT, [BULK, PACKAGE + "/payment"]),
    NODE: (PAYMENT, [BULK, "trnm-service-settlement/" + PAYMENT]),
}
FEATURE_DELTAS = {
    BOUNDARY: ("settlement", ["native", "checked-bulk-fold"]),
    M12: (FEATURE, [BULK, PACKAGE + "/settlement"]),
    NODE: (FEATURE, [BULK, "trnm-service-settlement/" + FEATURE]),
}


def require(condition, message):
    if not condition:
        raise ValueError("V49 producer graph: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def parsed(raw):
    return tomllib.loads(raw.decode("utf-8"))


def read_regular(root, name):
    path = Path(root) / name
    info = path.lstat()
    require(path.is_absolute() and path.resolve(strict=True) == path
            and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            "linked or nonregular Cargo input: " + name)
    return path.read_bytes()


def v33_admission():
    path = Path(__file__).resolve().with_name("hia_exact_ci_graph_v33.py")
    raw = read_regular(path.parent, path.name)
    require(identity(raw)["sha256"] == V33_ADMISSION_SHA256,
            "published V33 admission authority changed")
    module = types.ModuleType("trnm_v37_pinned_v33_metadata")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


def retained_v37_authority():
    path = Path(__file__).resolve().with_name("hia_exact_ci_graph_v37.py")
    raw = read_regular(path.parent, path.name)
    require(identity(raw)["sha256"] == V37_ADMISSION_SHA256,
            "published V37 admission authority changed")
    module = types.ModuleType("trnm_v39_pinned_v37_declarations")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.FEATURE_DELTAS == RETAINED_FEATURE_DELTAS,
            "retained V37 feature edges differ from their published authority")
    return module


def retained_v39_authority():
    path = Path(__file__).resolve().with_name("hia_exact_ci_graph_v39.py")
    raw = read_regular(path.parent, path.name)
    require(identity(raw)["sha256"] == V39_ADMISSION_SHA256,
            "published V39 admission authority changed")
    module = types.ModuleType("trnm_v40_pinned_v39_declarations")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.FEATURE_DELTAS == RETAINED_V39_FEATURE_DELTAS
            and module.RETAINED_FEATURE_DELTAS == RETAINED_FEATURE_DELTAS,
            "retained V39 feature edges differ from their published authority")
    module.retained_v37_authority()
    return module


def retained_v40_authority():
    path = Path(__file__).resolve().with_name("hia_exact_ci_graph_v40.py")
    raw = read_regular(path.parent, path.name)
    require(identity(raw)["sha256"] == V40_ADMISSION_SHA256,
            "published V40 admission authority changed")
    module = types.ModuleType("trnm_v41_pinned_v40_declarations")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.FEATURE_DELTAS == RETAINED_V40_FEATURE_DELTAS
            and module.RETAINED_V39_FEATURE_DELTAS == RETAINED_V39_FEATURE_DELTAS
            and module.RETAINED_FEATURE_DELTAS == RETAINED_FEATURE_DELTAS,
            "retained V40 feature edges differ from their published authority")
    module.retained_v39_authority()
    return module


def retained_v41_authority():
    path = Path(__file__).resolve().with_name("hia_exact_ci_graph_v41.py")
    raw = read_regular(path.parent, path.name)
    require(identity(raw)["sha256"] == V41_ADMISSION_SHA256,
            "published V41 admission authority changed")
    module = types.ModuleType("trnm_v42_pinned_v41_declarations")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.FEATURE_DELTAS == RETAINED_V41_FEATURE_DELTAS
            and module.RETAINED_V40_FEATURE_DELTAS == RETAINED_V40_FEATURE_DELTAS
            and module.RETAINED_V39_FEATURE_DELTAS == RETAINED_V39_FEATURE_DELTAS
            and module.RETAINED_FEATURE_DELTAS == RETAINED_FEATURE_DELTAS,
            "retained V41 feature edges differ from their published authority")
    module.retained_v40_authority()
    return module


def retained_v42_authority():
    """Read the complete frozen V42 authority without changing its domain."""
    path = Path(__file__).resolve().with_name("hia_exact_ci_graph_v42.py")
    raw = read_regular(path.parent, path.name)
    require(identity(raw)["sha256"] == V42_ADMISSION_SHA256,
            "published V42 admission authority changed")
    module = types.ModuleType("trnm_v49_pinned_v42_declarations")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(module.SCHEMA == "trnm.generation-settlement-producer-graph.v42"
            and module.FEATURE_DELTAS == FEATURE_DELTAS,
            "retained V42 feature edges differ from their published authority")
    module.retained_v41_authority()
    return module


def validate_documents(baseline, current):
    retained_v42_authority()
    retained_v37_authority()
    retained_v39_authority()
    retained_v40_authority()
    retained_v41_authority()
    baseline_ids = {name: identity(raw) for name, raw in sorted(baseline.items())}
    require(canonical_digest(baseline_ids) == BASE_DOCUMENT_IDENTITIES,
            "the complete genuine b77 manifest/lock roster differs")
    require(set(current) == set(baseline), "a manifest was added or removed")
    require(identity(baseline[LOCK])["sha256"] == BASE_LOCK
            and current[LOCK] == baseline[LOCK], "the V33 lock bytes changed")
    members = parsed(baseline[WORKSPACE])["workspace"]["members"]
    require(len(members) == len(set(members)) == 29 and MEMBER in members,
            "the genuine V33 workspace roster differs")
    require(set(baseline) == {WORKSPACE, LOCK} |
            {"trillionnium/" + member + "/Cargo.toml" for member in members},
            "manifest paths differ from the complete workspace")
    for name, original in baseline.items():
        if name in WORKER_FEATURE_DELTAS:
            expected = parsed(original)
            feature, dependencies = WORKER_FEATURE_DELTAS[name]
            require(feature not in expected["features"], "baseline already contains a Worker extension")
            expected["features"][feature] = dependencies
            require(parsed(current[name]) == expected,
                    "change extends beyond the reviewed Worker feature: " + name)
            continue
        if name not in FEATURE_DELTAS:
            require(current[name] == original, "unrelated producer bytes changed: " + name)
            continue
        expected = parsed(original)
        for declarations in (RETAINED_FEATURE_DELTAS, RETAINED_V39_FEATURE_DELTAS,
                             RETAINED_V40_FEATURE_DELTAS, RETAINED_V41_FEATURE_DELTAS, FEATURE_DELTAS):
            feature, dependencies = declarations[name]
            require(feature not in expected["features"], "baseline already declared an explicit extension")
            expected["features"][feature] = dependencies
        require(parsed(current[name]) == expected,
                "change extends beyond the reviewed feature: " + name)
    registry = [row for row in parsed(current[LOCK])["package"] if "source" in row]
    require(len(registry) == 162, "the exact registry count differs")
    return {
        "schema": SCHEMA, "baseline_commit": BASE_COMMIT,
        "baseline_document_identities_sha256": BASE_DOCUMENT_IDENTITIES,
        "baseline_lock": identity(baseline[LOCK]), "producer_lock": identity(current[LOCK]),
        "baseline_workspace_members": 29, "workspace_members": 29,
        "workspace_roster": members, "registry_packages": len(registry),
        "original_registry_graph_unchanged": True,
        "workspace_packages_added": [], "original_local_packages_removed": [],
        "feature_declarations": {name: {feature: dependencies}
                                 for name, (feature, dependencies) in FEATURE_DELTAS.items()},
        "v33_feature_definitions_unchanged": True,
        "v37_feature_definitions_unchanged": True,
        "v39_feature_definitions_unchanged": True,
        "v40_feature_definitions_unchanged": True,
        "v41_feature_definitions_unchanged": True,
        "v42_feature_definitions_unchanged": True,
        "retained_v42_authority_sha256": V42_ADMISSION_SHA256,
        "worker_feature_declarations": {name: {feature: dependencies}
            for name, (feature, dependencies) in WORKER_FEATURE_DELTAS.items()},
        "worker_candidate_features_enabled": False,
        "retained_v41_authority_sha256": V41_ADMISSION_SHA256,
        "retained_v40_authority_sha256": V40_ADMISSION_SHA256,
        "retained_v39_authority_sha256": V39_ADMISSION_SHA256,
        "retained_v37_authority_sha256": V37_ADMISSION_SHA256,
        "native_feature_default_enabled": False,
        "runtime_equivalence_claimed": False, "old_input_receipt_relabelled": False,
        "baseline_manifests": baseline_ids,
        "producer_manifests": {name: identity(raw) for name, raw in sorted(current.items())},
        "parent_admission_sha256": V33_ADMISSION_SHA256,
    }


def admit(root):
    root = Path(root).resolve(strict=True)

    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root,
                                       stderr=subprocess.PIPE, timeout=30)

    require(git("cat-file", "-t", BASE_COMMIT) == b"commit\n", "genuine V33 commit is missing")
    baseline = {name: git("show", BASE_COMMIT + ":" + name) for name in (WORKSPACE, LOCK)}
    for member in parsed(baseline[WORKSPACE])["workspace"]["members"]:
        require(member.startswith("crates/") and Path(member).as_posix() == member
                and ".." not in Path(member).parts, "noncanonical original member")
        name = "trillionnium/" + member + "/Cargo.toml"
        baseline[name] = git("show", BASE_COMMIT + ":" + name)
    return validate_documents(baseline, {name: read_regular(root, name) for name in baseline})


def require_unique_metadata_entries(metadata):
    packages = metadata.get("packages")
    resolve = metadata.get("resolve")
    require(isinstance(packages, list) and isinstance(resolve, dict)
            and isinstance(resolve.get("nodes"), list), "metadata collections are absent")
    for label, rows in (("package", packages), ("resolve node", resolve["nodes"])):
        require(all(isinstance(row, dict) and isinstance(row.get("id"), str)
                    and row["id"] for row in rows), label + " identity is absent")
        ids = [row["id"] for row in rows]
        require(len(ids) == len(set(ids)), "duplicate " + label + " identities")


def require_worker_features_inactive(metadata):
    """Check actual resolve-node selections before default metadata projection."""
    require_unique_metadata_entries(metadata)
    packages = metadata["packages"]
    nodes = {row["id"]: row for row in metadata["resolve"]["nodes"]}
    for manifest, (feature, _) in WORKER_FEATURE_DELTAS.items():
        name = Path(manifest).parent.name
        selected = [row for row in packages if row.get("name") == name and row.get("source") is None]
        require(len(selected) == 1 and selected[0]["id"] in nodes,
                "Worker default metadata lacks its unique package/resolve pair: " + name)
        features = nodes[selected[0]["id"]].get("features")
        require(type(features) is list and all(type(value) is str for value in features)
                and len(features) == len(set(features)), "Malformed actual Worker resolve features: " + name)
        require(feature not in features,
                "Worker candidate feature is active in actual default resolve: " + name + "/" + feature)


def validate_metadata(root, graph, metadata, cargo_home):
    root = Path(root).resolve(strict=True)
    require(graph["schema"] == SCHEMA and graph["baseline_commit"] == BASE_COMMIT
            and graph["baseline_document_identities_sha256"] == BASE_DOCUMENT_IDENTITIES,
            "metadata was paired with another producer graph")
    for name, expected in graph["producer_manifests"].items():
        require(identity(read_regular(root, name)) == expected,
                "admitted producer changed before metadata validation: " + name)
    require_unique_metadata_entries(metadata)
    require_worker_features_inactive(metadata)
    previous = v33_admission()
    parent = previous.parent_admission()
    projected = copy.deepcopy(metadata)
    local_rows = [row for row in projected["packages"] if row["source"] is None]
    packages = {row["name"]: row for row in local_rows}
    require(len(local_rows) == len(packages) == 29,
            "metadata contains duplicate or additional local packages")
    removed = {"v33": {}, "v37": {}, "v39": {}, "v40": {}, "v41": {}, "v42": {}, "v49": {}}
    for version, declarations in (("v33", previous.FEATURE_DELTAS),
                                  ("v37", RETAINED_FEATURE_DELTAS),
                                  ("v39", RETAINED_V39_FEATURE_DELTAS),
                                  ("v40", RETAINED_V40_FEATURE_DELTAS),
                                  ("v41", RETAINED_V41_FEATURE_DELTAS), ("v42", FEATURE_DELTAS),
                                  ("v49", WORKER_FEATURE_DELTAS)):
        for manifest, (feature, expected) in declarations.items():
            package = Path(manifest).parent.name
            require(package in packages and packages[package]["features"].get(feature) == expected,
                    "actual Cargo feature declaration differs: " + package + "/" + feature)
            removed[version][package] = {feature: packages[package]["features"].pop(feature)}
    # Do not alter resolve nodes, resolved features, paths, targets, packages,
    # dependency edges, source identities or registry versions in this projection.
    old_graph = {"schema": parent.SCHEMA, "producer_lock": graph["producer_lock"],
                 "workspace_members": 29, "workspace_roster": graph["workspace_roster"]}
    checked = parent.validate_metadata(root, old_graph, projected, cargo_home)
    return {
        "schema": "trnm.worker-decisions-default-metadata.v49",
        "baseline_commit": BASE_COMMIT, "packages": len(metadata["packages"]),
        "workspace_members": 29, "active_registry_packages": 157,
        "native_feature_default_enabled": False,
        "actual_inactive_feature_declarations": removed,
        "worker_candidate_features_enabled": False,
        "v42_authority_sha256": V42_ADMISSION_SHA256,
        "unchanged_v32_default_metadata": checked,
        "v33_authority_sha256": V33_ADMISSION_SHA256,
        "v37_authority_sha256": V37_ADMISSION_SHA256,
        "v39_authority_sha256": V39_ADMISSION_SHA256,
        "v40_authority_sha256": V40_ADMISSION_SHA256,
        "v41_authority_sha256": V41_ADMISSION_SHA256,
        "v32_authority_sha256": previous.V32_ADMISSION_SHA256,
    }
