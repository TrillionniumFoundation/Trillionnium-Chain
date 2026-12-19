"""Explicit current, frozen HIA, and original Rust domains after Worker integration."""
from __future__ import annotations

import importlib
from pathlib import Path
from hia.platform.release_unsigned_full_v2 import contract as previous

DONOR = previous.DONOR
ORIGINAL = previous.ORIGINAL
RUST_TREE = previous.RUST_TREE
ORIGINAL_CONFIG_TREE = previous.ORIGINAL_CONFIG_TREE
PLATFORM = previous.PLATFORM
NEW_PLATFORM = "hia/platform/release_unsigned_full_v3"
OWN_FILES = (
    NEW_PLATFORM + "/contract.py",
    NEW_PLATFORM + "/current.py",
    NEW_PLATFORM + "/README.md",
    "scripts/ci/hia_release_unsigned_full_v3.py",
    ".github/workflows/release-unsigned-source-pair-v3.yml",
)
RETAINED_V2 = {
    "hia/platform/release_unsigned_full_v2/contract.py": {
        "bytes": 21051, "sha256": "c5656302ee4710ad5b83514d45f34b6a599647d08c0e10d18b68c6ea240241fc"},
    "scripts/ci/hia_release_unsigned_full_v2.py": {
        "bytes": 25810, "sha256": "9b17a0cc71b9ed2b958e11b9cad6cb649fc6e4d081a47b7ce05edf40e1e5173f"},
}

# Reuse only original explicitly parameterized operations. The original V2
# admission remains available unchanged and is never monkeypatched or called
# with a substituted ROOT, tree, return value, or success flag.
require = previous.require
identity = previous.identity
save = previous.save
read = previous.read
canonical = previous.canonical
tooling = previous.tooling
tools_snapshot = previous.tools_snapshot
registry_snapshot = previous.registry_snapshot
graph_admission = previous.graph_admission
save_domains = previous.save_domains


def legacy(root):
    require(Path(previous.__file__).resolve() == root / "hia/platform/release_unsigned_full_v2/contract.py",
            "Retained V2 helper came from another actual checkout")
    for name, expected in RETAINED_V2.items():
        require(identity(root / name) == expected, "Retained V2 source changed: " + name)
    return previous.legacy(root)


def capture_domains(root, donor, expected_head, helper):
    require(root != donor and not root.is_relative_to(donor) and not donor.is_relative_to(root),
            "Producer and HIA donor must be separate actual directories")
    current = helper.source_snapshot(root, expected_head)
    capture = importlib.import_module("hia.platform.worker_private_consumer_v3_qualification.contract")
    require(Path(capture.__file__).resolve()
            == root / "hia/platform/worker_private_consumer_v3_qualification/contract.py",
            "Original parameterized source capture came from another checkout")
    historical = capture.capture(donor, "reference")
    require(historical["context"]["head"] == DONOR, "HIA donor is not its genuine pinned commit")
    require(all(name in current["sources"] for name in OWN_FILES), "V3 source pair driver is not committed")
    for name, expected in RETAINED_V2.items():
        require(current["sources"].get(name) == expected and identity(root / name) == expected,
                "Original V2 guard or suite helper changed")
    relation = previous.frozen_sources(root, donor, current, historical)
    trees = {
        "producer": {name: helper.git(root, "rev-parse", expected_head + ":" + name).decode().strip()
                     for name in ("trillionnium", "config/pon")},
        "donor": {name: helper.git(donor, "rev-parse", DONOR + ":" + name).decode().strip()
                  for name in ("trillionnium", "config/pon")},
        "original": {name: helper.git(root, "rev-parse", ORIGINAL + ":" + name).decode().strip()
                     for name in ("trillionnium", "config/pon")},
    }
    require(helper.git(root, "cat-file", "-t", ORIGINAL) == b"commit\n"
            and trees["donor"]["trillionnium"] == RUST_TREE
            and trees["original"]["trillionnium"] == RUST_TREE
            and trees["original"]["config/pon"] == ORIGINAL_CONFIG_TREE,
            "Genuine original Rust/config or frozen HIA donor provenance differs")
    require(helper.git(root, "rev-parse", DONOR + "^{tree}").decode().strip()
            == historical["context"]["tree"], "HIA donor is not the genuine retained tree")
    delta = helper.git(root, "diff", "--no-ext-diff", "--raw", "--no-abbrev", "--no-renames",
                       ORIGINAL, expected_head, "--", "trillionnium", "config/pon").decode().splitlines()
    return {
        "schema": "trnm.release-unsigned-explicit-source-pair.v3",
        "producer": current, "hia_donor": historical, "relation": relation,
        "rust_domains": trees, "original_rust_commit": ORIGINAL,
        "original_rust_delivery": "unchanged original Git export with complete blob and mode checks",
        "current_rust_delivery": "actual clean committed producer; fresh independent Cargo target",
        "actual_current_delta_from_original": delta,
        "current_rust_tree_equals_original": trees["producer"]["trillionnium"] == RUST_TREE,
        "current_config_relabelled_as_original": False,
        "current_build_relabelled_as_original": False,
        "original_v2_admission_modified": False,
        "qualifier_sources": {name: current["sources"][name] for name in OWN_FILES},
        "retained_v2_sources": RETAINED_V2,
    }
