"""Full retained ordinary C process results and complete filesystem observations."""
from pathlib import Path
import json
import os
import struct
import subprocess
import time
from hia.platform.worker_journal_append import fixtures
from hia.platform.worker_private_manual_append.observe import capture_files, compare_files, verify_files
from .build import HERE, ROOT, identity, save
from .contract import RESULT, MAGIC, require
from . import cases

HEADER = struct.Struct("<8Q")
OBSERVATION_MAGIC = 0x313053424f415057
CHILD_SECONDS = 60
ENVIRONMENT = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}


def compile_client(source, target, *, language="c", optimization="O2", threads=False):
    source, target = Path(source), Path(target)
    compiler = Path("/usr/bin/cc" if language == "c" else "/usr/bin/g++").resolve(strict=True)
    c_compiler = Path("/usr/bin/cc").resolve(strict=True)
    manual = ROOT / "hia/platform/worker_private_manual_append"
    clock_fixture = ROOT / "hia/platform/worker_clock/qualification/clock_fixture.c"
    inputs = {str(p): identity(p) for p in (compiler, c_compiler, source, clock_fixture,
        HERE / "qualification/caller_common.h", HERE / "worker_private_automatic_submission.h",
        manual / "qualification/caller_common.h", manual / "worker_private_manual_append.h")}
    clock_object = target.with_suffix(".clock.o")
    commands = [[str(c_compiler), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-c",
                 str(clock_fixture), "-o", str(clock_object)],
                [str(compiler), "-std=" + ("c11" if language == "c" else "c++17"), "-" + optimization,
                 "-Wall", "-Wextra", "-Werror", "-x", language, "-I", str(HERE), "-I", str(manual),
                 str(source), "-x", "none", str(clock_object), "-rdynamic", "-ldl", "-o", str(target)]]
    if threads:
        commands[1].insert(1, "-pthread")
    observations = []
    for index, argv in enumerate(commands):
        process = subprocess.run(argv, capture_output=True, timeout=60)
        stdout = target.with_suffix(".compile-" + str(index) + ".stdout.raw")
        stderr = target.with_suffix(".compile-" + str(index) + ".stderr.raw")
        stdout.write_bytes(process.stdout); stderr.write_bytes(process.stderr)
        row = {"argv": argv, "exit_code": process.returncode, "timeout_seconds": 60,
               "stdout": identity(stdout), "stderr": identity(stderr)}
        observations.append(row)
        save(target.with_suffix(".compile.json"), {"inputs": inputs, "processes": observations})
        require(process.returncode == 0 and not process.stdout and not process.stderr,
                "Owned automatic client compilation failed: " + str(target))
    require(all(identity(p) == value for p, value in inputs.items()), "Owned client input changed")
    return identity(target)


def parse_reply(raw):
    require(len(raw) >= HEADER.size + RESULT.size, "Short complete automatic observation")
    header = list(HEADER.unpack_from(raw))
    result = list(RESULT.unpack_from(raw, HEADER.size))
    require(header[0] == OBSERVATION_MAGIC and result[:2] == [MAGIC, 1]
            and result[3:5] == [header[1] >> 32, header[1] & 0xffffffff]
            and result[35:] == [0] * 5 and header[2] == len(raw) - HEADER.size - RESULT.size,
            "Complete automatic observation ABI differs")
    salt = raw[HEADER.size + 128:HEADER.size + 192]
    require(header[1] == 0 or salt == bytes(64), "Failed automatic call published a selected salt")
    return {"header": header, "result": result, "salt": salt.hex(),
            "message": raw[HEADER.size + RESULT.size:].decode("utf8")}


def command(caller, library, role, directory, specification):
    directory = Path(directory)
    return [str(caller), str(library), role, str(directory / "fs"), str(directory / "path.raw"),
            str(directory / "request.raw"), str(specification.get("fault", 0)),
            str(specification.get("held", 0)), str(specification.get("clock_mode", 1)),
            str(specification.get("seconds", cases.SECONDS)), str(specification.get("nanoseconds", cases.NANOS)),
            str(specification.get("file_limit", 0))]


def execute(caller, library, role, directory, specification):
    directory = Path(directory)
    inputs = {str(p): identity(p) for p in (Path(caller), Path(library), directory / "path.raw",
                                          directory / "request.raw")}
    before = capture_files(directory, "before")
    argv = command(caller, library, role, directory, specification)
    start = time.monotonic()
    try:
        process = subprocess.run(argv, capture_output=True, timeout=CHILD_SECONDS, env=ENVIRONMENT, close_fds=True)
        code, stdout, stderr, timed_out = process.returncode, process.stdout, process.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    seconds = time.monotonic() - start
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = capture_files(directory, "after")
    receipt = {"argv": argv, "environment": ENVIRONMENT, "exit_code": code, "timed_out": timed_out,
               "timeout_seconds": CHILD_SECONDS, "seconds": seconds, "inputs": inputs,
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
               "before": identity(directory / "before.json"), "after": identity(directory / "after.json")}
    save(directory / "observation.json", receipt)
    require(all(identity(p) == value for p, value in inputs.items()), "Actual automatic caller input changed")
    require(code == 0 and not timed_out and not stderr, "Complete automatic caller failed: " + str(directory))
    reply = parse_reply(stdout)
    save(directory / "reply.json", reply)
    removed = []
    for name, row in after["entries"].items():
        if row["type"] == "file" and row["bytes"] > (1 << 20):
            (directory / "fs" / os.fsdecode(bytes.fromhex(name))).unlink()
            removed.append(name)
    if removed:
        save(directory / "post-capture-cleanup.json", {"removed_owned_large_files": removed,
             "complete_before_after_contents_retained": True})
    return receipt, reply, before, after


def compare_replies(original, native, specification):
    require(original["header"] == native["header"] and original["message"] == native["message"]
            and original["salt"] == native["salt"] and original["result"][32:34] == native["result"][32:34],
            "Complete original/native automatic result differs: " + specification["name"])
    require(original["header"][1] == specification["expect"],
            "Unexpected complete original automatic outcome: " + specification["name"])
    expected_salt = specification["returned_salt"] or bytes(64).hex()
    require(native["salt"] == expected_salt and native["header"][7] == specification["clock_calls"],
            "Automatic salt or actual clock-call ordering differs: " + specification["name"])
    result, fault = native["result"], specification.get("fault", 0)
    expected_fds = native["header"][3]
    if fault in (13, 14) and result[10 if fault == 13 else 11] != (1 << 63):
        expected_fds |= 1 << native["header"][5 if fault == 13 else 6]
        require(result[10 if fault == 13 else 11] == (1 << 64) - 5, "Actual ignored close failure was hidden")
    require(native["header"][4] == expected_fds, "Unexpected descriptor leak or premature close")
    if result[2] > 3:
        require(result[12] == 1, "Native automatic owner did not release the shared local mutex")
    if native["header"][7] == 0:
        require(result[24:32] == [0] * 8, "Automatic branch that never called the clock fabricated clock state")
    else:
        seconds, nanos = specification["seconds"], specification["nanoseconds"]
        milliseconds = max(0, seconds * 1000 + nanos // 1000000)
        require(result[24] == int.from_bytes(b"WWCLKR01", "little")
                and result[26] == 0 and result[27] == seconds % (1 << 64) and result[28] == nanos
                and result[29:31] == [milliseconds & ((1 << 64) - 1), milliseconds >> 64],
                "Complete actual clock conversion result differs")
    if native["header"][1] == 0:
        require(result[2] == 25 and result[15] in (1, 2), "Successful automatic operation did not finish")
        if result[15] == 1:
            require(result[7] == 0 and result[13:15] == [0, 0] and native["header"][7] == 0,
                    "Retained branch wrote or synchronized a new record")
        else:
            require(result[7] > 0 and result[13:15] == [1, 1] and native["header"][7] == 1,
                    "New branch did not finish complete append and both synchronization stages")


def pair(caller, original, native, specification, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    save(directory / "case.json", specification)
    replies, rows = {}, {}
    for role, library in (("original", original), ("native", native)):
        target = directory / role
        target.mkdir()
        path, _ = fixtures.prepare(target / "fs", specification)
        (target / "path.raw").write_bytes(path)
        (target / "request.raw").write_bytes(fixtures.materialize(specification["line"]))
        receipt, reply, _, _ = execute(caller, library, role, target, specification)
        replies[role] = reply
        rows[role] = {"observation": identity(target / "observation.json"), "seconds": receipt["seconds"]}
    compare_replies(replies["original"], replies["native"], specification)
    for label in ("before", "after"):
        compare_files(directory / "original", directory / "native", label)
    proof = {"status": "PASS", "name": specification["name"], "roles": rows,
             "status_code": replies["original"]["header"][1], "message": replies["original"]["message"],
             "salt": replies["original"]["salt"], "clock_calls": replies["original"]["header"][7],
             "native_result": replies["native"]["result"], "complete_before_after_bytes_compared": True,
             "complete_error_message_compared": True, "actual_closed_fd_effects_compared": True}
    save(directory / "comparison.json", proof)
    return proof


def verify_pair(directory):
    directory = Path(directory)
    specification = json.loads((directory / "case.json").read_bytes())
    replies = {}
    for role in ("original", "native"):
        target = directory / role
        receipt = json.loads((target / "observation.json").read_bytes())
        require(receipt["exit_code"] == 0 and receipt["timed_out"] is False
                and receipt["timeout_seconds"] == CHILD_SECONDS, "Retained automatic process/deadline changed")
        for name in ("stdout", "stderr", "before", "after"):
            path = target / (name + (".raw" if name in ("stdout", "stderr") else ".json"))
            require(identity(path) == receipt[name], "Retained complete automatic observation changed: " + name)
        require((target / "stderr.raw").read_bytes() == b"", "Unexpected automatic caller stderr")
        require(all(identity(p) == value for p, value in receipt["inputs"].items()), "Executed input changed")
        replies[role] = parse_reply((target / "stdout.raw").read_bytes())
        require(replies[role] == json.loads((target / "reply.json").read_bytes()), "Automatic reply readback differs")
    compare_replies(replies["original"], replies["native"], specification)
    for label in ("before", "after"):
        compare_files(directory / "original", directory / "native", label)
    return {"case": specification["name"], "status": "PASS", "complete_content_readback": True}
