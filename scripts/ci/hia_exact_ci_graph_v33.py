#!/usr/bin/env python3
"""Admit three explicit V33 feature declarations on the genuine V32 producer.

The workspace, lock, dependencies, original features and default execution
remain fixed. V32 and V33 keep distinct producer and input-receipt domains.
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

SCHEMA = "trnm.generation-local-mutation-producer-graph.v33"
BASE_COMMIT = "420b6cbc2d9e4fad48b775474b37aca9b62e4c58"
BASE_DOCUMENT_IDENTITIES = "e7bf0c32200810e6b5bda27e873bf3c54790278ef30b3265fe73f030781a51f0"
BASE_LOCK = "994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87"
V32_ADMISSION_SHA256 = "d2301f5fc4aef2ce380f4a2c1e3edd9ecf9437b19cd88685a8ec884cec548bf6"
WORKSPACE = "trillionnium/Cargo.toml"
LOCK = "trillionnium/Cargo.lock"
PACKAGE = "trnm-generation-prepare-boundary"
MEMBER = "crates/" + PACKAGE
M12 = "trillionnium/crates/trnm-service-settlement/Cargo.toml"
NODE = "trillionnium/crates/trnm-pon-node/Cargo.toml"
BOUNDARY = "trillionnium/" + MEMBER + "/Cargo.toml"
FEATURE = "hia-generation-local-mutation-native"
FEATURE_DELTAS = {
    BOUNDARY: ("local-mutation", ["native"]),
    M12: (FEATURE, ["dep:" + PACKAGE, PACKAGE + "/local-mutation"]),
    NODE: (FEATURE, ["trnm-service-settlement/" + FEATURE]),
}


def require(condition, message):
    if not condition:
        raise ValueError("V33 producer graph: " + message)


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


def parent_admission():
    """Compile the exact published V32 checker, never a cached substitute."""
    path = Path(__file__).resolve().with_name("hia_exact_ci_graph_v32.py")
    raw = read_regular(path.parent, path.name)
    require(identity(raw)["sha256"] == V32_ADMISSION_SHA256,
            "published V32 metadata authority changed")
    module = types.ModuleType("trnm_v33_pinned_v32_metadata")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


def validate_documents(baseline, current):
    baseline_ids = {name: identity(raw) for name, raw in sorted(baseline.items())}
    require(canonical_digest(baseline_ids) == BASE_DOCUMENT_IDENTITIES,
            "the complete genuine 420b manifest/lock roster differs")
    require(set(current) == set(baseline), "V33 added or removed a manifest")
    require(identity(baseline[LOCK])["sha256"] == BASE_LOCK
            and current[LOCK] == baseline[LOCK], "V33 changed the V32 lock bytes")
    workspace = parsed(baseline[WORKSPACE])
    members = workspace["workspace"]["members"]
    require(len(members) == len(set(members)) == 29 and MEMBER in members,
            "genuine V32 workspace roster differs")
    require(set(baseline) == {WORKSPACE, LOCK} |
            {"trillionnium/" + member + "/Cargo.toml" for member in members},
            "V32 manifest paths differ from the complete workspace")
    for name, original in baseline.items():
        if name not in FEATURE_DELTAS:
            require(current[name] == original, "unrelated producer bytes changed: " + name)
            continue
        expected = parsed(original)
        feature, dependencies = FEATURE_DELTAS[name]
        require(feature not in expected["features"], "V32 already declared a V33 feature")
        expected["features"][feature] = dependencies
        require(parsed(current[name]) == expected,
                "change extends beyond the one reviewed feature: " + name)
    registry = [row for row in parsed(current[LOCK])["package"] if "source" in row]
    require(len(registry) == 162, "the exact V32 registry count differs")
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
        "v32_feature_definitions_unchanged": True, "native_feature_default_enabled": False,
        "runtime_equivalence_claimed": False, "old_input_receipt_relabelled": False,
        "baseline_manifests": baseline_ids,
        "producer_manifests": {name: identity(raw) for name, raw in sorted(current.items())},
        "parent_metadata_admission_sha256": V32_ADMISSION_SHA256,
    }


def admit(root):
    root = Path(root).resolve(strict=True)

    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=root,
                                       stderr=subprocess.PIPE, timeout=30)

    require(git("cat-file", "-t", BASE_COMMIT) == b"commit\n", "genuine V32 commit is missing")
    baseline = {name: git("show", BASE_COMMIT + ":" + name) for name in (WORKSPACE, LOCK)}
    for member in parsed(baseline[WORKSPACE])["workspace"]["members"]:
        require(member.startswith("crates/") and Path(member).as_posix() == member
                and ".." not in Path(member).parts, "noncanonical original member")
        name = "trillionnium/" + member + "/Cargo.toml"
        baseline[name] = git("show", BASE_COMMIT + ":" + name)
    return validate_documents(baseline, {name: read_regular(root, name) for name in baseline})


def validate_metadata(root, graph, metadata, cargo_home):
    root = Path(root).resolve(strict=True)
    require(graph["schema"] == SCHEMA and graph["baseline_commit"] == BASE_COMMIT
            and graph["baseline_document_identities_sha256"] == BASE_DOCUMENT_IDENTITIES,
            "metadata was paired with another producer graph")
    for name, expected in graph["producer_manifests"].items():
        require(identity(read_regular(root, name)) == expected,
                "admitted producer changed before metadata validation: " + name)
    parent = parent_admission()
    projected = copy.deepcopy(metadata)
    packages = {row["name"]: row for row in projected["packages"] if row["source"] is None}
    require(len(packages) == 29, "V33 metadata contains an ambiguous local package")
    removed = {}
    for manifest, (feature, expected) in FEATURE_DELTAS.items():
        package = Path(manifest).parent.name
        require(package in packages and packages[package]["features"].get(feature) == expected,
                "actual Cargo feature declaration differs: " + package)
        removed[package] = {feature: packages[package]["features"].pop(feature)}
    # Default resolution must otherwise be the exact published V32 graph.
    # This removes only the three already-checked, inactive declarations;
    # resolved features, dependencies, targets, paths and every registry node
    # remain untouched and are checked by the pinned V32 authority.
    previous_graph = {"schema": parent.SCHEMA, "producer_lock": graph["producer_lock"],
                      "workspace_members": 29, "workspace_roster": graph["workspace_roster"]}
    previous = parent.validate_metadata(root, previous_graph, projected, cargo_home)
    return {
        "schema": "trnm.generation-local-mutation-default-metadata.v33",
        "baseline_commit": BASE_COMMIT, "packages": len(metadata["packages"]),
        "workspace_members": 29, "active_registry_packages": 157,
        "native_feature_default_enabled": False,
        "actual_feature_declarations": removed,
        "unchanged_v32_default_metadata": previous,
        "parent_metadata_admission_sha256": V32_ADMISSION_SHA256,
    }
