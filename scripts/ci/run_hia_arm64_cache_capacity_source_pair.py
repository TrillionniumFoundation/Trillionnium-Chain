#!/usr/bin/env python3
"""Run the unchanged ARM64 diagnostic against its genuine original source.

The current producer and the frozen diagnostic have distinct Git identities.
The original report keeps the donor HEAD; this companion receipt never upgrades
that historical Rust oracle to current-graph or whole-Chain qualification.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import hia_arm64_cache_capacity as original

ROOT = Path(__file__).resolve().parents[2]
DONOR = "6be801e92d2748f544cbf8f2ebd50fb0cd07f6c2"
DONOR_TREE = "d15bf0311f4c1cfbd47850e0b4b9e509ec0fd9be"
DIAGNOSTIC = "scripts/ci/hia_arm64_cache_capacity.py"
DIAGNOSTIC_SHA256 = "b7671fa811180a5581c7e94f6333dc705032e81327bb474af4723d6b7141b210"
PRODUCER_FILES = (
    "scripts/ci/run_hia_arm64_cache_capacity_source_pair.py",
    "scripts/ci/test_hia_arm64_cache_capacity_source_pair.py",
    ".github/workflows/hia-arm64-cache-capacity.yml",
)
SUPPORT_FILES = ("hia/tests/__init__.py", "hia/tests/native_support.py")
ABSENT_NAMESPACE_MARKERS = ("hia/__init__.py",)
SCHEMA = "trnm-hia-arm64-cache-capacity-source-pair-v2"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(root, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        stderr=subprocess.PIPE, timeout=30,
    )


def checkout(root, expected_head):
    require(re.fullmatch(r"[0-9a-f]{40}", expected_head) is not None,
            "exact source HEAD required")
    require(root.is_absolute() and not any(p.is_symlink() for p in (root, *root.parents)),
            "actual non-symlink source root required")
    require(Path(git(root, "rev-parse", "--show-toplevel").decode().strip()) == root
            and git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "source root or HEAD mismatch")
    require(not git(root, "for-each-ref", "--format=%(refname)", "refs/replace/").strip(),
            "replacement history is not an original source")
    grafts = Path(git(root, "rev-parse", "--path-format=absolute", "--git-path", "info/grafts")
                  .decode().strip())
    require(not grafts.exists(), "grafted history is not an original source")
    require(not git(root, "status", "--porcelain", "--untracked-files=no").strip(),
            "dirty source checkout")
    return git(root, "rev-parse", "HEAD^{tree}").decode().strip()


def source_file(root, name, expected_sha256=None):
    path = root / name
    entry = git(root, "ls-tree", "-z", "HEAD", "--", name)
    require(re.fullmatch(rb"100(?:644|755) blob [0-9a-f]{40}\t" + re.escape(name.encode())
                         + rb"\0", entry) is not None,
            "source must be a committed regular file: " + name)
    require(path.is_file() and not any(p.is_symlink() for p in (path, *path.parents)),
            "physical source must be regular: " + name)
    raw = path.read_bytes()
    require(raw == git(root, "show", "HEAD:" + name), "physical source changed: " + name)
    digest = hashlib.sha256(raw).hexdigest()
    require(expected_sha256 is None or digest == expected_sha256,
            "original pinned source differs: " + name)
    return digest



def absent_source(root, name):
    # The genuine donor uses a namespace package at hia/. Do not manufacture
    # an initializer or silently accept an untracked one in its place.
    require(not git(root, "ls-tree", "-z", "HEAD", "--", name),
            "namespace marker must be absent from committed tree: " + name)
    path = root / name
    require(not path.exists() and not any(p.is_symlink() for p in (path, *path.parents)),
            "namespace marker must remain physically absent: " + name)
    return {"committed": False, "physical": False}


def snapshot(current, donor, expected_head):
    current, donor = Path(current).absolute(), Path(donor).absolute()
    require(current != donor and not current.is_relative_to(donor)
            and not donor.is_relative_to(current), "distinct non-nested source roots required")
    current_tree = checkout(current, expected_head)
    require(checkout(donor, DONOR) == DONOR_TREE, "wrong original donor tree")
    current_files = {name: source_file(current, name) for name in PRODUCER_FILES}
    current_files[DIAGNOSTIC] = source_file(current, DIAGNOSTIC, DIAGNOSTIC_SHA256)
    donor_files = {DIAGNOSTIC: source_file(donor, DIAGNOSTIC, DIAGNOSTIC_SHA256)}
    for name, sha256 in original.INPUTS.items():
        donor_files[name] = source_file(donor, name, sha256)
        # The HIA program, oracle generator and toolchain lock remain exact.
        # Current Rust bytes are recorded, never relabelled as the old oracle.
        current_files[name] = source_file(
            current, name, sha256 if name.startswith("hia/") else None)
    for name in SUPPORT_FILES:
        donor_files[name] = source_file(donor, name)
    absent_markers = {name: absent_source(donor, name) for name in ABSENT_NAMESPACE_MARKERS}
    return {
        "schema": SCHEMA, "current_head": expected_head, "current_tree": current_tree,
        "original_head": DONOR, "original_tree": DONOR_TREE,
        "current_sha256": current_files, "original_sha256": donor_files,
        "original_absent_namespace_markers": absent_markers,
        "hepta_pin": original.PIN, "target": original.TARGET,
        "current_rust_native_qualified": False, "whole_chain_gate": False,
    }


def diagnostic_command(donor, upstream, output):
    # Separate process: no monkeypatch of the historical checker, generator,
    # Rust paths, source pins, corpus, target checks or report identity.
    return [sys.executable, "-I", "-B", str(donor / DIAGNOSTIC),
            str(donor), str(upstream), str(output), DONOR]


def verify_source_pair(out, before, run_id, attempt):
    path = out / "source-pair.json"
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 32768,
            "invalid source-pair receipt")
    receipt = json.loads(path.read_bytes())
    require(receipt.get("schema") == SCHEMA
            and receipt.get("status") == "PASS_DIAGNOSTIC_ONLY"
            and receipt.get("source_pair") == before
            and receipt.get("run") == run_id and receipt.get("attempt") == attempt
            and receipt.get("current_rust_native_qualified") is False
            and receipt.get("whole_chain_gate") is False,
            "source-pair identity or scope differs")
    original.verify_packet(out, head=DONOR, tree=DONOR_TREE, run_id=run_id, attempt=attempt)
    require(receipt["original_report_sha256"] == original.digest((out / "report.json").read_bytes()),
            "original diagnostic receipt changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--donor", required=True, type=Path)
    parser.add_argument("--hepta", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    donor, upstream, output = (p.absolute() for p in (args.donor, args.hepta, args.output))
    original.require_arm()
    before = snapshot(ROOT, donor, args.expected_head)
    require(output.is_dir() and not any(output.iterdir()), "empty output directory required")
    require(not any(output == p or output.is_relative_to(p) for p in (ROOT, donor, upstream)),
            "evidence output must be outside source checkouts")
    print(json.dumps({"phase": "before", **before}, sort_keys=True), flush=True)
    environment = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1")
    try:
        subprocess.run(diagnostic_command(donor, upstream, output), cwd=donor,
                       env=environment, check=True, timeout=180)
    finally:
        require(snapshot(ROOT, donor, args.expected_head) == before,
                "current/original source pair changed during execution")
    run_id, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    original.verify_packet(output, head=DONOR, tree=DONOR_TREE, run_id=run_id, attempt=attempt)
    receipt = {
        "schema": SCHEMA, "status": "PASS_DIAGNOSTIC_ONLY", "source_pair": before,
        "run": run_id, "attempt": attempt,
        "original_report_sha256": original.digest((output / "report.json").read_bytes()),
        "current_rust_native_qualified": False, "whole_chain_gate": False,
    }
    (output / "source-pair.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    verify_source_pair(output, before, run_id, attempt)
    print(json.dumps({"phase": "after", **receipt}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
