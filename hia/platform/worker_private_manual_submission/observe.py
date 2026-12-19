"""Complete actual original/native calls and retained full filesystem effects."""
from pathlib import Path
import json
import os
import struct
import subprocess
import time
from hia.platform.worker_journal_append import fixtures
from hia.platform.worker_private_manual_append.observe import capture_files, compare_files, verify_files
from .build import HERE, ROOT, identity, save
from .contract import MAGIC, RESULT, require
from . import cases

CHILD_SECONDS = 60
ENVIRONMENT = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
HEADER = struct.Struct("<8Q")
OBSERVATION_MAGIC = 0x313053424f53504d


def compile_client(source, target, language="c", optimization="O2", threads=False):
    source, target = Path(source), Path(target)
    compiler = Path("/usr/bin/cc" if language == "c" else "/usr/bin/g++").resolve(strict=True)
    c_compiler = Path("/usr/bin/cc").resolve(strict=True)
    manual = ROOT / "hia/platform/worker_private_manual_append"
    automatic = ROOT / "hia/platform/worker_private_automatic_submission"
    clock = ROOT / "hia/platform/worker_clock/qualification/clock_fixture.c"
    inputs = {str(path): identity(path) for path in (source, compiler, c_compiler, clock,
        HERE / "worker_private_manual_submission.h", HERE / "qualification/caller_common.h",
        automatic / "worker_private_automatic_submission.h", automatic / "qualification/caller_common.h",
        manual / "worker_private_manual_append.h", manual / "qualification/caller.c",
        manual / "qualification/caller_common.h")}
    clock_object = target.with_suffix(".clock.o")
    commands = [[str(c_compiler), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-c", str(clock), "-o", str(clock_object)],
        [str(compiler), "-std=" + ("c11" if language == "c" else "c++17"), "-" + optimization,
         "-Wall", "-Wextra", "-Werror", "-x", language, "-I", str(HERE), "-I", str(manual), "-I", str(automatic),
         str(source), "-x", "none", str(clock_object), "-rdynamic", "-ldl", *(["-pthread"] if threads else []), "-o", str(target)]]
    observations = []
    for index, argv in enumerate(commands):
        process = subprocess.run(argv, capture_output=True, timeout=60)
        stdout = target.with_suffix(".compile-" + str(index) + ".stdout.raw")
        stderr = target.with_suffix(".compile-" + str(index) + ".stderr.raw")
        stdout.write_bytes(process.stdout); stderr.write_bytes(process.stderr)
        observations.append({"argv": argv, "exit_code": process.returncode, "timeout_seconds": 60,
                             "stdout": identity(stdout), "stderr": identity(stderr)})
        save(target.with_suffix(".compile.json"), {"inputs": inputs, "processes": observations})
        require(process.returncode == 0 and not process.stdout and not process.stderr,
                "Ordinary typed manual client compilation failed: " + str(target))
    require(all(identity(path) == expected for path, expected in inputs.items()), "Typed caller build input changed")
    return identity(target)


def parse_reply(raw):
    require(len(raw) >= HEADER.size + RESULT.size, "Short complete typed manual observation")
    header = list(HEADER.unpack_from(raw)); result = list(RESULT.unpack_from(raw, HEADER.size))
    require(header[0] == OBSERVATION_MAGIC and result[:2] == [MAGIC, 1] and result[3] == header[1]
            and header[2] == len(raw) - HEADER.size - RESULT.size, "Typed manual observation framing changed")
    return {"header": header, "result": result, "message": raw[HEADER.size + RESULT.size:].decode()}


def execute(caller, library, role, directory, specification):
    directory = Path(directory)
    inputs = {str(path): identity(path) for path in (Path(caller), Path(library), directory / "path.raw", directory / "request.raw")}
    capture_files(directory, "before")
    line_bytes = len(cases.independent_json(specification)) if specification.get("fault") == 19 else 0
    argv = [str(caller), str(library), role, str(directory / "fs"), str(directory / "path.raw"),
            str(directory / "request.raw"), str(specification.get("fault", 0)), str(specification.get("held", 0)),
            str(specification["clock_mode"]), str(specification["seconds"]), str(specification["nanoseconds"]),
            str(line_bytes), "ordinary"]
    started = time.monotonic()
    try:
        process = subprocess.run(argv, capture_output=True, timeout=CHILD_SECONDS, env=ENVIRONMENT, close_fds=True)
        code, stdout, stderr, timed_out = process.returncode, process.stdout, process.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    elapsed = time.monotonic() - started
    (directory / "stdout.raw").write_bytes(stdout); (directory / "stderr.raw").write_bytes(stderr)
    after = capture_files(directory, "after")
    receipt = {"argv": argv, "environment": ENVIRONMENT, "inputs": inputs, "exit_code": code,
               "timed_out": timed_out, "timeout_seconds": CHILD_SECONDS, "seconds": elapsed,
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
               "before": identity(directory / "before.json"), "after": identity(directory / "after.json")}
    save(directory / "observation.json", receipt)
    require(all(identity(path) == expected for path, expected in inputs.items()), "Typed caller input changed")
    require(code == 0 and not timed_out and not stderr, "Complete typed manual caller failed: " + str(directory))
    reply = parse_reply(stdout); save(directory / "reply.json", reply)
    removed = []
    for name, row in after["entries"].items():
        if row["type"] == "file" and row["bytes"] > 1 << 20:
            (directory / "fs" / os.fsdecode(bytes.fromhex(name))).unlink(); removed.append(name)
    if removed:
        save(directory / "post-capture-cleanup.json", {"removed_owned_large_files": removed,
             "complete_before_after_contents_retained": True})
    return reply


def compare_replies(original, native, specification):
    require(original["header"] == native["header"] and original["message"] == native["message"],
            "Complete original/native typed manual status, error, FD or clock observation differs")
    require(native["header"][1] == specification["expect"] and native["header"][7] == specification["clock_calls"],
            "Complete typed manual outcome or actual clock order differs: " + specification["name"])
    result = native["result"]
    mask, fault = native["header"][3], specification.get("fault", 0)
    if fault in (13, 14) and result[16 + (9 if fault == 13 else 10)] != (1 << 63):
        mask |= 1 << native["header"][5 if fault == 13 else 6]
        require(result[16 + (9 if fault == 13 else 10)] == (1 << 64) - 5,
                "Typed operation concealed an ignored failed File close")
    require(native["header"][4] == mask, "Typed operation changed an unrelated descriptor lifetime")
    if not specification["clock_calls"]:
        require(result[8:] == [0] * 24 and result[2] == 1, "Private refusal touched clock or raw owner")
    else:
        millis = max(0, specification["seconds"] * 1000 + specification["nanoseconds"] // 1000000)
        require(result[8] == int.from_bytes(b"WWCLKR01", "little") and result[9:11] == [3, 0]
                and result[11:15] == [specification["seconds"] % (1 << 64), specification["nanoseconds"],
                                      millis & ((1 << 64) - 1), millis >> 64],
                "Typed operation changed complete actual clock result")
        require(result[4] and result[5] and result[6] and result[16] == int.from_bytes(b"TNWRPM01", "little"),
                "Typed operation omitted complete templates, serialization or original append")
    if native["header"][1] == 0:
        require(result[2] == 7 and result[18] == 20 and result[22] == result[6] + 1
                and result[27:30] == [1, 1, 1], "Successful typed append did not complete original durability order")


def pair(caller, original, native, specification, directory):
    directory = Path(directory); directory.mkdir(parents=True)
    save(directory / "case.json", specification)
    replies = {}; raw = cases.arguments(specification)
    for role, library in (("original", original), ("native", native)):
        target = directory / role; target.mkdir()
        path, _ = fixtures.prepare(target / "fs", specification)
        (target / "path.raw").write_bytes(path); (target / "request.raw").write_bytes(raw)
        replies[role] = execute(caller, library, role, target, specification)
    compare_replies(replies["original"], replies["native"], specification)
    for label in ("before", "after"):
        compare_files(directory / "original", directory / "native", label)
    proof = {"name": specification["name"], "status_code": replies["native"]["header"][1],
             "clock_calls": replies["native"]["header"][7], "native_result": replies["native"]["result"],
             "complete_error_message_compared": True, "complete_before_after_bytes_compared": True}
    save(directory / "comparison.json", proof)
    return proof


def verify_pair(directory):
    directory = Path(directory)
    specification = json.loads((directory / "case.json").read_bytes()); replies = {}
    for role in ("original", "native"):
        target = directory / role; receipt = json.loads((target / "observation.json").read_bytes())
        require(receipt["exit_code"] == 0 and not receipt["timed_out"] and receipt["timeout_seconds"] == CHILD_SECONDS
                and all(identity(path) == expected for path, expected in receipt["inputs"].items()),
                "Retained complete typed execution or input changed")
        for name in ("stdout", "stderr", "before", "after"):
            suffix = ".raw" if name in ("stdout", "stderr") else ".json"
            require(identity(target / (name + suffix)) == receipt[name], "Retained typed observation changed")
        replies[role] = parse_reply((target / "stdout.raw").read_bytes())
        require(replies[role] == json.loads((target / "reply.json").read_bytes()), "Typed parsed response differs")
    compare_replies(replies["original"], replies["native"], specification)
    for label in ("before", "after"):
        compare_files(directory / "original", directory / "native", label)
    expected = {"name": specification["name"], "status_code": replies["native"]["header"][1],
                "clock_calls": replies["native"]["header"][7], "native_result": replies["native"]["result"],
                "complete_error_message_compared": True, "complete_before_after_bytes_compared": True}
    require(json.loads((directory / "comparison.json").read_bytes()) == expected, "Retained typed complete comparison changed")
    return expected
