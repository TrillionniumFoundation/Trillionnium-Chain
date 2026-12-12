"""Fresh full-original/native log append observations on owned filesystem cases."""
from pathlib import Path
import fcntl
import hashlib
import json
import lzma
import math
import os
import re
import shutil
import subprocess
import threading
import time

from hia.platform.worker_journal_append import fixtures
from . import cases, contract
from .build import HERE, ROOT, build, identity, require, save, sources, current_graph
from .original import compile_original, verify_original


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
         "cwd": str(Path.cwd()), "timed_out": False,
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
        require(isinstance(name, str) and re.fullmatch("[0-9a-f]+", name) and len(name) % 2 == 0
                and row["retained"] == label + "-files/" + name + ".xz",
                "Retained complete file location differs")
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
            library_before = identity(library)
            capture_files(target, "before")
            command = [str(binary), str(target / "fs")]
            started = time.monotonic()
            result = subprocess.run(command, capture_output=True, timeout=60)
            seconds = time.monotonic() - started
            (target / "stdout.raw").write_bytes(result.stdout)
            (target / "stderr.raw").write_bytes(result.stderr)
            capture_files(target, "after")
            save(target / "execution.json", {"argv": command, "exit_code": result.returncode,
                 "cwd": str(Path.cwd()), "timed_out": False, "seconds": seconds,
                 "timeout_seconds": 60, "artifact": artifact, "artifact_after": identity(binary),
                 "library": identity(library), "library_before": library_before,
                 "library_after": identity(library), "stdout": identity(target / "stdout.raw"),
                 "stderr": identity(target / "stderr.raw")})
            require(result.returncode == 0 and result.stdout == b"C_CALLS_PASS 7\n" and not result.stderr,
                    "Actual public client failed: " + name)
            require(identity(binary) == artifact, "Executed public client changed")
            results.append({"name": name, "status": "PASS", "calls": 7})
    return results


def require_execution(row, *, argv, cwd, artifact, library=None):
    require(row["argv"] == list(map(str, argv)) and row["cwd"] == str(cwd)
            and row["artifact"] == row["artifact_after"] == artifact
            and type(row["exit_code"]) is int and row["exit_code"] == 0
            and row["timed_out"] is False and type(row["timeout_seconds"]) is int
            and row["timeout_seconds"] == 60
            and type(row["seconds"]) in (int, float) and math.isfinite(row["seconds"])
            and 0 <= row["seconds"] < 60, "Retained actual execution identity/command/budget differs")
    if library is not None:
        require(row["library"] == row["library_before"] == row["library_after"] == library,
                "Retained consumer library differs")


def verify_client(source, target, library, *, language="c", optimization="O2"):
    compiler = "/usr/bin/cc" if language == "c" else "/usr/bin/g++"
    compiler_path = Path(compiler).resolve(strict=True)
    inputs = {str(path): identity(path) for path in
              (compiler_path, source, HERE / "worker_journal_log_append.h", library)}
    standard = "c11" if language == "c" else "c++17"
    argv = [compiler, "-std=" + standard, "-" + optimization, "-Wall", "-Wextra", "-Werror",
            "-x", language, "-I", str(HERE), str(source), "-x", "none", str(library),
            "-Wl,-rpath," + str(library.parent), "-o", str(target)]
    row = json.loads(target.with_suffix(".compile.json").read_bytes())
    require(row["argv"] == argv and row["inputs"] == inputs and row["cwd"] == str(ROOT)
            and type(row["exit_code"]) is int and row["exit_code"] == 0
            and row["timed_out"] is False and type(row["timeout_seconds"]) is int
            and row["timeout_seconds"] == 60, "Retained actual client compilation differs")
    for label in ("stdout", "stderr"):
        path = target.with_suffix(".compile." + label + ".raw")
        require(not path.read_bytes() and identity(path) == row[label], "Retained client compiler stream differs")
    return identity(target)


def qualification_roster():
    small = cases.records()
    small.insert(1, (1, cases.packet(2)))
    small.insert(3, (2, cases.packet(3)))
    filesystem, capacities = cases.filesystem_cases(), cases.capacity_cases()
    require(len(filesystem) == 35 and len(capacities) == 17 and len(small) == 116,
            "Source-owned qualification case counts differ")
    rows = [("ordinary", fixtures.case("ordinary-records-and-recovery"), small),
            ("refusal", fixtures.case("private-refusal-before-all-file-effects", path=b"new/deep/log"),
             cases.invalid_records())]
    require(len(rows[1][2]) == 42, "Source-owned refusal case count differs")
    rows += [(group + "/" + item["name"], item, None)
             for group, values in (("filesystem", filesystem), ("capacity", capacities)) for item in values]
    names = [row[0] for row in rows]
    require(len(rows) == len(set(names)) == 54, "Source-owned complete comparison roster differs")
    return rows


def require_consumer_roster(proof):
    expected = [(language, optimization, ("c11" if language == "c" else "cpp17") + "-" + optimization)
                for language in ("c", "c++") for optimization in ("O0", "O2")]
    require(proof["consumers"] == [{"name": name, "status": "PASS", "calls": 7}
                                    for _, _, name in expected], "Complete consumer roster differs")
    return expected


def verify_consumers(output, proof):
    library = output / "native/owner.so"
    expected = require_consumer_roster(proof)
    for language, optimization, name in expected:
        directory = output / "consumers" / name
        binary = directory / "caller"
        artifact = verify_client(HERE / "caller.c", binary, library,
                                 language=language, optimization=optimization)
        row = json.loads((directory / "execution.json").read_bytes())
        require_execution(row, argv=[binary, directory / "fs"], cwd=ROOT,
                          artifact=artifact, library=identity(library))
        for label in ("stdout", "stderr"):
            require(identity(directory / (label + ".raw")) == row[label], "Retained consumer stream differs")
        require((directory / "stdout.raw").read_bytes() == b"C_CALLS_PASS 7\n"
                and not (directory / "stderr.raw").read_bytes(), "Actual retained consumer result differs")
        require(verify_files(directory, "before")["entries"] == {}, "Consumer did not start with its fresh fixture")
        verify_files(directory, "after")


def verify(output, *, override=None):
    output = Path(output)
    proof = json.loads((output / "qualification.json").read_bytes()) if override is None else override
    require(proof.get("schema") == "trnm.worker-journal-log-append-qualification.v2",
            "Current log append qualification namespace required")
    require(proof.get("dependency_profile") == current_graph.require_current_locks(ROOT),
            "Current log append qualification dependency profile differs")
    counts = {"ordinary_requests": 116, "private_refusal_requests": 42, "filesystem_pairs": 35,
              "capacity_pairs": 17, "consumer_executions": 4, "consumer_calls": 28}
    require(proof["status"] == "PASS" and all(type(proof[name]) is int and proof[name] == expected
            for name, expected in counts.items()), "Complete log append qualification roster differs")
    require(all(proof[name] is True for name in
                ("complete_original_functions_executed", "complete_file_contents_retained"))
            and all(proof[name] is False for name in ("whole_worker_native", "private_submission_implemented",
                    "clock_dependent_ack_implemented", "production_activation")),
            "Log append qualification scope differs")
    roster = qualification_roster()
    require(proof["comparisons"] == [name for name, _, _ in roster],
            "Complete unique source-owned comparison roster differs")
    require_consumer_roster(proof)
    native = json.loads((output / "native/build.json").read_bytes())
    require(native.get("schema") == "trnm.worker-journal-log-append-build.v2" and native["status"] == "PASS"
            and native.get("dependency_profile") == proof["dependency_profile"]
            and native["artifact"] == proof["native"] == identity(output / "native/owner.so"),
            "Actual current native log append build differs")
    require(all(native[name] is True for name in
                ("genuine_hia_serialization", "genuine_hia_journal_admission", "platform_isa_boundary"))
            and all(native[name] is False for name in ("runtime_host_business_proxy",
                "semantic_qualification_by_this_build", "whole_worker_native", "private_submission_implemented",
                "clock_dependent_ack_implemented", "production_activation")), "Native log append scope differs")
    require(native["source_inputs"] == native["source_after"] == proof["source_inputs"],
            "Complete log append source closure differs")
    require(proof["source_inputs"] == sources(), "Current log append source closure differs")
    for name, expected in proof["source_inputs"].items():
        require(identity(output / "native/source" / name) == expected, "Retained source differs: " + name)
    original = verify_original(output / "original", output / "native/source")
    require(proof["original"] == original["artifact"], "Original qualification artifact differs")
    normal = output / "normal-native"
    normal_identity = verify_client(HERE / "observe.c", normal, output / "native/owner.so")
    products = {"original": (output / "original/log-append-reference", original["artifact"]),
                "native": (normal, normal_identity)}
    comparisons = {}
    for pair_name, specification, supplied_rows in roster:
        directory = output / pair_name
        require(json.loads((directory / "case.json").read_bytes()) == specification,
                "Retained comparison is not its complete source-owned case")
        selected = supplied_rows
        if selected is None:
            kind = specification["record_kind"]
            raw = (cases.full_record(kind, specification["encoded_bytes"], escape=specification.get("escape", False))
                   if "encoded_bytes" in specification else cases.packet(kind, (1 << 128) - 1, cases.U64))
            selected = [(kind, raw)]
        compare_files(directory / "original", directory / "native", "before")
        compare_files(directory / "original", directory / "native", "after")
        replies_by_role = {}
        for role in ("original", "native"):
            target = directory / role
            row = json.loads((target / "observation.json").read_bytes())
            binary, artifact = products[role]
            require_execution(row, argv=[binary], cwd=target / "fs", artifact=artifact)
            require(row["hold_lock"] is specification.get("hold_lock", False)
                    and row["release_after"] == specification.get("release_after"), "Retained lock observation differs")
            if specification.get("hold_lock"):
                require(row["seconds"] >= 0.45, "Retained lock deadline was not exercised")
            for label in ("stdout", "stderr"):
                require(identity(target / (label + ".raw")) == row[label], "Retained child stream differs")
            for label in ("before", "after"):
                require(identity(target / (label + ".json")) == row[label], "Retained file metadata differs")
            suffix = bytes.fromhex(specification["path"])
            requested = suffix if specification.get("relative") else os.fsencode(target / "fs") + b"/" + suffix
            expected_bytes, expected_digest = 0, hashlib.sha256()
            for kind, raw in selected:
                for block in (contract.HEADER.pack(kind, len(requested), len(raw), 0), requested, raw):
                    expected_bytes += len(block); expected_digest.update(block)
            expected_input = {"bytes": expected_bytes, "sha256": expected_digest.hexdigest()}
            require(row["stdin"] == expected_input, "Retained request differs from complete source-owned case")
            count, digest = 0, hashlib.sha256()
            with lzma.open(target / "stdin.raw.xz", "rb") as stream:
                for block in iter(lambda: stream.read(1 << 20), b""):
                    count += len(block); digest.update(block)
                    require(count <= expected_bytes, "Retained request exceeds its complete case")
            require({"bytes": count, "sha256": digest.hexdigest()} == expected_input, "Retained complete request differs")
            stdout = (target / "stdout.raw").read_bytes()
            require(len(stdout) == len(selected) * contract.RESPONSE.size, "Complete retained reply count differs")
            replies = [list(contract.RESPONSE.unpack_from(stdout, at))
                       for at in range(0, len(stdout), contract.RESPONSE.size)]
            require(all(values[0] == contract.NORMAL_MAGIC and values[2] == contract.MAGIC for values in replies),
                    "Retained reply protocol differs")
            if "expect_status" in specification:
                require(all(values[1] == specification["expect_status"] for values in replies),
                        "Retained source-owned expected status differs")
            if specification.get("expect_empty_created"):
                after = json.loads((target / "after.json").read_bytes())["entries"]
                require(after.get(suffix.hex(), {}).get("type") == "file" and after[suffix.hex()]["bytes"] == 0,
                        "Retained late-capacity empty creation differs")
            replies_by_role[role] = replies
        require((directory / "original/stdout.raw").read_bytes() == (directory / "native/stdout.raw").read_bytes(),
                "Retained complete result bytes differ")
        comparison = {"status": "PASS", "name": specification["name"], "requests": len(selected),
                      "replies": replies_by_role["native"], "complete_before_after_bytes_compared": True}
        require(json.dumps(json.loads((directory / "comparison.json").read_bytes()), sort_keys=True, allow_nan=False)
                == json.dumps(comparison, sort_keys=True, allow_nan=False), "Retained comparison summary differs")
        comparisons[pair_name] = comparison
    require([values[1] for values in comparisons["ordinary"]["replies"]]
            == [contract.ENCODER_REJECT if i in (1, 3) else 0 for i in range(116)],
            "Retained persistent error recovery differs")
    require(all(values[1] == contract.ENCODER_REJECT and values[3] == 1 and values[4] == 0
                and values[5] == 102 and values[6:] == [0] * 8 for values in comparisons["refusal"]["replies"])
            and json.loads((output / "refusal/native/after.json").read_bytes())["entries"] == {},
            "Retained private admission or filesystem effects differ")
    for group in ("filesystem", "capacity"):
        expected = [comparisons[name] for name, _, _ in roster if name.startswith(group + "/")]
        require(json.dumps(proof[group], sort_keys=True, allow_nan=False)
                == json.dumps(expected, sort_keys=True, allow_nan=False), "Complete comparison summary roster differs")
    verify_consumers(output, proof)
    return {"schema": "trnm.worker-journal-log-append-readback.v2", "status": "PASS",
            "dependency_profile": proof["dependency_profile"], "nested_current_original_verified": True,
            "complete_source_owned_roster_verified": True, "actual_consumer_executions_verified": 4,
            "actual_consumer_calls_verified": 28,
            "source_inputs": len(proof["source_inputs"]),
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
    proof = {"schema": "trnm.worker-journal-log-append-qualification.v2", "status": "PASS",
             "dependency_profile": current_graph.require_current_locks(ROOT),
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
