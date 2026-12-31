#!/usr/bin/env python3
"""Finite V63 registry successor for the original V48 physical source audit.

The complete immutable V63 authority supplies the current 162 locked identities
and the current 157 active identities. The original archive/source/marker reader
is reused unchanged. This capture is not a Cargo graph or native qualification;
the original current runner separately verifies all sixteen actual metadata
graphs and every original execution context.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import tomllib

import hia_exact_ci_graph_v63 as authority
import hia_registry_source_snapshot as retained
import hia_current_cargo_graph_v48_v63 as graph_binding

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/hia_registry_source_snapshot_current_v48_v63.py"
RETAINED = "scripts/ci/hia_registry_source_snapshot.py"
RETAINED_IDENTITY = {
    "bytes": 11631,
    "sha256": "e73cca2a099a8ae4b2738007131c2a6d1bf16e3604aca58d60d439495174a269",
}
SCHEMA = "trnm.hia.current-registry-source-snapshot.v48-v63"
POLICY_SCHEMA = "trnm.hia.current-registry-source-authority.v48-v63"
CURRENT_REGISTRY_SHA256 = "986dc582c5eb14d57aa6e7bf02165537e545459a0c8a8041105cbbf00619b793"
CURRENT_DEFAULT_ACTIVE_SHA256 = "5fe64eaa6fa1e450db6541c4632725f28bc952d7c9876c68eeae2e1c2e769f00"
REGISTRY, REGISTRY_DIRECTORY = retained.REGISTRY, retained.REGISTRY_DIRECTORY
canonical, file_identity, audit_package, digest = (
    retained.canonical, retained.file_identity, retained.audit_package, retained.digest)


def require(condition, message):
    if not condition:
        raise ValueError("Current V48 registry source snapshot: " + message)


def _package_identities(packages):
    require(type(packages) is list, "package roster is not a list")
    rows = sorted((p["name"], p["version"], p["source"])
                  for p in packages if p["source"] is not None)
    require(len(rows) == len(set(rows)) and all(row[2] == REGISTRY for row in rows),
            "duplicate or foreign resolved registry package")
    return rows


def current_policy(root=ROOT):
    root = Path(root)
    canonical(root, directory=True)
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(retained.__file__).resolve(strict=True) == root / RETAINED
            and Path(authority.__file__).resolve(strict=True) == root / authority.RUNNERS[0],
            "current registry authority belongs to another checkout")
    original = file_identity(root / RETAINED)
    require({key: original[key] for key in ("bytes", "sha256")} == RETAINED_IDENTITY,
            "the original physical archive/source reader changed")
    graph_binding.verify_retained_current_readers(root)
    document, graphs = authority.authority(root)
    locked = _package_identities(graphs["current_workspace_all"]["packages"])
    active = _package_identities(graphs["current_workspace_default"]["packages"])
    archives = document["registry_archives"]["current_workspace"]
    labels = [name + "-" + version + ".crate" for name, version, _ in locked]
    require(len(locked) == len(set(labels)) == 162 and len(active) == 157
            and set(active) < set(locked) and set(archives) == set(labels),
            "complete V63 locked/active registry roster differs")
    rows = [(name, version, source, archives[name + "-" + version + ".crate"]["sha256"])
            for name, version, source in locked]
    require(digest(rows) == CURRENT_REGISTRY_SHA256
            and digest(active) == CURRENT_DEFAULT_ACTIVE_SHA256,
            "current registry identities/checksums differ from the finite V63 domain")
    for value in archives.values():
        require(set(value) == {"bytes", "sha256"} and type(value["bytes"]) is int
                and value["bytes"] > 0 and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
                "current official archive identity is malformed")
    declaration = {
        "schema": POLICY_SCHEMA,
        "authority": {"path": authority.AUTHORITY,
                      **authority.ident(authority.read_regular(root / authority.AUTHORITY, 8 << 20))},
        "normalized_graph_archive": {"path": authority.GRAPHS, **document["normalized_graph_archive"]},
        "normalized_graph_payload": document["normalized_graph_payload"],
        "lock": {"path": "trillionnium/Cargo.lock",
                 **document["source_maps"]["current"]["documents"]["trillionnium/Cargo.lock"]},
        "current_registry_sha256": CURRENT_REGISTRY_SHA256,
        "current_default_active_sha256": CURRENT_DEFAULT_ACTIVE_SHA256,
        "retained_physical_reader": {"path": RETAINED, **RETAINED_IDENTITY},
        "previous_v62_registry_reader": {
            "path": "scripts/ci/hia_registry_source_snapshot_current_v48.py",
            **graph_binding.FROZEN_V62_CURRENT_READERS["scripts/ci/hia_registry_source_snapshot_current_v48.py"]},
        "historical_registry_identity_qualifies_current": False,
    }
    return {"declaration": declaration, "locked": rows,
            "default_active": active, "archives": archives}


def admit_lock(raw, policy):
    expected = policy["declaration"]["lock"]
    require(authority.source_identity(raw) == {key: expected[key] for key in ("bytes", "sha256", "git_blob")},
            "actual lock bytes differ from the complete V63 source authority")
    rows, identities = [], set()
    for package in tomllib.loads(raw.decode())["package"]:
        key = (package["name"], package["version"], package.get("source"))
        require(key not in identities, "duplicate locked package")
        identities.add(key)
        if key[2] is None:
            continue
        require(key[2] == REGISTRY and re.fullmatch(r"[0-9a-f]{64}", package["checksum"]),
                "foreign registry or malformed current checksum")
        rows.append((*key, package["checksum"]))
    rows.sort()
    require(rows == policy["locked"], "complete current locked registry identities/checksums changed")
    return rows


def admit_active(metadata, policy):
    active = _package_identities(metadata["packages"])
    require(active in (policy["default_active"], [row[:3] for row in policy["locked"]]),
            "metadata is neither the complete current default/native nor all-features registry domain")
    return active


def _absolute_path(value):
    require(type(value) is str and PurePosixPath(value).is_absolute()
            and str(PurePosixPath(value)) == value and ".." not in PurePosixPath(value).parts,
            "captured registry location is not canonical absolute syntax")
    return PurePosixPath(value)


def _admit_snapshot_shape(value):
    fields = {"schema", "lock", "cargo_home", "registry_source_root",
              "locked_registry_packages", "active_registry_packages",
              "materialized_registry_packages", "current_registry_sha256",
              "active_registry_sha256", "current_registry_authority",
              "packages", "read_only", "compiled_registry_sources_qualified"}
    require(type(value) is dict and set(value) == fields and value["schema"] == SCHEMA,
            "missing, foreign or historically relabelled current registry snapshot")


def _admit_snapshot(value, policy, *, active_profile="default"):
    """Validate data against an already verified, complete current authority."""
    _admit_snapshot_shape(value)
    require(active_profile in ("default", "all"), "unreviewed active registry profile")
    active = policy["default_active"] if active_profile == "default" else [row[:3] for row in policy["locked"]]
    require(type(value["locked_registry_packages"]) is int and value["locked_registry_packages"] == 162
            and type(value["active_registry_packages"]) is int and value["active_registry_packages"] == len(active)
            and value["current_registry_sha256"] == CURRENT_REGISTRY_SHA256
            and value["active_registry_sha256"] == digest(active)
            and value["current_registry_authority"] == policy["declaration"]
            and value["read_only"] is True and value["compiled_registry_sources_qualified"] is False,
            "current registry authority, identities or qualification scope differs")
    lock = value["lock"]
    expected_lock = policy["declaration"]["lock"]
    require(type(lock) is dict and set(lock) == {"path", "bytes", "sha256", "executable"}
            and {key: lock[key] for key in ("bytes", "sha256")} ==
                {key: expected_lock[key] for key in ("bytes", "sha256")}
            and lock["executable"] is False,
            "current registry lock identity differs")
    _absolute_path(lock["path"])
    home = _absolute_path(value["cargo_home"])
    source_root = home / "registry/src" / REGISTRY_DIRECTORY
    require(value["registry_source_root"] == str(source_root), "registry source location was redirected")
    packages = value["packages"]
    labels = {name + "-" + version: (name, version, source) for name, version, source, _ in policy["locked"]}
    require(type(packages) is dict and set(packages) == set(labels),
            "complete current package capture roster differs")
    active = set(active)
    for label, key in labels.items():
        package = packages[label]
        require(type(package) is dict and type(package.get("active")) is bool
                and package["active"] is (key in active)
                and type(package.get("present")) is bool
                and (package["present"] or not package["active"])
                and package.get("cargo_checksum_manifest_trusted") is False,
                "current active/materialized package domain differs: " + label)
        archive = package["archive"]
        expected = policy["archives"][label + ".crate"]
        require(type(archive) is dict and set(archive) == {"path", "bytes", "sha256", "executable"}
                and type(archive["bytes"]) is int
                and {key: archive[key] for key in ("bytes", "sha256")} == expected
                and type(archive["executable"]) is bool,
                "current official archive identity differs: " + label)
        require(archive["path"] == str(home / "registry/cache" / REGISTRY_DIRECTORY / (label + ".crate"))
                and package["source"] == str(source_root / label),
                "current archive/source location was redirected: " + label)
    require(type(value["materialized_registry_packages"]) is int
            and value["materialized_registry_packages"] == sum(row["present"] for row in packages.values()),
            "materialized package denominator differs")
    return value


def admit_snapshot(value, root=ROOT, *, active_profile="default"):
    """Replay the exact current receipt domain with the genuine V63 authority."""
    _admit_snapshot_shape(value)
    return _admit_snapshot(value, current_policy(root), active_profile=active_profile)


def snapshot(root, cargo_home, metadata):
    """Apply the current finite identities with every original physical check."""
    root, cargo_home = Path(root), Path(cargo_home)
    canonical(root, directory=True)
    canonical(cargo_home, directory=True)
    policy = current_policy(root)
    lock_path = root / "trillionnium/Cargo.lock"
    lock_before = file_identity(lock_path)
    require(lock_before["executable"] is False, "current lock has an executable mode")
    rows = admit_lock(lock_path.read_bytes(), policy)
    active = admit_active(metadata, policy)
    active_set = set(active)
    cache_root = cargo_home / "registry/cache" / REGISTRY_DIRECTORY
    source_root = cargo_home / "registry/src" / REGISTRY_DIRECTORY
    canonical(cache_root, directory=True)
    canonical(source_root, directory=True)
    labels = {name + "-" + version for name, version, _, _ in rows}
    actual_labels = {path.name for path in source_root.iterdir()}
    require(actual_labels <= labels, "unlocked package appeared in actual registry sources")
    for package in metadata["packages"]:
        if package["source"] is not None:
            expected = source_root / (package["name"] + "-" + package["version"]) / "Cargo.toml"
            require(package["manifest_path"] == str(expected), "metadata selected another actual source root")
    packages = {}
    for name, version, source, checksum in rows:
        label = name + "-" + version
        packages[label] = audit_package(cache_root / (label + ".crate"), source_root / label,
                                        label, checksum, active=(name, version, source) in active_set)
        require({key: packages[label]["archive"][key] for key in ("bytes", "sha256")} ==
                policy["archives"][label + ".crate"], "official archive differs from complete V63 authority: " + label)
    require(file_identity(lock_path) == lock_before, "lock changed during source capture")
    require({path.name for path in source_root.iterdir()} == actual_labels,
            "actual package roster changed during capture")
    require(current_policy(root) == policy, "complete current registry authority interval changed")
    return {
        "schema": SCHEMA,
        "lock": {"path": str(lock_path), **lock_before},
        "cargo_home": str(cargo_home), "registry_source_root": str(source_root),
        "locked_registry_packages": 162, "active_registry_packages": len(active),
        "materialized_registry_packages": sum(row["present"] for row in packages.values()),
        "current_registry_sha256": CURRENT_REGISTRY_SHA256,
        "active_registry_sha256": digest(active),
        "current_registry_authority": policy["declaration"],
        "packages": packages, "read_only": True,
        "compiled_registry_sources_qualified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--cargo-home", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    args = parser.parse_args()
    value = snapshot(args.root, args.cargo_home, json.loads(args.metadata.read_bytes()))
    admit_snapshot(value, args.root, active_profile="all" if value["active_registry_packages"] == 162 else "default")
    print(json.dumps(value, sort_keys=True))


if __name__ == "__main__":
    main()
