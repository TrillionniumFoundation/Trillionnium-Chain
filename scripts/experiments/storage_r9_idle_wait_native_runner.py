#!/usr/bin/env python3
"""Freeze and run only the explicitly registered normal storage observer.

No cargo, repository-wide CI, cryptographic research or cloud
allocation is executed. Each native process has a fresh identity and directory.
The caller supplies an already validated binary and the runtime cgroup limits.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            value.update(block)
    return value.hexdigest()


def write_new(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def source_manifest(repo):
    prefixes = (
        "trillionnium/crates/trnm-data-availability/",
        "trillionnium/crates/trnm-protocol/",
        "trillionnium/crates/trnm-crypto-primitives/",
    )
    special = {"trillionnium/Cargo.toml", "trillionnium/Cargo.lock", "rust-toolchain.toml"}
    names = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=repo
    ).decode().split("\0")
    rows = []
    for name in sorted(set(names)):
        if name not in special and not name.startswith(prefixes):
            continue
        path = repo / name
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("source manifest requires regular materialized file: " + name)
        rows.append({"path": name, "bytes": path.stat().st_size, "sha256": digest(path)})
    if not rows:
        raise RuntimeError("empty compiled package source manifest")
    return rows


def identity(root):
    repo = root / "repo"
    binary = root / "artifacts/observer-r9-idle-wait"
    return {
        "checkout_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
        "branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=repo, text=True).strip(),
        "source_files": source_manifest(repo),
        "binary": {"path": str(binary), "bytes": binary.stat().st_size, "sha256": digest(binary)},
        "runner_sha256": digest(Path(__file__).resolve()),
        "analysis_files": [
            {"path": name, "bytes": (repo / name).stat().st_size,
             "sha256": digest(repo / name)}
            for name in (
                "scripts/experiments/storage_r9_idle_wait_analyze.py",
                "scripts/experiments/storage_r9_idle_wait_analysis/continuation_r8_independent.py",
                "scripts/experiments/storage_r9_idle_wait_analysis/independent_r7_recompute.py",
                "scripts/experiments/storage_r9_idle_wait_analysis/test_r9_idle_wait_analyze.py",
            )
        ],
    }


def cgroup_state():
    lines = Path("/proc/self/cgroup").read_text().splitlines()
    unified = [line.split(":", 2)[2] for line in lines if line.startswith("0::")]
    if len(unified) != 1:
        raise RuntimeError("expected exactly one unified cgroup")
    base = Path("/sys/fs/cgroup") / unified[0].lstrip("/")
    values = {"path": str(base)}
    for name in ["cpu.max", "memory.max", "memory.events", "cpu.stat", "cpu.pressure", "memory.current"]:
        path = base / name
        values[name] = path.read_text() if path.exists() else None
    quota, period = values["cpu.max"].strip().split()
    if quota == "max" or int(quota) != 2 * int(period):
        raise RuntimeError("runtime did not apply the preregistered two-CPU quota")
    if int(values["memory.max"]) != 4294967296:
        raise RuntimeError("runtime did not apply the preregistered 4 GiB MemoryMax")
    return values


def environment(path):
    return {
        "unix_ns": time.time_ns(),
        "platform": platform.platform(),
        "kernel": list(os.uname()),
        "loadavg": list(os.getloadavg()),
        "affinity": sorted(os.sched_getaffinity(0)),
        "cgroup": cgroup_state(),
        "tmpdir": str(path),
        "tmpdir_st_dev": path.stat().st_dev,
        "filesystem": json.loads(subprocess.check_output(
            ["findmnt", "--json", "--target", str(path), "--output", "TARGET,FSTYPE,MAJ:MIN,SOURCE"], text=True
        )),
    }


def freeze(root, draft_path):
    inputs = root / "inputs"
    inputs.mkdir(exist_ok=True)
    preregistration = json.loads(draft_path.read_text())
    if preregistration["status"] != "DRAFT_NOT_EXECUTED_NOT_FROZEN":
        raise RuntimeError("freeze requires the reviewed draft")
    if preregistration["schema"] != "trnm-storage-r9-idle-wait-preregistration-v1":
        raise RuntimeError("not the registered independent R9 experiment")
    expected_flags = {"L": "legacy", "S": "bounded-sleep", "P": "socket-readiness"}
    if {arm: choice["wait_flag"] for arm, choice in preregistration["arms"].items()} != expected_flags:
        raise RuntimeError("R9 requires exactly the registered L/S/P arms")
    if any(choice["schedule"] != "burst" or choice["quantum"] != 1
           for choice in preregistration["arms"].values()):
        raise RuntimeError("R9 comparison fixes the original Q1 schedule")
    expected_blocks = [
        {"id": "M1", "order": ["L", "S", "P", "P", "S", "L"]},
        {"id": "M2", "order": ["S", "P", "L", "L", "P", "S"]},
        {"id": "M3", "order": ["P", "L", "S", "S", "L", "P"]},
    ]
    if preregistration["main_phase"]["blocks"] != expected_blocks:
        raise RuntimeError("main-phase ordering differs from the registered mirrored blocks")
    if preregistration["observer_sensitivity_phase"]["blocks"] != [
            {"id": "S1", "order": ["L", "S", "P", "P", "S", "L"]}]:
        raise RuntimeError("sensitivity ordering differs from the registered block")
    if (preregistration["main_phase"]["normal_batch_phase_observer"] is not True
            or preregistration["observer_sensitivity_phase"]["normal_batch_phase_observer"] is not False
            or preregistration["execution"]["per_invocation_timeout_seconds"] != 240
            or preregistration["full_matrix"]["observations_per_invocation"] != 36):
        raise RuntimeError("registered observation or time bounds changed")
    frozen_identity = identity(root)
    declared = preregistration["source_base"]
    if (declared["observer_source_commit"] != frozen_identity["checkout_head"]
            or declared["feature_binary_sha256"] != frozen_identity["binary"]["sha256"]):
        raise RuntimeError("exact validated candidate commit and ELF must be reviewed before freeze")
    tmpbase = root / "ext4-r9-idle-wait-tmp-v1"
    tmpbase.mkdir(exist_ok=True)
    runtime = environment(tmpbase)
    filesystems = runtime["filesystem"]["filesystems"]
    if len(filesystems) != 1 or filesystems[0]["fstype"] != "ext4":
        raise RuntimeError("freeze requires the registered ext4 filesystem")
    preregistration["environment_identity"] = {
        "tmpbase": str(tmpbase), "st_dev": runtime["tmpdir_st_dev"],
        "filesystem": runtime["filesystem"],
        "cpu.max": runtime["cgroup"]["cpu.max"], "memory.max": runtime["cgroup"]["memory.max"],
    }
    write_new(inputs / "r9-idle-wait-environment-preflight.json", runtime)
    runs = []
    for phase in ["main_phase", "observer_sensitivity_phase"]:
        for block in preregistration[phase]["blocks"]:
            for slot, arm in enumerate(block["order"], 1):
                choice = preregistration["arms"][arm]
                argv = [frozen_identity["binary"]["path"], "--matched-io-v2",
                        "--idle-wait-v1", choice["wait_flag"]]
                if preregistration[phase]["normal_batch_phase_observer"]:
                    argv.append("--normal-batch-phase-v1")
                runs.append({"id": f"{block['id']}-{slot:02d}-{arm}", "phase": phase,
                             "block": block["id"], "slot": slot, "arm": arm, "argv": argv})
    if len(runs) != 24:
        raise RuntimeError("registered R9 cohort must contain exactly 24 native invocations")
    preregistration["status"] = "FROZEN_BEFORE_FIRST_PERFORMANCE_INVOCATION"
    preregistration["frozen_unix_ns"] = time.time_ns()
    preregistration["runs"] = runs
    preregistration["source_identity"] = frozen_identity
    preregistration["measurement_field_paths"] = {
        "no_progress_round_calls": "service_schedule.largest_round_step_calls_without_network_progress"
    }
    write_new(inputs / "r9-idle-wait-preregistration.json", preregistration)
    write_new(inputs / "r9-idle-wait-source-identity.json", frozen_identity)
    write_new(inputs / "r9-idle-wait-ordered-runs.json", runs)
    print(json.dumps({"frozen": str(inputs / "r9-idle-wait-preregistration.json"),
                      "sha256": digest(inputs / "r9-idle-wait-preregistration.json"),
                      "runs": len(runs), "binary": frozen_identity["binary"]}), flush=True)


def probe_sqlite(pid, tmpdir, expected_device, captures, errors):
    directory = Path(f"/proc/{pid}/fd")
    try:
        entries = list(directory.iterdir())
    except FileNotFoundError:
        return
    for fd in entries:
        if len(captures) >= 64:
            return
        try:
            target = os.readlink(fd)
            if not target.startswith(str(tmpdir) + "/") or ".sqlite" not in target:
                continue
            if target in captures:
                continue
            state = fd.stat()
            captures[target] = {
                "fd": fd.name, "actual_open_path": target, "observed_unix_ns": time.time_ns(),
                "st_dev": state.st_dev, "device_major": os.major(state.st_dev),
                "device_minor": os.minor(state.st_dev),
                "device_matches_preregistered_filesystem": state.st_dev == expected_device,
            }
        except FileNotFoundError:
            continue
        except OSError as error:
            errors.append(type(error).__name__ + ": " + str(error))


def run_one(root, preregistration, run):
    expected = preregistration["source_identity"]
    current = identity(root)
    if current != expected:
        raise RuntimeError("frozen source, binary or runner identity changed before " + run["id"])
    output = root / "evidence/native-r9-idle-wait-v1" / run["id"]
    output.mkdir(parents=True, exist_ok=False)
    tmpdir = root / "ext4-r9-idle-wait-tmp-v1" / run["id"]
    tmpdir.mkdir(parents=True, exist_ok=False)
    before = environment(tmpdir)
    filesystems = before["filesystem"]["filesystems"]
    if (len(filesystems) != 1 or filesystems[0]["fstype"] != "ext4"
            or before["tmpdir_st_dev"] != preregistration["environment_identity"]["st_dev"]):
        raise RuntimeError("expected the same registered native ext4 filesystem and device")
    write_new(output / "identity-before.json", current)
    write_new(output / "environment-before.json", before)
    write_new(output / "execution-input.json", {
        **run, "TMPDIR": str(tmpdir), "expected_observations": 36,
        "outer_timeout_seconds": preregistration["execution"]["per_invocation_timeout_seconds"],
        "timeout_origin": "native process start; never reset by progress or path probe",
        "preregistration_sha256": digest(root / "inputs/r9-idle-wait-preregistration.json"),
    })
    stdout_path = output / "native.stdout.jsonl"
    stderr_path = output / "native.stderr.txt"
    env = os.environ.copy()
    env["TMPDIR"] = str(tmpdir)
    captures = {}
    probe_errors = []
    polls = 0
    timed_out = False
    terminate_at = None
    start_unix_ns = time.time_ns()
    start_monotonic = time.monotonic()
    with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
        child = subprocess.Popen(run["argv"], cwd=root / "repo", env=env,
                                 stdout=stdout, stderr=stderr, start_new_session=True)
        write_new(output / "native-started.json", {
            "pid": child.pid, "start_unix_ns": start_unix_ns, "id": run["id"],
            "launch_is_not_completion": True,
        })
        next_probe = start_monotonic
        while True:
            waited, status, usage = os.wait4(child.pid, os.WNOHANG)
            now = time.monotonic()
            if waited:
                child.returncode = os.waitstatus_to_exitcode(status)
                break
            source_seen = any(Path(name).name == "source.sqlite" for name in captures)
            destination_seen = any(Path(name).name == "destination.sqlite" for name in captures)
            if not (source_seen and destination_seen) and now >= next_probe:
                probe_sqlite(child.pid, tmpdir, before["tmpdir_st_dev"], captures, probe_errors)
                polls += 1
                next_probe = now + 0.1
            timeout = preregistration["execution"]["per_invocation_timeout_seconds"]
            if now - start_monotonic >= timeout and terminate_at is None:
                timed_out = True
                terminate_at = now
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            elif terminate_at is not None and now - terminate_at >= 2:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            time.sleep(0.05)
    end_unix_ns = time.time_ns()
    raw_usage = {name: getattr(usage, name) for name in dir(usage) if name.startswith("ru_")}
    write_new(output / "native-wait4-resources.json", {
        "pid": child.pid, "exit_code": child.returncode, "timed_out": timed_out,
        "start_unix_ns": start_unix_ns, "end_unix_ns": end_unix_ns,
        "monotonic_wall_ns": round((time.monotonic() - start_monotonic) * 1e9),
        "rusage": raw_usage,
    })
    source_seen = any(Path(name).name == "source.sqlite" for name in captures)
    destination_seen = any(Path(name).name == "destination.sqlite" for name in captures)
    paths_complete = (source_seen and destination_seen and not probe_errors
                      and all(row["device_matches_preregistered_filesystem"] for row in captures.values()))
    write_new(output / "actual-tempfile-paths.json", {
        "metadata_only": True, "read_sqlite_contents": False, "poll_interval_seconds": 0.1,
        "polls": polls, "captures": list(captures.values()), "errors": probe_errors,
        "source_observed": source_seen, "destination_observed": destination_seen,
        "complete": paths_complete,
    })
    after = identity(root)
    write_new(output / "identity-after.json", after)
    write_new(output / "environment-after.json", environment(tmpdir))
    rows = []
    parse_errors = []
    for number, line in enumerate(stdout_path.read_text().splitlines(), 1):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as error:
            parse_errors.append({"line": number, "error": str(error)})
    observations = [row for row in rows if row.get("event") == "observation"]
    passed = sum(row.get("observation", {}).get("status") == "PASS_LOCAL_OBSERVATION" for row in observations)
    summary = {
        "id": run["id"], "arm": run["arm"], "phase": run["phase"], "block": run["block"],
        "native_exit_code": child.returncode, "timed_out": timed_out,
        "rows": len(rows), "observations": len(observations), "pass_observations": passed,
        "source_final_records": sum(row.get("event") == "source_final" for row in rows),
        "parse_errors": parse_errors, "identity_unchanged": after == expected,
        "actual_ext4_path_evidence_complete": paths_complete,
        "raw_stdout_sha256": digest(stdout_path), "raw_stderr_sha256": digest(stderr_path),
        "independent_recomputation_required": True, "qualification": "HOLD_NO_GO",
        "default_changed": False,
    }
    write_new(output / "summary.json", summary)
    print(json.dumps(summary), flush=True)
    if after != expected:
        raise RuntimeError("frozen source, binary or runner identity changed during " + run["id"])
    # Failures remain exact members of the planned cohort. They are never
    # replaced with successful reruns; later originally planned runs continue.


def main():
    if len(sys.argv) < 3:
        raise SystemExit("usage: r9_idle_wait_native_runner.py freeze ROOT DRAFT | run-all ROOT | run-one ROOT ID")
    mode = sys.argv[1]
    root = Path(sys.argv[2]).resolve(strict=True)
    if mode == "freeze" and len(sys.argv) == 4:
        freeze(root, Path(sys.argv[3]).resolve(strict=True))
        return
    preregistration = json.loads((root / "inputs/r9-idle-wait-preregistration.json").read_text())
    if preregistration["status"] != "FROZEN_BEFORE_FIRST_PERFORMANCE_INVOCATION":
        raise RuntimeError("not frozen")
    if mode == "run-all" and len(sys.argv) == 3:
        runs = preregistration["runs"]
    elif mode == "run-one" and len(sys.argv) == 4:
        runs = [run for run in preregistration["runs"] if run["id"] == sys.argv[3]]
        if len(runs) != 1:
            raise RuntimeError("unknown registered invocation")
    else:
        raise SystemExit("unsupported exact command")
    for run in runs:
        run_one(root, preregistration, run)


if __name__ == "__main__":
    main()
