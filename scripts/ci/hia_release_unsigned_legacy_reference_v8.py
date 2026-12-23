#!/usr/bin/env python3
"""Inspect the real historical reference in a fresh historical import process.

This additive bridge owns only the cross-process receipt. The original
reference checker and its source/tool/registry checks run byte for byte from
the genuine donor checkout. No current module is injected into that process.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
OWN = "scripts/ci/hia_release_unsigned_legacy_reference_v8.py"
DONOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
ORIGINAL = "017149cc83a910426d39eda5f1e63e515c7e8e2f"
SCHEMA = "trnm.release-unsigned-historical-reference-snapshot.v8"
PINS = {
    "scripts/ci/hia_exact_ci_inputs.py": {
        "bytes": 21176, "sha256": "6258dfafe4cb04eff073b6bf374a34d3c66aa69186f56af27c7eb72ce1cdf7bc"},
    "scripts/ci/hia_release_unsigned_full_v1.py": {
        "bytes": 20977, "sha256": "9f20ed571ac3424bc4218da3dafe430464e572e32ad4f8961e2dc3e294db2c4f"},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    digest, count = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for raw in iter(lambda: stream.read(1 << 20), b""):
            digest.update(raw)
            count += len(raw)
    return {"bytes": count, "sha256": digest.hexdigest()}


def save_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True) + "\n")


def git(root, *arguments):
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1",
           "GIT_OPTIONAL_LOCKS": "0"}
    return subprocess.check_output(
        ["/usr/bin/git", "--no-replace-objects", *map(str, arguments)],
        cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)


def load_exact(name, path, expected):
    require(identity(path) == expected and not Path(path).is_symlink(),
            "Historical checker bytes differ: " + str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "Historical checker is missing")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(Path(module.__file__).resolve(strict=True) == path,
            "Historical checker resolved to another file")
    return module


def check_source_interval(before, after, bridge, bridge_identity, donor, pins):
    require(before == after and identity(bridge) == bridge_identity
            and all(identity(donor / name) == wanted for name, wanted in pins.items()),
            "Historical source or bridge changed through reference observation")


def observe(args):
    root, donor, reference = (Path(p).resolve(strict=True)
                              for p in (args.root, args.donor, args.reference))
    record = Path(args.record).resolve()
    require(root == ROOT and Path(__file__).resolve(strict=True) == root / OWN,
            "Run the actual committed V8 bridge from its current source owner")
    require(re.fullmatch(r"[0-9a-f]{40}", args.expected_head) is not None
            and git(root, "rev-parse", "HEAD").decode().strip() == args.expected_head,
            "Current bridge does not belong to the selected commit")
    require(root != donor and not root.is_relative_to(donor) and not donor.is_relative_to(root),
            "Current and historical source roots must remain distinct")
    require(not record.exists() and record.parent.is_dir()
            and all(not record.is_relative_to(p) and not reference.is_relative_to(p)
                    for p in (root, donor)), "Use fresh evidence outside both source roots")
    require(re.fullmatch(r"[a-z0-9-]+", args.label) is not None,
            "Noncanonical historical snapshot label")
    require(git(donor, "rev-parse", "HEAD").decode().strip() == DONOR
            and git(donor, "cat-file", "-t", ORIGINAL) == b"commit\n",
            "Historical reference owner or original commit differs")
    raw = (root / OWN).read_bytes()
    require(raw == git(root, "show", args.expected_head + ":" + OWN),
            "Bridge source differs from its actual Git commit")
    bridge_before = identity(root / OWN)
    before_path = record.with_name(record.stem + "-source-before.json")
    after_path = record.with_name(record.stem + "-source-after.json")
    result = {
        "schema": SCHEMA, "status": "FAIL", "current_root": str(root),
        "current_head": args.expected_head, "historical_root": str(donor),
        "historical_head": DONOR, "original_commit": ORIGINAL,
        "current_relabelled_as_historical": False, "old_module_globals_modified": False,
        "signature_approval": False, "whole_crate_qualified": False,
        "production_activation": False, "source_unchanged": False,
        "bridge": bridge_before,
    }
    try:
        # This process has not imported the current hia package. These are real
        # historical paths, not aliases, source exports, or rewritten modules.
        require(not any(name == "hia" or name.startswith("hia.") for name in sys.modules),
                "Historical process already imported a different HIA source domain")
        sys.path.insert(0, str(donor))
        helper = load_exact("_v8_actual_historical_inputs",
                            donor / "scripts/ci/hia_exact_ci_inputs.py",
                            PINS["scripts/ci/hia_exact_ci_inputs.py"])
        previous = load_exact("_v8_actual_historical_release",
                              donor / "scripts/ci/hia_release_unsigned_full_v1.py",
                              PINS["scripts/ci/hia_release_unsigned_full_v1.py"])
        before = helper.source_snapshot(donor, DONOR)
        save_new(before_path, before)
        snapshot = previous.reference_snapshot(
            donor, reference, ORIGINAL, dict(os.environ), label=args.label)
        after = helper.source_snapshot(donor, DONOR)
        save_new(after_path, after)
        check_source_interval(before, after, root / OWN, bridge_before, donor, PINS)
        result.update(status="PASS", source_unchanged=True, snapshot=snapshot,
                      historical_source_before=identity(before_path),
                      historical_source_after=identity(after_path),
                      historical_checker_sources=PINS)
    except BaseException as error:
        result.update(failure=repr(error), traceback=traceback.format_exc())
    finally:
        save_new(record, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--donor", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--label", required=True)
    result = observe(parser.parse_args())
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
