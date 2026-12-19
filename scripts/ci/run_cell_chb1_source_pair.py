#!/usr/bin/env python3
"""Recovered R1: route a frozen CHB1 donor without widening qualification.

This is a newly reconstructed candidate. It does not inherit the unavailable
cloud patch hashes, tests, independent review, or any hosted native result.
The unchanged held-link driver keeps the current hosted-head check through
run.__kwdefaults__["cwd"], while only its explicit ROOT is routed to the donor.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

DONOR_HEAD = "906e6320803fc3218f0f3b87de4d1c714873b2c4"
DONOR_TREE = "c9df86bc4c6fbde2b955077727c21fd0f465229e"
RUST_TREE = "738781c06b435f19267409b39bbda6eefcc90ca3"
DRIVER = "hia/tests/cell_host_research_frame_held_link.py"
DRIVER_SHA256 = "c75cd8c8694d4472e1b08119371c19bdc04aea5b8a41f05c62d83058faafb74e"
BINDING = "hia/qualification/compiler-binding.json"
BINDING_SHA256 = "06d76a266bfe06b9cbef4bc4d58cc956e1e9fb94d1ae992e2338834572a67636"
CURRENT_INPUTS = (
    DRIVER, BINDING,
    "hia/tests/test_da_cell_adoption_transition.py",
    "hia/tests/cell_host_research_frame_probe.py",
    "hia/tests/rust_da_cell_host_research_frame_held_link.rs",
    "hia/tests/rust_da_cell_host_research_frame_static_bridge.rs",
    "hia/src/data_availability/cell_host_research_frame.hepta",
    "hia/tools/toolchain.py",
    "hia/platform/bench/main_build.py",
)
BUILD_INPUTS = (
    "config/pon/work-profile-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-complete-version-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-dependency-closure-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-model-root-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-storage-owner-vectors-v1.json",
    "formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json",
    "formal/pon-nakamoto-v1/vectors/cell-version-retention-v3.json",
    "formal/pon-nakamoto-v1/vectors/cell-discovery-epoch-v3.json",
    "tests/fixtures/cell-content-graph-v3/vectors.json",
)
PRODUCERS = (
    "scripts/ci/run_cell_chb1_source_pair.py",
    "scripts/ci/test_cell_chb1_source_pair.py",
    ".github/workflows/cell-chb1-native-receiver-diagnostic.yml",
)
_MISSING = object()


def canonical_root(value):
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts or str(path) != str(value):
        raise ValueError("Expected canonical absolute source root")
    if any(item.is_symlink() for item in (path, *path.parents)) or not path.is_dir():
        raise ValueError("Linked or missing source root")
    return path


def git(root, *args):
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *map(str, args)],
        check=False, capture_output=True, timeout=45,
        env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
    )
    if result.returncode:
        raise ValueError("Git source check failed: " + result.stderr.decode(errors="replace")[-4000:])
    return result.stdout


def checkout(value, expected_head):
    if re.fullmatch("[0-9a-f]{40}", expected_head) is None:
        raise ValueError("Expected complete source HEAD")
    root = canonical_root(value)
    if Path(git(root, "rev-parse", "--show-toplevel").decode().strip()) != root:
        raise ValueError("Source root is not checkout top level")
    actual = git(root, "rev-parse", "HEAD").decode().strip()
    if actual != expected_head:
        raise ValueError("Wrong source HEAD")
    if git(root, "for-each-ref", "--format=%(refname)", "refs/replace").strip():
        raise ValueError("Replacement refs are not admitted")
    grafts = Path(git(root, "rev-parse", "--git-path", "info/grafts").decode().strip())
    if not grafts.is_absolute():
        grafts = root / grafts
    if grafts.exists() or grafts.is_symlink():
        raise ValueError("Grafts are not admitted")
    if git(root, "status", "--porcelain", "--untracked-files=no").strip():
        raise ValueError("Tracked source is not clean")
    return root, git(root, "rev-parse", "HEAD^{tree}").decode().strip()


def source_file(root, name, expected_sha256=None):
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name:
        raise ValueError("Noncanonical source member")
    path = root / relative
    if any(item.is_symlink() for item in (path, *path.parents)) or not path.is_file():
        raise ValueError("Linked or missing source member")
    metadata = git(root, "ls-tree", "HEAD", "--", name).decode().rstrip("\n")
    fields = metadata.split(None, 3)
    if len(fields) != 4 or fields[0] not in ("100644", "100755") or fields[1] != "blob" or fields[3] != name:
        raise ValueError("Source member is not one committed regular blob")
    raw = path.read_bytes()
    if raw != git(root, "show", "HEAD:" + name):
        raise ValueError("Physical source differs from committed bytes")
    actual = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and actual != expected_sha256:
        raise ValueError("Frozen source pin differs")
    return {"git_blob": fields[2], "sha256": actual, "bytes": len(raw)}


def bind_sources(current_value, donor_value, current_head):
    current, current_tree = checkout(current_value, current_head)
    donor, donor_tree = checkout(donor_value, DONOR_HEAD)
    if current == donor or current in donor.parents or donor in current.parents:
        raise ValueError("Current and donor must be separate nonnested checkouts")
    if donor_tree != DONOR_TREE or git(donor, "rev-parse", "HEAD:trillionnium").decode().strip() != RUST_TREE:
        raise ValueError("Wrong frozen donor tree")
    current_files = {}
    for name in (*CURRENT_INPUTS, *PRODUCERS):
        pin = DRIVER_SHA256 if name == DRIVER else BINDING_SHA256 if name == BINDING else None
        current_files[name] = source_file(current, name, pin)
    donor_files = {BINDING: source_file(donor, BINDING, BINDING_SHA256)}
    for name in BUILD_INPUTS:
        donor_files[name] = source_file(donor, name)
    return {
        "schema": "trnm.chb1.source-pair.recovered-r1",
        "current": {"root": str(current), "head": current_head, "tree": current_tree, "files": current_files},
        "donor": {"root": str(donor), "head": DONOR_HEAD, "tree": donor_tree,
                  "rust_tree": RUST_TREE, "files": donor_files},
    }


def _load_driver():
    return importlib.import_module("hia.tests.cell_host_research_frame_held_link")


def invoke_driver(current, donor, hosted):
    """Restore the explicitly scoped path, argv, ROOT and environment state."""
    path_object, path_contents = sys.path, sys.path[:]
    argv_object, argv_contents = sys.argv, sys.argv[:]
    saved_env = {key: os.environ.get(key, _MISSING)
                 for key in ("GIT_NO_REPLACE_OBJECTS", "CARGO_ENCODED_RUSTFLAGS")}
    entry, previous_root = None, _MISSING
    try:
        sys.path.insert(0, str(current))
        entry = _load_driver()
        previous_root = entry.ROOT
        if (Path(entry.__file__).resolve() != current / DRIVER
                or entry.ROOT != current or entry.RUST_TREE != RUST_TREE
                or entry.run.__kwdefaults__.get("cwd") != current):
            raise ValueError("Imported driver does not retain current hosted identity")
        entry.ROOT = donor
        os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
        sys.argv = [str(current / DRIVER)] + (["--hosted-receiver"] if hosted else [])
        entry.main()
    finally:
        if entry is not None and previous_root is not _MISSING:
            entry.ROOT = previous_root
        sys.path = path_object
        sys.path[:] = path_contents
        sys.argv = argv_object
        sys.argv[:] = argv_contents
        for key, value in saved_env.items():
            if value is _MISSING:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current", required=True)
    parser.add_argument("--donor", required=True)
    parser.add_argument("--expected-current-head", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--hosted-receiver", action="store_true")
    args = parser.parse_args(argv)
    current, donor = canonical_root(args.current), canonical_root(args.donor)
    before = bind_sources(str(current), str(donor), args.expected_current_head)
    output = Path(args.output)
    if not output.is_absolute() or output.exists() or output.is_symlink():
        raise ValueError("Receipt must use a new absolute output file")
    parent = canonical_root(str(output.parent))
    if any(root == parent or root in parent.parents for root in (current, donor)):
        raise ValueError("Receipt must be outside both source checkouts")
    try:
        invoke_driver(current, donor, args.hosted_receiver)
    finally:
        after = bind_sources(str(current), str(donor), args.expected_current_head)
        if before != after:
            raise ValueError("Source pair changed during diagnostic")
    record = {**before, "status": "PASS_HISTORICAL_DIAGNOSTIC_ONLY",
              "hosted_receiver_requested": args.hosted_receiver,
              "run_id": os.environ.get("GITHUB_RUN_ID"),
              "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
              "current_rust_native_qualified": False, "whole_chain_gate": False,
              "recovered_candidate": True}
    with output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    main()
