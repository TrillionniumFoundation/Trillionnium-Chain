"""Run actual process ownership and complete-original/native reaper comparisons."""
from __future__ import annotations

import argparse
import errno
import json
import os
from pathlib import Path
import struct
import subprocess
import time

from hia.platform.build import new_output, inspect_executable
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current, PROFILES
from hia.platform.worker_descendant_reap import build as native_build
from hia.platform.worker_descendant_reap.contract import (
    BORROWED_ENTRY, BORROWED_RELEASE, BUILD_INPUTS, validate_image, digest,
)
from hia.platform.worker_descendant_reap.original import compile_original, ROOT

HERE = Path(__file__).resolve().parent
QUALIFICATION_INPUTS = (
    "rust-toolchain.toml", "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs",
    "hia/platform/worker_descendant_reap/qualify.py",
    "hia/platform/worker_descendant_reap/original.py",
    "hia/platform/worker_descendant_reap/rust_reference.rs",
    "hia/platform/worker_subreaper_install/original.py",
    "hia/tests/test_worker_proc_identity.py", "hia/tests/native_support.py",
    "hia/tests/test_worker_descendant_reap.py",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def prepared_image(directory):
    directory = Path(directory)
    selected_libc = current_profile()
    raw = (directory / "worker-descendant-reap.elf").read_bytes()
    validate_image(raw, profile=selected_libc["profile"])
    proof = json.loads((directory / "build.json").read_bytes())
    require(proof.get("libc_profile") == selected_libc
            and proof.get("snapshot", {}).get("libc_profile") == selected_libc,
            "Transferred reaper libc profile differs")
    artifacts = {}
    for profile_name in PROFILES:
        variant = (directory / (profile_name + ".elf")).read_bytes()
        validate_image(variant, profile=profile_name)
        artifacts[profile_name] = {"bytes": len(variant), "sha256": digest(variant),
                                   "elf": inspect_executable(variant)}
    require(proof.get("profile_images") == artifacts
            and proof.get("artifact") == artifacts[selected_libc["profile"]],
            "Transferred reaper profile image roster differs")
    require(proof.get("schema") == "trnm.worker-descendant-reap-build.v1"
            and proof.get("status") == "PASS"
            and proof.get("borrowed_entry_offset") == BORROWED_ENTRY
            and proof.get("borrowed_release_offset") == BORROWED_RELEASE
            and proof.get("emitter_atomic_refusals") == 9
            and proof.get("runtime_host_language") is False
            and proof.get("runtime_accepts_proc_bytes_or_child_list") is False
            and proof.get("whole_worker_native") is False
            and proof.get("production_activation") is False,
            "Transferred reaper call contract differs")
    required = set(BUILD_INPUTS)
    from hia.platform.worker_child_snapshot.contract import REQUIRED_NATIVE_INPUTS
    from hia.platform.worker_proc_identity.build import BUILD_INPUTS as READER_INPUTS
    required.update(REQUIRED_NATIVE_INPUTS)
    required.update(READER_INPUTS)
    required.update(("platform/worker_proc_identity/emitter.hepta", "src/worker_agent/proc_identity.hepta"))
    rows = proof.get("source_inputs", {})
    require(set(rows) == required, "Transferred reaper source closure differs")
    for name, expected in rows.items():
        path = ROOT / "hia" / name
        require(not path.is_symlink() and path.is_file() and digest(path.read_bytes()) == expected,
                "Transferred reaper source changed: " + name)
    require(proof["artifact"]["sha256"] == digest(raw) and proof["artifact"]["bytes"] == len(raw),
            "Transferred reaper artifact report differs")
    require_current(selected_libc)
    return raw, proof


def filter_wire(kind, error):
    # Actual seccomp errno injection in an owned disposable fixture. No memory,
    # registers, returned success, PID list or claimed proc bytes are supplied.
    allow = (6, 0, 0, 0x7FFF0000)
    denied = (6, 0, 0, 0x50000 | error)
    if kind == "proc-read":
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 0), (0x20, 0, 0, 16),
                (0x35, 0, 1, 3), denied, allow]
    elif kind in ("proc-open", "directory-open"):
        # O_DIRECTORY distinguishes proc files from the real directory owners.
        jt, jf = (1, 0) if kind == "proc-open" else (0, 1)
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 257), (0x20, 0, 0, 32),
                (0x45, jt, jf, 0x10000), denied, allow]
    elif kind in ("leader-wait", "child-wait"):
        target = 1 if kind == "leader-wait" else 3
        rows = [(0x20, 0, 0, 0), (0x15, 0, 3, 247), (0x20, 0, 0, 16),
                (0x15, 0, 1, target), denied, allow]
    else:
        number = {"pidfd": 434, "getdents": 217}[kind]
        rows = [(0x20, 0, 0, 0), (0x15, 0, 1, number), denied, allow]
    return b"".join(struct.pack("<HBBI", *row) for row in rows)


def run_case(executable, directory, backend, scenario, filter_path, budget):
    command = [str(executable), backend, scenario, str(filter_path), str(budget)]
    started = time.monotonic()
    result = subprocess.run(command, capture_output=True, timeout=5)
    (directory / (backend + ".stdout.raw")).write_bytes(result.stdout)
    (directory / (backend + ".stderr.raw")).write_bytes(result.stderr)
    (directory / (backend + ".command.json")).write_text(json.dumps(
        {"argv": command, "exit_code": result.returncode, "wall_seconds": time.monotonic()-started},
        indent=2)+"\n")
    require(result.returncode == 0, "Actual reaper fixture failed; retained " + str(directory))
    row = json.loads(result.stdout)
    require(row["backend"] == backend and row["scenario"] == scenario and row["released"],
            "Wrong actual reaper fixture response")
    require(row["before_fds"] == row["after_fds"], "Actual reaper leaked a descriptor")
    require(row["leader_waitable"] and row["unrelated_waitable"],
            "Actual reaper consumed the pinned leader or a foreign child")
    if backend == "native":
        raw = bytes.fromhex(row["native_hex"])
        require(len(raw) == 128 and raw[:8] == b"WDRP0001" and raw[28:32] == bytes(4)
                and raw[116:128] == bytes(12), "Malformed native reaper observation")
        category, detail, stage, group, owner = struct.unpack_from("<IIIII", raw, 8)
        deadline, last_clock, scans, retries, reads, opens, reaped, waits = struct.unpack_from("<8Q", raw, 32)
        require((category, detail, group, deadline) == (row["category"], row["detail"], row["group"], row["deadline_ns"])
                and owner > 0 and scans >= 1 and reads >= 1, "Native reaper context differs")
        require(reaped == row["children_reaped"], "Native reap count differs from actual surviving wait authority")
        if category == 0:
            require(stage == 9 and waits >= 1, "Native success skipped complete final scan")
        row["native"] = {"stage": stage, "owner": owner, "last_clock_ns": last_clock,
                         "scans": scans, "retries": retries, "identity_reads": reads,
                         "pidfd_opens": opens, "children_reaped": reaped, "wait_calls": waits}
    return row


def qualify(output, *, prepared=None):
    selected_libc = current_profile()
    output = new_output(Path(output))
    host_probe = Path("/proc/self/task") / str(os.getpid()) / "children"
    probe = {"pid": os.getpid(), "children_path": str(host_probe), "exists": host_probe.is_file()}
    (output / "host-probe.json").write_text(json.dumps(probe, indent=2)+"\n")
    require(probe["exists"], "Actual procfs children files required; no substituted snapshot is admitted")
    captures = {name: digest((ROOT / name).read_bytes()) for name in QUALIFICATION_INPUTS}
    if prepared:
        image, build = prepared_image(prepared)
        image_path = Path(prepared) / "worker-descendant-reap.elf"
    else:
        image_path, build = native_build.build(output / "native")
        image = image_path.read_bytes()
    for name, value in build["source_inputs"].items():
        captures["hia/" + name] = value
    oracle_directory = output / "original"
    oracle_directory.mkdir()
    executable, original = compile_original(oracle_directory, image)
    require(build.get("libc_profile") == original.get("libc_profile") == selected_libc,
            "Original/native descendant libc profile differs")
    rows = []
    scenarios = [(name, "-", None, 0, 1_000_000_000) for name in
                 ("missing", "self", "wrong-group", "leader-only", "expired", "one-adopted", "four-adopted", "foreign-child")]
    scenarios += [("live-leader", "-", None, 0, 40_000_000),
                  ("live-adopted", "-", None, 0, 40_000_000),
                  ("missing", "expired-missing", None, 0, 0),
                  ("self", "expired-foreign", None, 0, 0)]
    faults = [("proc-open", errno.ENOENT), ("proc-open", errno.EACCES),
              ("proc-read", errno.EACCES), ("proc-read", errno.ESRCH),
              ("pidfd", errno.EACCES), ("pidfd", errno.ESRCH), ("pidfd", errno.EINTR),
              ("leader-wait", errno.ECHILD), ("leader-wait", errno.EINTR),
              ("child-wait", errno.ECHILD), ("child-wait", errno.EINTR),
              ("getdents", errno.EINTR)]
    scenarios += [("four-adopted", f"{kind}-{error}", kind, error, 40_000_000) for kind, error in faults]
    compare = ("category", "detail", "leader_waitable", "children_reaped", "unrelated_waitable", "released")
    for index, (scenario, label, kind, error, budget) in enumerate(scenarios):
        name = scenario if label == "-" else label
        directory = output / f"{index:02d}-{name}"
        directory.mkdir()
        filter_path = "-"
        if kind:
            filter_path = directory / "actual-filter.bin"
            filter_path.write_bytes(filter_wire(kind, error))
        pair = {backend: run_case(executable, directory, backend, scenario, filter_path, budget)
                for backend in ("original", "native")}
        require(all(pair["original"][key] == pair["native"][key] for key in compare),
                "Complete original/native reaper differs: " + name)
        if kind == "proc-read" and error == errno.ESRCH:
            require(pair["native"]["native"]["retries"] > 0, "Actual proc ESRCH did not rescan")
        if kind == "pidfd":
            require(pair["native"]["native"]["retries"] == 0, "Typed pidfd errno was incorrectly retried")
        if name in ("leader-only", "one-adopted", "four-adopted", "foreign-child"):
            require(pair["native"]["category"] == 0, "Actual positive cleanup did not finish")
        rows.append({"name": name, "same_original_result": True, **pair})
        (output / "completed.json").write_text(json.dumps(rows, indent=2, sort_keys=True)+"\n")
    protocol = []
    for label, payload, extra, expected_exit, size in (
            ("eof", b"", [], 0, 0), ("arguments", b"", ["extra"], 64, 0),
            ("short", b"\1", [], 64, 0), ("bad-command", bytes(13), [], 64, 0),
            ("zero-group", struct.pack("<BIQ", 1, 0, 0), [], 64, 0),
            ("wide-group", struct.pack("<BIQ", 1, 2**31, 0), [], 64, 0),
            ("missing", struct.pack("<BIQ", 1, 2**31-1, 0), [], 0, 128),
            ("retained-prefix", struct.pack("<BIQ", 1, 2**31-1, 0)+b"\1", [], 64, 128),
            ("repeated", struct.pack("<BIQ", 1, 2**31-1, 0)*16, [], 0, 128*16)):
        result = subprocess.run([str(image_path), *extra], input=payload, capture_output=True, timeout=3)
        (output / ("protocol-"+label+".stdout.raw")).write_bytes(result.stdout)
        (output / ("protocol-"+label+".stderr.raw")).write_bytes(result.stderr)
        require(result.returncode == expected_exit and len(result.stdout) == size and not result.stderr,
                "Normal native reaper protocol differs: " + label)
        for offset in range(0, size, 128):
            require(result.stdout[offset:offset+8] == b"WDRP0001"
                    and struct.unpack_from("<II", result.stdout, offset+8) == (5, 16),
                    "Normal reaper accepted an absent leader")
        protocol.append({"name": label, "exit_code": result.returncode, "stdout_bytes": size})
    require(all(not (ROOT / name).is_symlink() and digest((ROOT / name).read_bytes()) == value
                for name, value in captures.items()), "Reaper source changed during complete qualification")
    require_current(selected_libc)
    validate_image(image_path.read_bytes(), profile=selected_libc["profile"])
    require(digest(executable.read_bytes()) == original["executable_sha256"], "Original executable changed")
    report = {"schema": "trnm.worker-descendant-reap-qualification.v1", "status": "PASS",
              "source_inputs": captures, "build": build, "original": original,
              "libc_profile": selected_libc,
              "observations": rows, "observation_count": len(rows), "protocol": protocol,
              "protocol_count": len(protocol), "original_bodies_unchanged": True,
              "ordinary_elf_executed": True, "actual_owned_children_reaped": True,
              "foreign_children_and_leaders_preserved": True, "runtime_host_language": False,
              "whole_worker_native": False, "production_activation": False}
    (output / "qualification.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--prepared", type=Path)
    args = parser.parse_args()
    proof = qualify(args.output, prepared=args.prepared)
    print(json.dumps({k: proof[k] for k in ("status", "observation_count", "protocol_count")}))


if __name__ == "__main__":
    main()
