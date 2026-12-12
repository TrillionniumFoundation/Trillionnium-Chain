"""Actual same-process waits across all three owned submission entry points."""
from pathlib import Path
import fcntl
import json
import os
import subprocess
import time
import traceback
from hia.platform.worker_private_manual_append.concurrency import WAIT_SECONDS, read_line, syscall_observation
from hia.platform.worker_private_automatic_submission import cases as automatic_cases
from . import cases
from .build import identity, save
from .contract import require
from .observe import CHILD_SECONDS, ENVIRONMENT, capture_files, compare_files

KINDS = {0: "raw", 1: "automatic", 2: "typed"}
CASES = (("typed-raw", 2, 0), ("raw-typed", 0, 2),
         ("typed-automatic", 2, 1), ("automatic-typed", 1, 2), ("typed-typed", 2, 2))


def expected_line(kind, number):
    if kind == 0:
        return (b"first-owned-thread" if number == 1 else b"second-owned-thread") + b"\n"
    if kind == 1:
        return automatic_cases.line(automatic_cases.record(salt=automatic_cases.PROPOSED,
            timestamp=cases.SECONDS * 1000 + cases.NANOS // 1000000))
    require(kind == 2, "Unknown typed concurrency operation")
    value = cases.specimen("typed-thread", (b"worker\n", *cases.DEFAULT[1:]), task=9)
    return cases.independent_json(value) + b"\n"


def mutex_role(caller, library, role, directory, first_kind, second_kind):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    root = directory / "fs"; root.mkdir()
    first = root / "first.log"; first.write_bytes(b""); first.chmod(0o600)
    capture_files(directory, "before")
    descriptor = os.open(first, os.O_RDWR | os.O_CLOEXEC)
    fcntl.flock(descriptor, fcntl.LOCK_EX)
    inputs = {str(path): identity(path) for path in (Path(caller), Path(library))}
    argv = [str(caller), str(library), role, str(root), str(first_kind), str(second_kind)]
    start = time.monotonic()
    process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               close_fds=True, env=ENVIRONMENT)
    chunks, controls, failure = [], {}, None
    try:
        line, buffer = read_line(process, b"", chunks, time.monotonic() + WAIT_SECONDS)
        fields = line.split()
        require(fields[:2] == [b"thread", b"1"] and len(fields) == 3, "First typed owner thread missing")
        controls["first_flock"] = syscall_observation(process.pid, int(fields[2]), 73,
                                                      time.monotonic() + WAIT_SECONDS)
        process.stdin.write(b"B"); process.stdin.flush()
        line, buffer = read_line(process, buffer, chunks, time.monotonic() + WAIT_SECONDS)
        fields = line.split()
        require(fields[:2] == [b"thread", b"2"] and len(fields) == 3, "Second typed owner thread missing")
        controls["second_mutex"] = syscall_observation(process.pid, int(fields[2]), 202,
                                                       time.monotonic() + WAIT_SECONDS)
        arguments = controls["second_mutex"]["syscall"].split()
        require(int(arguments[2], 16) & 0x7f in (0, 9), "Typed owner is not in a real mutex futex wait")
        require((root / "second-parent").is_dir() and not (root / "second-parent/journal").exists()
                and first.read_bytes() == b"", "Typed submission bypassed the shared private owner mutex")
        capture_files(directory, "blocked")
        controls.update(parent_created_before_mutex=True, second_file_not_opened=True)
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        controls["released_monotonic"] = time.monotonic()
        remaining = CHILD_SECONDS - (time.monotonic() - start)
        require(remaining > 0, "Typed shared mutex caller exceeded its original deadline")
        stdout, stderr = process.communicate(timeout=remaining)
        stdout = b"".join(chunks) + stdout
    except BaseException:
        failure = traceback.format_exc()
        process.kill(); stdout, stderr = process.communicate(); stdout = b"".join(chunks) + stdout
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN); os.close(descriptor)
    (directory / "stdout.raw").write_bytes(stdout); (directory / "stderr.raw").write_bytes(stderr)
    capture_files(directory, "after")
    receipt = {"argv": argv, "inputs": inputs, "exit_code": process.returncode,
        "timeout_seconds": CHILD_SECONDS, "wait_observation_seconds": WAIT_SECONDS,
        "seconds": time.monotonic() - start, "controls": controls, "failure": failure,
        "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
        "first_kind": first_kind, "second_kind": second_kind}
    save(directory / "observation.json", receipt)
    require(failure is None and process.returncode == 0 and not stderr,
            "Actual typed shared mutex observation failed: " + str(directory))
    require(all(identity(path) == value for path, value in inputs.items()), "Typed mutex caller input changed")
    require(len(stdout.splitlines()) == 3 and stdout.splitlines()[-1] == b"done 1 0 1 0",
            "Complete typed thread outcomes differ")
    require(first.read_bytes() == expected_line(first_kind, 1)
            and (root / "second-parent/journal").read_bytes() == expected_line(second_kind, 2),
            "Actual typed mixed operation file contents differ")
    return receipt


def mutex_pair(caller, original, native, directory, first_kind, second_kind):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    rows = {role: mutex_role(caller, library, role, directory / role, first_kind, second_kind)
            for role, library in (("original", original), ("native", native))}
    for label in ("before", "blocked", "after"):
        compare_files(directory / "original", directory / "native", label)
    proof = {"status": "PASS", "first": KINDS[first_kind], "second": KINDS[second_kind],
        "actual_cross_api_mutex_wait": True, "actual_retained_inode_flock_wait": True,
        "complete_before_blocked_after_bytes_compared": True, "roles": rows}
    save(directory / "comparison.json", proof)
    return proof


def verify_mutex(directory, proof, first_kind, second_kind):
    directory = Path(directory)
    require(json.loads((directory / "comparison.json").read_bytes()) == proof
            and proof["first"] == KINDS[first_kind] and proof["second"] == KINDS[second_kind],
            "Typed shared mutex roster changed")
    for label in ("before", "blocked", "after"):
        compare_files(directory / "original", directory / "native", label)
    for role in ("original", "native"):
        target = directory / role
        receipt = json.loads((target / "observation.json").read_bytes())
        require(receipt == proof["roles"][role] and receipt["exit_code"] == 0 and receipt["failure"] is None
                and receipt["timeout_seconds"] == CHILD_SECONDS
                and receipt["wait_observation_seconds"] == WAIT_SECONDS
                and receipt["controls"]["parent_created_before_mutex"]
                and receipt["controls"]["second_file_not_opened"], "Typed shared mutex observation changed")
        first = receipt["controls"]["first_flock"]["syscall"].split()
        second = receipt["controls"]["second_mutex"]["syscall"].split()
        require(int(first[0]) == 73 and int(second[0]) == 202 and int(second[2], 16) & 0x7f in (0, 9),
                "Retained typed shared mutex kernel observations differ")
        for stream in ("stdout", "stderr"):
            require(identity(target / (stream + ".raw")) == receipt[stream], "Typed mutex output changed")
        require(all(identity(path) == value for path, value in receipt["inputs"].items()),
                "Typed mutex source product changed")
    return proof
