#!/usr/bin/env python3
"""Admit the explicit V32 producer graph without relabelling the V31 graph.

This checks the one new workspace boundary and its two opt-in consumers against
the genuine a78 producer. Every original registry package, dependency edge and
checksum remains fixed. It establishes a Cargo graph, not runtime equivalence.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import tomllib

SCHEMA = "trnm.generation-streaming-prepare-producer-graph.v32"
BASE_COMMIT = "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c"
BASE_LOCK = "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f"
WORKSPACE = "trillionnium/Cargo.toml"
LOCK = "trillionnium/Cargo.lock"
PACKAGE = "trnm-generation-prepare-boundary"
MEMBER = "crates/" + PACKAGE
FEATURE = "hia-generation-prepare-native"
M12 = "trillionnium/crates/trnm-service-settlement/Cargo.toml"
NODE = "trillionnium/crates/trnm-pon-node/Cargo.toml"
BOUNDARY = "trillionnium/" + MEMBER + "/Cargo.toml"
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
REGISTRY_DIRECTORY = "index.crates.io-1949cf8c6b5b557f"
# Actual a78 Cargo 1.95.0 --locked --offline --format-version=1 observations.
# Of the 162 locked registry packages, 157 occur in the default resolve graph.
# The V32 default run independently reproduced the same registry projection.
BASE_REGISTRY_METADATA = "8288b534d2023be7a47cbb7b90f4cba4afd3759c9c9c032a735dba54908dc288"
BASE_LOCAL_METADATA = "81b0bc6fccae523284e3397a43fd975c317eae2e7d6b12e5a49e0cc5e8e1f343"
BOUNDARY_DEFAULT_METADATA = "2c27284835c029b8bfab7ca3fa67282a1c59176fbfaf41a8b25a0c723f32c16d"
METADATA_FIELDS = ("id", "name", "version", "source", "dependencies", "features", "links")
LOCAL_METADATA_FIELDS = (*METADATA_FIELDS, "edition", "rust_version", "metadata", "publish", "targets")


def require(ok, message):
    if not ok:
        raise ValueError("V32 producer graph: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def parsed(raw):
    return tomllib.loads(raw.decode("utf-8"))


def expected_boundary():
    return {
        "package": {
            "name": PACKAGE, "version": "0.1.0", "edition": "2021", "license": "MIT",
            "authors": ["Trillionnium Contributors"], "publish": False,
            "links": "trnm_generation_prepare_v32",
            "metadata": {"trnm": {"module": "M12", "role": "native-boundary",
                "profile": "generation-streaming-prepare-v32", "production_activation": False,
                "consensus_authority": False}},
        },
        "features": {"default": [], "native": ["dep:serde_json"]},
        "dependencies": {
            "rusqlite": {"version": "=0.41.1", "features": ["bundled", "fallible_uint"]},
            "fallible-streaming-iterator": "=0.1.9",
            "serde_json": {"version": "1", "optional": True},
        },
    }


def package_map(lock):
    result = {}
    for package in lock["package"]:
        key = (package["name"], package["version"], package.get("source", ""))
        require(key not in result, "duplicate locked package identity")
        result[key] = package
    return result


def validate_documents(baseline, current):
    """Pure comparison used by admission and destructive-input negative tests."""
    require(identity(baseline[LOCK])["sha256"] == BASE_LOCK, "genuine original lock changed")
    original_workspace = parsed(baseline[WORKSPACE])
    members = original_workspace["workspace"]["members"]
    require(len(members) == len(set(members)) == 28 and MEMBER not in members,
            "genuine original 28-member roster differs")
    manifest_paths = {"trillionnium/" + name + "/Cargo.toml" for name in members}
    require(set(baseline) == manifest_paths | {WORKSPACE, LOCK}, "original manifest roster differs")
    require(set(current) == set(baseline) | {BOUNDARY}, "current manifest roster differs")
    expected = copy.deepcopy(original_workspace)
    insertion = members.index("crates/trnm-service-settlement") + 1
    expected["workspace"]["members"].insert(insertion, MEMBER)
    require(parsed(current[WORKSPACE]) == expected,
            "workspace changed outside the one ordered V32 member")
    for name in sorted(manifest_paths):
        expected = parsed(baseline[name])
        if name == M12:
            require(FEATURE not in expected["features"] and PACKAGE not in expected["dependencies"],
                    "original M12 already has the new consumer")
            expected["features"][FEATURE] = ["dep:" + PACKAGE]
            expected["dependencies"][PACKAGE] = {
                "path": "../" + PACKAGE, "version": "=0.1.0", "features": ["native"], "optional": True,
            }
            require("rusqlite" not in expected["dev-dependencies"], "original M12 test hook domain differs")
            # Real fault injection observes SQLite rollback and post-commit
            # failures; hooks already exist in the locked Node dependency graph.
            expected["dev-dependencies"]["rusqlite"] = {"version": "=0.41.1", "features": ["hooks"]}
        elif name == NODE:
            require(FEATURE not in expected["features"], "original Node already has the new consumer")
            expected["features"][FEATURE] = ["trnm-service-settlement/" + FEATURE]
        else:
            require(current[name] == baseline[name], "unrelated manifest bytes changed: " + name)
        require(parsed(current[name]) == expected, "unreviewed manifest change: " + name)
    require(parsed(current[BOUNDARY]) == expected_boundary(), "native boundary manifest differs")
    original_lock, current_lock = parsed(baseline[LOCK]), parsed(current[LOCK])
    require({k: v for k, v in original_lock.items() if k != "package"} ==
            {k: v for k, v in current_lock.items() if k != "package"}, "lock metadata changed")
    original_packages, actual_packages = package_map(original_lock), package_map(current_lock)
    expected_packages = copy.deepcopy(original_packages)
    service = expected_packages[("trnm-service-settlement", "0.1.0", "")]
    require(PACKAGE not in service["dependencies"], "original locked M12 consumer differs")
    service["dependencies"] = sorted([*service["dependencies"], PACKAGE])
    added = (PACKAGE, "0.1.0", "")
    require(added not in expected_packages, "original lock already contains boundary")
    expected_packages[added] = {"name": PACKAGE, "version": "0.1.0",
        "dependencies": ["fallible-streaming-iterator", "rusqlite", "serde_json"]}
    require(actual_packages == expected_packages,
            "lock changed outside the one local boundary and M12 dependency edge")
    registry = [package for package in actual_packages.values() if "source" in package]
    require(all(package["source"] == "registry+https://github.com/rust-lang/crates.io-index"
                and len(package["checksum"]) == 64 for package in registry),
            "original registry source/checksum shape differs")
    return {
        "schema": SCHEMA, "baseline_commit": BASE_COMMIT,
        "baseline_lock": identity(baseline[LOCK]), "producer_lock": identity(current[LOCK]),
        "baseline_workspace_members": 28, "workspace_members": 29,
        "workspace_roster": parsed(current[WORKSPACE])["workspace"]["members"],
        "added_workspace_package": PACKAGE,
        "registry_packages": len(registry), "original_registry_graph_unchanged": True,
        "original_local_packages_removed": [], "native_feature_default_enabled": False,
        "runtime_equivalence_claimed": False, "old_v1_receipt_relabelled": False,
        "baseline_manifests": {name: identity(raw) for name, raw in sorted(baseline.items())},
        "producer_manifests": {name: identity(raw) for name, raw in sorted(current.items())},
        "default_metadata_contract": {
            "cargo_version": "1.95.0", "active_registry_packages": 157,
            "baseline_registry_sha256": BASE_REGISTRY_METADATA,
            "baseline_local_sha256": BASE_LOCAL_METADATA,
            "boundary_default_sha256": BOUNDARY_DEFAULT_METADATA,
        },
    }


def read_regular(root, name):
    path = root / name
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            "linked or nonregular Cargo input: " + name)
    return path.read_bytes()


def admit(root):
    root = Path(root).resolve(strict=True)
    def original(name):
        return subprocess.check_output(["git", "--no-replace-objects", "show", BASE_COMMIT + ":" + name],
                                       cwd=root, stderr=subprocess.PIPE, timeout=30)
    require(subprocess.check_output(["git", "--no-replace-objects", "cat-file", "-t", BASE_COMMIT],
                                    cwd=root, stderr=subprocess.PIPE, timeout=30) == b"commit\n",
            "genuine a78 V31 producer is missing")
    baseline = {WORKSPACE: original(WORKSPACE), LOCK: original(LOCK)}
    for member in parsed(baseline[WORKSPACE])["workspace"]["members"]:
        require(member.startswith("crates/") and Path(member).as_posix() == member
                and ".." not in Path(member).parts, "noncanonical original member")
        name = "trillionnium/" + member + "/Cargo.toml"
        baseline[name] = original(name)
    current = {name: read_regular(root, name) for name in set(baseline) | {BOUNDARY}}
    return validate_documents(baseline, current)


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def metadata_projection(metadata):
    """Project real graph fields; remove only machine-specific workspace paths."""
    workspace = Path(metadata["workspace_root"])
    ids = {p["id"]: ("workspace+" + p["name"] + "@" + p["version"]
           if p["source"] is None else p["id"]) for p in metadata["packages"]}

    def source_relative(value, directory, prefix):
        path = Path(value)
        require(path.is_absolute() and str(path) == value and ".." not in path.parts,
                "noncanonical metadata source path")
        try:
            return prefix + path.relative_to(directory).as_posix()
        except ValueError as error:
            raise ValueError("V32 producer graph: metadata source escaped its admitted package root") from error

    def relative(value):
        return source_relative(value, workspace, "@workspace/")

    registry_ids = {p["id"] for p in metadata["packages"] if p["source"] is not None}
    registry = {
        "packages": [],
        "nodes": sorted([n for n in metadata["resolve"]["nodes"] if n["id"] in registry_ids], key=lambda n: n["id"]),
    }
    for package in metadata["packages"]:
        if package["id"] not in registry_ids:
            continue
        row = {key: copy.deepcopy(package[key]) for key in LOCAL_METADATA_FIELDS}
        directory = Path(package["manifest_path"]).parent
        prefix = "@registry/" + package["name"] + "-" + package["version"] + "/"
        for target in row["targets"]:
            target["src_path"] = source_relative(target["src_path"], directory, prefix)
        registry["packages"].append(row)
    registry["packages"].sort(key=lambda row: row["id"])
    local = {"packages": [], "nodes": []}
    for package in metadata["packages"]:
        if package["source"] is not None:
            continue
        row = {key: copy.deepcopy(package[key]) for key in LOCAL_METADATA_FIELDS}
        row["id"] = ids[package["id"]]
        for dependency in row["dependencies"]:
            if "path" in dependency:
                dependency["path"] = relative(dependency["path"])
        for target in row["targets"]:
            target["src_path"] = relative(target["src_path"])
        local["packages"].append(row)
    for node in metadata["resolve"]["nodes"]:
        if node["id"] in registry_ids:
            continue
        row = copy.deepcopy(node)
        row["id"] = ids[row["id"]]
        row["dependencies"] = [ids[value] for value in row["dependencies"]]
        for dependency in row["deps"]:
            dependency["pkg"] = ids[dependency["pkg"]]
        local["nodes"].append(row)
    for rows in local.values():
        rows.sort(key=lambda row: row["id"])
    return registry, local


def original_local_projection(local):
    """Undo exactly the reviewed local delta, without altering the registry."""
    local = copy.deepcopy(local)
    boundary_id = "workspace+" + PACKAGE + "@0.1.0"
    boundary = {name: [row for row in rows if row["id"] == boundary_id] for name, rows in local.items()}
    require(canonical_digest(boundary) == BOUNDARY_DEFAULT_METADATA,
            "new boundary metadata is not the actual default native-disabled graph")
    for name in local:
        local[name] = [row for row in local[name] if row["id"] != boundary_id]
    consumers = {row["name"]: row for row in local["packages"]}
    service = consumers["trnm-service-settlement"]
    node = consumers["trnm-pon-node"]
    require(service["features"].pop(FEATURE, None) == ["dep:" + PACKAGE]
            and node["features"].pop(FEATURE, None) == ["trnm-service-settlement/" + FEATURE],
            "consumer metadata feature forwarding differs")
    boundary_dependency = {
        "name": PACKAGE, "source": None, "req": "=0.1.0", "kind": None,
        "rename": None, "optional": True, "uses_default_features": True,
        "features": ["native"], "target": None, "registry": None,
        "path": "@workspace/" + MEMBER,
    }
    hook_dependency = {
        "name": "rusqlite", "source": REGISTRY, "req": "=0.41.1", "kind": "dev",
        "rename": None, "optional": False, "uses_default_features": True,
        "features": ["hooks"], "target": None, "registry": None,
    }
    for expected in (boundary_dependency, hook_dependency):
        require(service["dependencies"].count(expected) == 1,
                "consumer metadata dependency delta differs")
        service["dependencies"].remove(expected)
    service_node = next(row for row in local["nodes"] if row["id"] == "workspace+trnm-service-settlement@0.1.0")
    hooks = [row for row in service_node["deps"] if row["name"] == "rusqlite"]
    require(len(hooks) == 1 and hooks[0]["dep_kinds"] ==
            [{"kind": None, "target": None}, {"kind": "dev", "target": None}],
            "consumer metadata hook resolve edge differs")
    hooks[0]["dep_kinds"].remove({"kind": "dev", "target": None})
    return local


def locked_edge(specification, packages):
    match = re.fullmatch(r"([^ ()]+)(?: ([^ ()]+))?(?: \(([^()]+)\))?", specification)
    require(match is not None, "unrecognized locked dependency identity")
    name, version, source = match.groups()
    matches = [key for key in packages if key[0] == name
               and (version is None or key[1] == version) and (source is None or key[2] == source)]
    require(len(matches) == 1, "ambiguous or missing locked dependency identity")
    return matches[0]


def validate_metadata(root, graph, metadata, cargo_home):
    root = Path(root).resolve(strict=True)
    cargo_home = Path(cargo_home)
    require(cargo_home.is_absolute() and ".." not in cargo_home.parts,
            "actual metadata Cargo home is not canonical")
    require(graph["schema"] == SCHEMA and metadata["version"] == 1
            and metadata["workspace_root"] == str(root / "trillionnium"),
            "metadata belongs to another graph/root")
    members = metadata["workspace_members"]
    require(len(members) == len(set(members)) == graph["workspace_members"] == 29,
            "actual Cargo workspace count differs")
    defaults = metadata["workspace_default_members"]
    require(len(defaults) == len(set(defaults)) == 29 and set(defaults) == set(members),
            "default metadata omitted a workspace producer")
    require(len({p["id"] for p in metadata["packages"]}) == len(metadata["packages"]),
            "duplicate metadata package ID")
    packages = {package["id"]: package for package in metadata["packages"]}
    lock_raw = read_regular(root, LOCK)
    require(identity(lock_raw) == graph["producer_lock"], "metadata source lock changed after admission")
    locked = package_map(parsed(lock_raw))
    identities = {}
    for key, package in packages.items():
        identity_key = (package["name"], package["version"], package["source"] or "")
        require(identity_key in locked and identity_key not in identities.values(),
                "foreign or duplicate metadata package identity")
        identities[key] = identity_key
        if package["source"] is None:
            directory = root / "trillionnium/crates" / package["name"]
            expected_id = "path+" + directory.as_uri() + "#" + package["version"]
        else:
            require(package["source"] == REGISTRY, "metadata acquired a foreign registry")
            directory = cargo_home / "registry/src" / REGISTRY_DIRECTORY / (package["name"] + "-" + package["version"])
            expected_id = REGISTRY + "#" + package["name"] + "@" + package["version"]
        require(key == expected_id and package["manifest_path"] == str(directory / "Cargo.toml"),
                "metadata package ID/source path differs from the actual producer")
    actual = {}
    for member in members:
        require(member in packages, "workspace metadata has an absent package")
        package = packages[member]
        name = "crates/" + package["name"]
        require(name not in actual and package["source"] is None and package["version"] == "0.1.0",
                "foreign or duplicate workspace package")
        require(package["manifest_path"] == str(root / "trillionnium" / name / "Cargo.toml"),
                "workspace metadata escaped its admitted source path")
        actual[name] = package
    require(set(actual) == set(graph["workspace_roster"]), "actual workspace package identities differ")
    require({key for key, p in packages.items() if p["source"] is None} == set(members),
            "metadata contains an unreviewed local package")
    for name in (MEMBER, "crates/trnm-service-settlement", "crates/trnm-pon-node"):
        require(actual[name]["features"]["default"] == [], "native profile became a default feature")
    resolve = metadata["resolve"]
    require(resolve is not None and resolve["root"] is None, "metadata omitted or changed the complete workspace resolve")
    nodes = resolve["nodes"]
    require(len(nodes) == len({row["id"] for row in nodes}) == len(packages)
            and {row["id"] for row in nodes} == set(packages), "metadata resolve node roster differs")
    for node in nodes:
        require(set(node) == {"id", "dependencies", "deps", "features"}, "resolve node fields differ")
        require(len(node["dependencies"]) == len(set(node["dependencies"]))
                and set(node["dependencies"]) == {row["pkg"] for row in node["deps"]},
                "resolve dependency lists disagree or contain duplicates")
        require(len(node["deps"]) == len({(row["name"], row["pkg"]) for row in node["deps"]}),
                "duplicate named resolve dependency")
        allowed = {locked_edge(spec, locked) for spec in locked[identities[node["id"]]].get("dependencies", [])}
        for dependency in node["dependencies"]:
            require(dependency in packages and identities[dependency] in allowed,
                    "resolved dependency is absent from the exact admitted lock")
        require(len(node["features"]) == len(set(node["features"])), "duplicate resolved feature")
    registry, local = metadata_projection(metadata)
    require(len(registry["packages"]) == len(registry["nodes"]) == 157
            and canonical_digest(registry) == BASE_REGISTRY_METADATA,
            "actual original registry metadata/feature/resolve graph changed")
    original_local = original_local_projection(local)
    require(canonical_digest(original_local) == BASE_LOCAL_METADATA,
            "original local metadata changed outside the reviewed V32 delta")
    return {
        "schema": "trnm.generation-streaming-prepare-default-metadata.v32",
        "packages": len(packages), "workspace_members": 29, "active_registry_packages": 157,
        "registry_source_root": str(cargo_home / "registry/src" / REGISTRY_DIRECTORY),
        "baseline_registry_sha256": BASE_REGISTRY_METADATA,
        "baseline_local_sha256": BASE_LOCAL_METADATA,
        "boundary_default_sha256": BOUNDARY_DEFAULT_METADATA,
        "native_feature_default_enabled": False,
    }
