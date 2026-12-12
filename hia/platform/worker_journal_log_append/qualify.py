"""Fresh full-original/native log append observations on owned filesystem cases."""
from pathlib import Path
import fcntl
import hashlib
import json
import lzma
import os
import shutil
import subprocess
import threading
import time

from hia.platform.worker_journal_append import fixtures
from . import cases, contract
from .build import HERE, ROOT, build, identity, require, save, sources
from .original import compile_original


def compile_client(source, target, library, *, language="c", optimization="O2"):
    compiler = "/usr/bin/cc" if language == "c" else "/usr/bin/g++"
    compiler_path = Path(compiler).resolve(strict=True)
    inputs = {str(path): identity(path) for path in
              (compiler_path, source, HERE / "worker_journal_log_append.h", library)}
    standard = "c11" if language == "c" else "c++17"
    argv = [compiler, "-std=" + standard, "-" + optimization, "-Wall", "-Wextra", "-Werror",
            "-x", language, "-I", str(HERE), str(source), "-x", "none", str(library),
            "-Wl,-rpath," + str(library.parent), "-o", str(target)]
    result = subprocess.run(argv, capture_output=True, timeout=60)
    target.with_suffix(".compile.stdout.raw").write_bytes(result.stdout)
    target.with_suffix(".compile.stderr.raw").write_bytes(result.stderr)
    save(target.with_suffix(".compile.json"), {"argv": argv, "exit_code": result.returncode,
         "timeout_seconds": 60, "inputs": inputs, "stdout": identity(target.with_suffix(".compile.stdout.raw")),
         "stderr": identity(target.with_suffix(".compile.stderr.raw"))})
    require(result.returncode == 0 and not result.stdout and not result.stderr,
            "Ordinary log append client compilation failed: " + str(target))
    require(all(identity(path) == value for path, value in inputs.items()), "A client build input changed")
    return identity(target)


def capture_files(directory, label):
    root = directory / "fs"
    entries = fixtures.snapshot(root)
    content = {}
    target = directory / (label + "-files")
    target.mkdir()
    for name, row in entries.items():
        if row["type"] != "file":
            continue
        path = root / os.fsdecode(bytes.fromhex(name))
        retained = target / (name + ".xz")
        with path.open("rb") as source, lzma.open(retained, "wb", preset=1) as output:
            shutil.copyfileobj(source, output, 1 << 20)
        content[name] = {"retained": retained.relative_to(directory).as_posix(), **identity(retained)}
    proof = {"entries": entries, "content": content}
    save(directory / (label + ".json"), proof)
    return proof


def verify_files(directory, label):
    proof = json.loads((directory / (label + ".json")).read_bytes())
    require(set(proof["content"]) == {name for name, row in proof["entries"].items() if row["type"] == "file"},
            "Complete retained file roster differs")
    for name, row in proof["content"].items():
        retained = directory / row["retained"]
        require(identity(retained) == {key: row[key] for key in ("bytes", "sha256")},
                "Retained complete file compressed bytes differ")
        count, digest = 0, hashlib.sha256()
        with lzma.open(retained, "rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                count += len(block); digest.update(block)
        require(count == proof["entries"][name]["bytes"] and digest.hexdigest() == proof["entries"][name]["sha256"],
                "Retained complete file content differs")
    return proof


def compare_files(first, second, label):
    left = verify_files(first, label)
    right = verify_files(second, label)
    require(left["entries"] == right["entries"], "Original/native filesystem metadata differs: " + label)
    for name in left["content"]:
        with lzma.open(first / left["content"][name]["retained"], "rb") as a, \
                lzma.open(second / right["content"][name]["retained"], "rb") as b:
            while True:
                x, y = a.read(1 << 20), b.read(1 << 20)
                require(x == y, "Complete original/native filesystem bytes differ")
                if not x:
                    break


def execute(binary, wire, directory, *, physical=None, hold_lock=False, release_after=None):
    artifact = identity(binary)
    before = capture_files(directory, "before")
    with lzma.open(directory / "stdin.raw.xz", "wb", preset=1) as stream:
        stream.write(wire)
    lock_fd, timer = None, None
    mutex = threading.Lock()

    def unlock():
        nonlocal lock_fd
        with mutex:
            if lock_fd is not None:
                fcntl.flock(lock_fd, fcntl.LOCK_UN); os.close(lock_fd); lock_fd = None

    if hold_lock or release_after is not None:
        require(physical is not None, "Missing owned advisory lock fixture")
        lock_fd = os.open(physical, os.O_RDWR | os.O_CLOEXEC)
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        if release_after is not None:
            timer = threading.Timer(release_after, unlock); timer.start()
    start = time.monotonic()
    try:
        observed = subprocess.run([str(binary)], cwd=directory / "fs", input=wire,
                                  capture_output=True, timeout=60)
        code, stdout, stderr, timed_out = observed.returncode, observed.stdout, observed.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    finally:
        if timer is not None:
            timer.cancel(); timer.join()
        unlock()
    seconds = time.monotonic() - start
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = capture_files(directory, "after")
    row = {"argv": [str(binary)], "artifact": artifact, "artifact_after": identity(binary),
           "cwd": str(directory / "fs"), "exit_code": code, "timed_out": timed_out,
           "timeout_seconds": 60, "seconds": seconds,
           "stdin": {"bytes": len(wire), "sha256": hashlib.sha256(wire).hexdigest()},
           "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
           "before": identity(directory / "before.json"), "after": identity(directory / "after.json"),
           "hold_lock": hold_lock, "release_after": release_after}
    save(directory / "observation.json", row)
    require(row["artifact"] == row["artifact_after"], "Executed ordinary artifact changed")
    require(code == 0 and not timed_out and len(stdout) % contract.RESPONSE.size == 0,
            "Ordinary original/native log append process failed: " + str(directory))
    # Large successful fixture states remain completely recoverable from the
    # lossless captures. Remove only these owned live copies after capture;
    # source trees, raw streams and both complete file-state records remain.
    removed = []
    for name, metadata in after["entries"].items():
        if metadata["type"] == "file" and metadata["bytes"] > (1 << 20):
            (directory / "fs" / os.fsdecode(bytes.fromhex(name))).unlink()
            removed.append(name)
    if removed:
        save(directory / "post-capture-cleanup.json", {"removed_owned_large_files": removed,
             "complete_before_and_after_captures_retained": True})
    return row, stdout


def pair(original, native, specification, directory, *, rows=None):
    directory.mkdir(parents=True, exist_ok=False)
    save(directory / "case.json", specification)
    observed = {}
    for role, binary in (("original", original), ("native", native)):
        target = directory / role
        target.mkdir()
        requested, physical = fixtures.prepare(target / "fs", specification)
        selected = rows
        if selected is None:
            kind = specification["record_kind"]
            raw = (cases.full_record(kind, specification["encoded_bytes"], escape=specification.get("escape", False))
                   if "encoded_bytes" in specification else cases.packet(kind, (1 << 128) - 1, cases.U64))
            selected = [(kind, raw)]
        wire = b"".join(contract.HEADER.pack(kind, len(requested), len(raw), 0) + requested + raw
                        for kind, raw in selected)
        process, stdout = execute(binary, wire, target, physical=physical,
                                  hold_lock=specification.get("hold_lock", False),
                                  release_after=specification.get("release_after"))
        replies = [list(contract.RESPONSE.unpack_from(stdout, at))
                   for at in range(0, len(stdout), contract.RESPONSE.size)]
        require(len(replies) == len(selected) and all(row[0] == contract.NORMAL_MAGIC and row[2] == contract.MAGIC
                                                    for row in replies), "Complete response roster differs")
        if "expect_status" in specification:
            require(all(row[1] == specification["expect_status"] for row in replies), "Expected operation status differs")
        if specification.get("hold_lock"):
            require(process["seconds"] >= 0.45, "Original advisory lock deadline was not exercised")
        if specification.get("expect_empty_created"):
            key = bytes.fromhex(specification["path"]).hex()
            after = json.loads((target / "after.json").read_bytes())["entries"]
            require(after.get(key, {}).get("type") == "file" and after[key]["bytes"] == 0,
                    "Full serialization must precede late journal cap and created empty file")
        observed[role] = {"process": process, "replies": replies}
    require((directory / "original/stdout.raw").read_bytes() == (directory / "native/stdout.raw").read_bytes(),
            "Complete original/native log append output differs: " + specification["name"])
    compare_files(directory / "original", directory / "native", "before")
    compare_files(directory / "original", directory / "native", "after")
    proof = {"status": "PASS", "name": specification["name"], "requests": len(observed["native"]["replies"]),
             "replies": observed["native"]["replies"], "complete_before_after_bytes_compared": True}
    save(directory / "comparison.json", proof)
    return proof


def consumers(library, directory):
    directory.mkdir()
    results = []
    for language in ("c", "c++"):
        for optimization in ("O0", "O2"):
            name = ("c11" if language == "c" else "cpp17") + "-" + optimization
            target = directory / name
            target.mkdir(); (target / "fs").mkdir()
            binary = target / "caller"
            artifact = compile_client(HERE / "caller.c", binary, library, language=language, optimization=optimization)
            capture_files(target, "before")
            command = [str(binary), str(target / "fs")]
            result = subprocess.run(command, capture_output=True, timeout=60)
            (target / "stdout.raw").write_bytes(result.stdout)
            (target / "stderr.raw").write_bytes(result.stderr)
            capture_files(target, "after")
            save(target / "execution.json", {"argv": command, "exit_code": result.returncode,
                 "timeout_seconds": 60, "artifact": artifact, "artifact_after": identity(binary),
                 "library": identity(library), "stdout": identity(target / "stdout.raw"),
                 "stderr": identity(target / "stderr.raw")})
            require(result.returncode == 0 and result.stdout == b"C_CALLS_PASS 7\n" and not result.stderr,
                    "Actual public client failed: " + name)
            require(identity(binary) == artifact, "Executed public client changed")
            results.append({"name": name, "status": "PASS", "calls": 7})
    return results


def verify(output):
    proof = json.loads((output / "qualification.json").read_bytes())
    require(proof["status"] == "PASS" and proof["ordinary_requests"] == 116 and
            proof["private_refusal_requests"] == 42 and proof["filesystem_pairs"] == 35 and
            proof["capacity_pairs"] == 17 and proof["consumer_executions"] == 4 and
            proof["consumer_calls"] == 28, "Complete log append qualification roster differs")
    native = json.loads((output / "native/build.json").read_bytes())
    require(native["source_inputs"] == native["source_after"] == proof["source_inputs"],
            "Complete log append source closure differs")
    for name, expected in proof["source_inputs"].items():
        require(identity(output / "native/source" / name) == expected, "Retained source differs: " + name)
    for pair_name in proof["comparisons"]:
        directory = output / pair_name
        compare_files(directory / "original", directory / "native", "before")
        compare_files(directory / "original", directory / "native", "after")
        for role in ("original", "native"):
            target = directory / role
            row = json.loads((target / "observation.json").read_bytes())
            require(row["exit_code"] == 0 and row["timed_out"] is False and row["timeout_seconds"] == 60,
                    "Retained execution failed or changed timeout")
            for label in ("stdout", "stderr"):
                require(identity(target / (label + ".raw")) == row[label], "Retained child stream differs")
            for label in ("before", "after"):
                require(identity(target / (label + ".json")) == row[label], "Retained file metadata differs")
            count, digest = 0, hashlib.sha256()
            with lzma.open(target / "stdin.raw.xz", "rb") as stream:
                for block in iter(lambda: stream.read(1 << 20), b""):
                    count += len(block); digest.update(block)
            require({"bytes": count, "sha256": digest.hexdigest()} == row["stdin"], "Retained complete request differs")
        require((directory / "original/stdout.raw").read_bytes() == (directory / "native/stdout.raw").read_bytes(),
                "Retained complete result bytes differ")
    return {"status": "PASS", "source_inputs": len(proof["source_inputs"]),
            "comparison_groups": len(proof["comparisons"]), "native_code_executed_by_readback": False,
            "whole_worker_native": False, "production_activation": False}


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    library, native_proof = build(output / "native")
    normal = output / "normal-native"
    compile_client(HERE / "observe.c", normal, library)
    original, original_proof = compile_original(output / "original")
    observations = []
    small = cases.records()
    small.insert(1, (1, cases.packet(2)))
    small.insert(3, (2, cases.packet(3)))
    ordinary = pair(original, normal, fixtures.case("ordinary-records-and-recovery"), output / "ordinary", rows=small)
    require([row[1] for row in ordinary["replies"]] ==
            [contract.ENCODER_REJECT if i in (1, 3) else 0 for i in range(116)], "Persistent error recovery differs")
    observations.append("ordinary")
    refusal = pair(original, normal, fixtures.case("private-refusal-before-all-file-effects", path=b"new/deep/log"),
                   output / "refusal", rows=cases.invalid_records())
    require(all(row[1] == contract.ENCODER_REJECT and row[3] == 1 and row[4] == 0 and row[5] == 102
                and row[6:] == [0] * 8 for row in refusal["replies"]), "Private admission result differs")
    require(json.loads((output / "refusal/native/after.json").read_bytes())["entries"] == {},
            "Private record refusal had filesystem effects")
    observations.append("refusal")
    filesystem, capacities = [], []
    for group, specifications, result in (("filesystem", cases.filesystem_cases(), filesystem),
                                          ("capacity", cases.capacity_cases(), capacities)):
        (output / group).mkdir()
        for specification in specifications:
            relative = group + "/" + specification["name"]
            result.append(pair(original, normal, specification, output / relative))
            observations.append(relative)
    clients = consumers(library, output / "consumers")
    require(sources() == native_proof["source_inputs"], "Complete composition source changed during qualification")
    proof = {"schema": "trnm.worker-journal-log-append-qualification.v1", "status": "PASS",
             "source_inputs": native_proof["source_inputs"], "native": native_proof["artifact"],
             "original": original_proof["artifact"], "ordinary_requests": ordinary["requests"],
             "private_refusal_requests": refusal["requests"], "filesystem_pairs": len(filesystem),
             "capacity_pairs": len(capacities), "consumer_executions": len(clients),
             "consumer_calls": sum(row["calls"] for row in clients), "comparisons": observations,
             "filesystem": filesystem, "capacity": capacities, "consumers": clients,
             "complete_original_functions_executed": True, "complete_file_contents_retained": True,
             "whole_worker_native": False, "private_submission_implemented": False,
             "clock_dependent_ack_implemented": False, "production_activation": False}
    save(output / "qualification.json", proof)
    save(output / "verification.json", verify(output))
    return proof
