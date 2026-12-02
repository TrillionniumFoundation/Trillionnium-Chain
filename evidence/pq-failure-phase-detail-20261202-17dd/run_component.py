#!/usr/bin/env python3
"""Run only the prepared JSON projection/encoding component on installed Rust 1.95.

Invoke within an owned process group with an external hard timeout. No Node,
transport, CAS, toolchain installation or pressure command is present here.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import tomllib


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component", type=Path)
    parser.add_argument("toolchain_bin", type=Path)
    args = parser.parse_args()
    root = args.component.resolve()
    inputs = json.loads((root / "INPUT.json").read_text())
    for name, identity in inputs["files"].items():
        if digest((root / name).read_bytes()) != identity["sha256"]:
            raise ValueError("component input changed: " + name)
    env = os.environ.copy()
    env.update({"RUSTC": str(args.toolchain_bin / "rustc"),
                "RUSTDOC": str(args.toolchain_bin / "rustdoc"),
                "CARGO_BUILD_JOBS": "1", "CARGO_INCREMENTAL": "0",
                "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_HTTP_TIMEOUT": "10",
                "CARGO_NET_RETRY": "0", "CARGO_REGISTRIES_CRATES_IO_PROTOCOL": "sparse",
                "CARGO_TARGET_DIR": str(root / "target")})
    result = {"schema": "trnm-pq-failure-phase-component-result-v1", "authority": "DENY_ALL",
              "runner_sha256": digest(Path(__file__).read_bytes()), "input": inputs,
              "steps": [], "passed": False, "full_node_compiled": False,
              "child_snapshot_file_owner_executed": False, "native_cas_executed": False,
              "pressure_test_executed": False, "service_qualification": False}

    def step(name, argv):
        started = time.perf_counter_ns()
        with (root / (name + ".stdout")).open("wb") as stdout, (root / (name + ".stderr")).open("wb") as stderr:
            completed = subprocess.run(argv, cwd=root, env=env, stdout=stdout, stderr=stderr)
        row = {"name": name, "argv": argv, "exit_code": completed.returncode,
               "elapsed_ns": time.perf_counter_ns() - started}
        for stream in ("stdout", "stderr"):
            raw = (root / (name + "." + stream)).read_bytes()
            row[stream] = {"bytes": len(raw), "sha256": digest(raw), "text": raw.decode()}
        result["steps"].append(row)
        (root / "RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(json.dumps({"step": name, "exit_code": completed.returncode, "elapsed_ns": row["elapsed_ns"]}), flush=True)
        if completed.returncode:
            raise SystemExit(completed.returncode)
        return row

    compiler = step("compiler", [str(args.toolchain_bin / "rustc"), "--version"])
    if not compiler["stdout"]["text"].startswith("rustc 1.95.0 "):
        raise ValueError("original Rust pin is unavailable")
    cargo = str(args.toolchain_bin / "cargo")
    step("fetch", [cargo, "fetch", "--locked"])
    actual_lock = (root / "Cargo.lock").read_bytes()
    original_packages = {(row["name"], row["version"]): row for row in inputs["original_lock_packages"]}
    for row in tomllib.loads(actual_lock.decode())["package"]:
        if row["name"] == "trnm-pq-failure-phase-component":
            continue
        expected = original_packages.get((row["name"], row["version"]))
        if expected is None or any(row.get(field) != expected[field] for field in ("source", "checksum")):
            raise ValueError("component dependency drifted from original lock")
    result["resolved_lock_sha256"] = digest(actual_lock)
    result["resolved_dependencies_match_original_checksums"] = True
    step("component", [cargo, "test", "--locked", "--offline", "--lib", "--", "--test-threads=1"])
    result["passed"] = True
    (root / "RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
