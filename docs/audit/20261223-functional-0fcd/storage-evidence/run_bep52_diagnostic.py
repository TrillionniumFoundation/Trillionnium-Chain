#!/usr/bin/env python3
"""Unchanged-source BEP52 diagnostic. Writes new evidence; never edits tests."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import time

SOURCE = "8089632b9307882fdade69e20d951bcdcf6d3d15"
TRACKED = [
    "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    "rust-toolchain.toml",
    "trillionnium/crates/trnm-data-availability/Cargo.toml",
    "trillionnium/crates/trnm-data-availability/src",
    "trillionnium/crates/trnm-protocol/Cargo.toml",
    "trillionnium/crates/trnm-protocol/src",
    "trillionnium/crates/trnm-crypto-primitives/Cargo.toml",
    "trillionnium/crates/trnm-crypto-primitives/src",
]


def run_small(args, cwd):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=45)
    return {"exit_code": p.returncode, "stdout": p.stdout, "stderr": p.stderr}


def host_context():
    result = {"captured_unix": time.time(), "cpu_count": os.cpu_count(),
              "allowed_cpus": sorted(os.sched_getaffinity(0))}
    for name in ["loadavg", "pressure/cpu", "pressure/io", "pressure/memory"]:
        path = Path("/proc") / name
        result[name] = path.read_text() if path.exists() else None
    competing = []
    for path in Path("/proc").glob("[0-9]*/comm"):
        try:
            name = path.read_text().strip()
            if name in {"cargo", "rustc"} or name.startswith("trnm_"):
                competing.append({"pid": int(path.parent.name), "comm": name})
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            pass
    result["visible_cargo_rustc_trnm_processes"] = competing
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--threads", type=int)
    p.add_argument("--timeout", type=int, default=600)
    args = p.parse_args()
    root, out = Path(args.root), Path(args.out)
    files = {suffix: Path(str(out) + "." + suffix)
             for suffix in ["stdout", "stderr", "json"]}
    if any(path.exists() for path in files.values()):
        raise SystemExit("refusing to replace retained diagnostic evidence")
    out.parent.mkdir(parents=True, exist_ok=True)
    record = {"schema": "chain-bep52-unchanged-source-diagnostic-v1",
              "source": SOURCE, "started_unix": time.time(),
              "isolation": "libtest thread count only; no claim of exclusive host",
              "checked_source_paths": TRACKED,
              "root": str(root), "output_prefix": str(out)}
    record["head"] = run_small(["git", "rev-parse", "HEAD"], root)
    if record["head"]["stdout"].strip() != SOURCE:
        raise SystemExit("wrong checkout HEAD")
    record["source_before"] = run_small(
        ["git", "diff", "--name-only", SOURCE, "--", *TRACKED], root)
    if record["source_before"]["exit_code"] or record["source_before"]["stdout"]:
        raise SystemExit("changed/missing test or dependency sources")
    record["preflight"] = run_small(["bash", "scripts/project-preflight.sh"], root)
    if record["preflight"]["exit_code"]:
        raise SystemExit("project preflight failed")
    record["toolchain"] = run_small(["rustc", "-Vv"], root)
    record["host_before"] = host_context()
    if record["host_before"]["visible_cargo_rustc_trnm_processes"]:
        record["state"] = "BLOCKED_VISIBLE_COMPETING_CARGO_RUSTC_TRNM"
        files["json"].write_text(json.dumps(record, indent=2) + "\n")
        print(json.dumps(record))
        return 2
    cmd = ["cargo", "test", "--locked", "-p", "trnm-data-availability",
           "--lib", "cell::bep52", "--", "--show-output"]
    if args.threads is not None:
        cmd.append("--test-threads=" + str(args.threads))
    record["cmd"] = cmd
    record["env"] = {key: os.environ.get(key) for key in
                     ["CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "RUST_TEST_THREADS",
                      "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"]}
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    with files["stdout"].open("xb") as stdout, files["stderr"].open("xb") as stderr:
        proc = subprocess.Popen(cmd, cwd=root / "trillionnium", stdout=stdout,
                                stderr=stderr, start_new_session=True)
        record["timed_out"] = False
        try:
            record["exit_code"] = proc.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            record["timed_out"] = True
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                record["exit_code"] = proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                record["exit_code"] = proc.wait()
    record["wall_seconds"] = time.monotonic() - started
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record["child_cpu_seconds"] = {"user": after.ru_utime - before.ru_utime,
                                   "system": after.ru_stime - before.ru_stime}
    record["child_peak_rss_kib"] = after.ru_maxrss
    record["host_after"] = host_context()
    record["source_after"] = run_small(
        ["git", "diff", "--name-only", SOURCE, "--", *TRACKED], root)
    output = files["stdout"].read_text()
    record["test_summary"] = re.findall(r"^test result: .*", output, re.M)
    record["failed_tests"] = re.findall(r"^test (cell::.+?) \.\.\. FAILED$", output, re.M)
    record["observations"] = []
    for line in output.splitlines():
        if line.startswith('{"completion_ns":'):
            record["observations"].append(json.loads(line))
    record["log_files"] = {suffix: {"path": str(files[suffix]),
        "bytes": files[suffix].stat().st_size,
        "sha256": hashlib.sha256(files[suffix].read_bytes()).hexdigest()}
        for suffix in ["stdout", "stderr"]}
    binary = re.findall(r"Running unittests .* \((.*)\)", files["stderr"].read_text())
    record["test_binaries"] = [{"path": name,
        "sha256": hashlib.sha256(Path(name).read_bytes()).hexdigest()} for name in binary]
    record["finished_unix"] = time.time()
    record["state"] = "COMPLETED"
    files["json"].write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
