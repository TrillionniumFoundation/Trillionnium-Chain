#!/usr/bin/env python3
"""Check current two-lock Cargo resolution, not historical Cell qualification.

V1 admits the reviewed ml-dsa 0.1.3 lock pair. The exact historical replay
continues to own its original tree and lock pins. This script checks only
Cargo metadata (default native/fuzz and all native features); it does not
compile, execute or qualify any native, worker, payment or hosted CI lane.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import check_native_cell_successor as historical

ROOT = Path(__file__).resolve().parents[2]
LOCK_SHA256 = {
    "trillionnium": "b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc",
    "tests/fuzz": "0e352e9dece71f0dc5e58d4464216d5e253b4aeeaacf9049b11116dc6b9c3526",
}
GRAPHS = (
    ("native-default", "trillionnium", False, (26, 182)),
    ("fuzz-default", "tests/fuzz", False, (1, 153)),
    ("native-all-features", "trillionnium", True, (26, 187)),
)


def lock_digests():
    observed = {label: hashlib.sha256((ROOT / label / "Cargo.lock").read_bytes()).hexdigest()
                for label in LOCK_SHA256}
    if observed != LOCK_SHA256:
        raise ValueError("current V1 lock identity differs")
    return observed


def check_graph(label, raw, all_features, expected):
    counts = historical.graph_counts(label, raw, all_features=all_features)
    if counts != expected:
        raise ValueError("current V1 graph cardinality differs")
    if historical.check_locked_graph(label, raw, all_features=all_features) != expected[1]:
        raise ValueError("current V1 resolved identities differ")
    return {"workspace_members": counts[0], "resolved_identities": counts[1]}


def check(*, offline=False):
    pins = lock_digests()
    version = subprocess.check_output(["cargo", "--version"], cwd=ROOT, text=True).strip()
    graphs = {}
    for name, label, all_features, expected in GRAPHS:
        argv = ["cargo", "metadata", "--locked", "--format-version", "1",
                "--manifest-path", label + "/Cargo.toml"]
        if all_features:
            argv.append("--all-features")
        if offline:
            argv.append("--offline")
        result = subprocess.run(argv, cwd=ROOT, capture_output=True, check=False, timeout=900)
        if result.returncode:
            raise RuntimeError(f"{name}: cargo metadata exit {result.returncode}: "
                               + result.stderr.decode("utf-8", errors="replace"))
        lock_digests()
        graphs[name] = check_graph(label, result.stdout.decode("utf-8"), all_features, expected)
        graphs[name].update(metadata_sha256=hashlib.sha256(result.stdout).hexdigest(),
                            stderr_sha256=hashlib.sha256(result.stderr).hexdigest())
    lock_digests()
    return {"schema": "current-cargo-graph-v1", "result": "LOCKED_GRAPH_IDENTITIES_MATCH",
            "cargo": version, "offline": offline, "locks": pins, "graphs": graphs,
            "native_controls_executed": False, "historical_ci_qualified": False,
            "hosted_ci": False, "worker_execution_verified": False,
            "payment_authority": False, "production_activation": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="use only Cargo's local cache")
    args = parser.parse_args()
    print(json.dumps(check(offline=args.offline), sort_keys=True))


if __name__ == "__main__":
    main()
