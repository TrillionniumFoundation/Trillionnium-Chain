"""Retain actual append executions on private ordinary filesystem fixtures."""
from pathlib import Path
import fcntl
import lzma
import os
import subprocess
import threading
import time
from hia.platform.worker_journal_append import contract, fixtures
from hia.platform.worker_journal_append.build import HERE, identity, save

TIMEOUT = 60

def execute(binary, wire, directory, *, physical=None, hold_lock=False, release_after=None):
    directory = Path(directory)
    filesystem = directory / "fs"
    artifact = identity(binary)
    before = fixtures.snapshot(filesystem)
    save(directory / "before.json", before)
    with lzma.open(directory / "stdin.raw.xz", "wb", preset=1) as retained:
        retained.write(wire)
    save(directory / "stdin.json", {"bytes": len(wire), "sha256": contract.digest(wire),
                                  "retained": "stdin.raw.xz"})
    lock_fd = None
    timer = None
    mutex = threading.Lock()

    def unlock():
        nonlocal lock_fd
        with mutex:
            if lock_fd is not None:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)
                lock_fd = None

    if hold_lock or release_after is not None:
        contract.require(physical is not None, "Missing private lock fixture")
        lock_fd = os.open(physical, os.O_RDWR | os.O_CLOEXEC)
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        if release_after is not None:
            timer = threading.Timer(release_after, unlock)
            timer.start()
    start = time.monotonic()
    timed_out = False
    code = None
    try:
        observed = subprocess.run([str(binary)], cwd=filesystem, input=wire,
                                  capture_output=True, timeout=TIMEOUT)
        code, stdout, stderr = observed.returncode, observed.stdout, observed.stderr
    except subprocess.TimeoutExpired as error:
        timed_out = True
        stdout, stderr = error.stdout or b"", error.stderr or b""
    finally:
        seconds = time.monotonic() - start
        if timer is not None:
            timer.cancel()
            timer.join()
        unlock()
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = fixtures.snapshot(filesystem)
    save(directory / "after.json", after)
    row = {
        "argv": [str(binary)], "cwd": str(filesystem), "artifact": artifact,
        "exit_code": code, "timed_out": timed_out, "timeout_seconds": TIMEOUT,
        "seconds": seconds,
        "stdin": {"bytes": len(wire), "sha256": contract.digest(wire), "retained": "stdin.raw.xz"},
        "stdout": {"bytes": len(stdout), "sha256": contract.digest(stdout)},
        "stderr": {"bytes": len(stderr), "sha256": contract.digest(stderr)},
        "before": before, "after": after, "hold_lock": hold_lock,
        "release_after": release_after, "artifact_after": identity(binary),
    }
    save(directory / "observation.json", row)
    contract.require(row["artifact"] == row["artifact_after"], "Executed append artifact changed")
    return row, stdout, stderr

def transaction(binary, specification, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    requested, physical = fixtures.prepare(directory / "fs", specification)
    line = fixtures.materialize(specification["line"])
    wire = contract.HEADER.pack(1, len(requested), len(line), 0) + requested + line
    save(directory / "case.json", specification)
    row, stdout, _ = execute(binary, wire, directory, physical=physical,
                            hold_lock=specification.get("hold_lock", False),
                            release_after=specification.get("release_after"))
    contract.require(row["exit_code"] == 0 and not row["timed_out"]
                     and len(stdout) == contract.RESPONSE.size,
                     "Append transaction did not return one response: "+specification["name"])
    words = list(contract.RESPONSE.unpack(stdout))
    contract.require(words[0] == contract.NORMAL_MAGIC and words[2] == contract.MAGIC,
                     "Append result framing changed")
    if "expect_status" in specification:
        contract.require(words[1] == specification["expect_status"],
                         "Independent expected status differs: "+specification["name"])
    if specification.get("expect_empty_created"):
        key = bytes.fromhex(specification["path"]).hex()
        actual = row["after"].get(key, {})
        contract.require(actual.get("type") == "file" and actual["bytes"] == 0,
                         "Late byte admission must leave the created empty file")
    if specification.get("expect_no_parent"):
        parent = os.path.dirname(bytes.fromhex(specification["path"])).hex()
        contract.require(parent not in row["after"], "Early line admission created a parent")
    if specification.get("hold_lock") and words[1] == ((3 << 32) | 5):
        contract.require(row["seconds"] >= 0.45, "Lock deadline did not actually wait")
    row["reply"] = words
    save(directory / "observation.json", row)
    return row

def protocol_cases():
    rows = [{"name": "empty", "wire": "", "exit_code": 0}]
    header = contract.HEADER.pack(1, 1, 1, 0)
    rows += [{"name": "header-"+str(size), "wire": header[:size].hex(), "exit_code": 64}
             for size in range(1, contract.HEADER.size)]
    rows += [
        {"name": "command-zero", "wire": contract.HEADER.pack(0, 0, 0, 0).hex(), "exit_code": 64},
        {"name": "command-two", "wire": contract.HEADER.pack(2, 0, 0, 0).hex(), "exit_code": 64},
        {"name": "reserved", "wire": contract.HEADER.pack(1, 0, 0, 1).hex(), "exit_code": 64},
        {"name": "short-path", "wire": (contract.HEADER.pack(1, 2, 1, 0)+b"x").hex(), "exit_code": 64},
        {"name": "short-line", "wire": (contract.HEADER.pack(1, 1, 2, 0)+b"x0").hex(), "exit_code": 64},
        {"name": "length-bound", "wire": contract.HEADER.pack(1, 1 << 63, 0, 0).hex(), "exit_code": 71},
    ]
    return rows

def protocol(binary, specification, directory):
    directory = Path(directory)
    (directory / "fs").mkdir(parents=True, exist_ok=False)
    save(directory / "case.json", specification)
    row, stdout, _ = execute(binary, bytes.fromhex(specification["wire"]), directory)
    contract.require(row["exit_code"] == specification["exit_code"] and not row["timed_out"]
                     and not stdout and row["before"] == row["after"],
                     "Ordinary protocol observation differs: "+specification["name"])
    return row

def stream_lines():
    return [b"null", b'{"a":1}', b"bad", b"true\n", b'["x"]', b"-0.0"]

def stream_statuses():
    return [0, 0, (9 << 32) | 9, (3 << 32) | 11, 0, 0]

def stream_file():
    return b'null\n{"a":1}\n["x"]\n-0.0\n'

def stream(binary, directory):
    directory = Path(directory)
    filesystem = directory / "fs"
    filesystem.mkdir(parents=True, exist_ok=False)
    path = os.fsencode(filesystem / "journal")
    wire = b"".join(contract.HEADER.pack(1, len(path), len(line), 0)+path+line
                    for line in stream_lines())
    row, stdout, _ = execute(binary, wire, directory)
    contract.require(row["exit_code"] == 0 and not row["timed_out"]
                     and len(stdout) == len(stream_lines())*contract.RESPONSE.size,
                     "Persistent append process did not return every response")
    replies = [list(contract.RESPONSE.unpack_from(stdout, offset))
               for offset in range(0, len(stdout), contract.RESPONSE.size)]
    contract.require([words[1] for words in replies] == stream_statuses()
                     and all(words[0] == contract.NORMAL_MAGIC and words[2] == contract.MAGIC
                             for words in replies)
                     and (filesystem / "journal").read_bytes() == stream_file(),
                     "Persistent append state or failure recovery differs")
    row["replies"] = replies
    save(directory / "observation.json", row)
    return row

def consumers(native, directory):
    native, directory = Path(native), Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    library = native / "owner.so"
    rows = []
    for language, compiler, standard in (("c", "/usr/bin/cc", "c11"),
                                         ("c++", "/usr/bin/g++", "c++17")):
        for optimization in ("O0", "O2"):
            name = ("c11" if language == "c" else "cpp17")+"-"+optimization
            target = directory / name
            target.mkdir()
            filesystem = target / "fs"
            filesystem.mkdir()
            binary = target / "caller"
            source = HERE / "caller.c"
            compiler_path = Path(compiler).resolve(strict=True)
            compiler_id, source_id, library_id = identity(compiler_path), identity(source), identity(library)
            argv = [compiler, "-std="+standard, "-"+optimization, "-Wall", "-Wextra", "-Werror",
                    "-x", language, "-I", str(HERE), str(source), "-x", "none", str(library),
                    "-Wl,-rpath,"+str(native), "-o", str(binary)]
            started = time.monotonic()
            compiled = subprocess.run(argv, capture_output=True, timeout=TIMEOUT)
            (target / "compile.stdout.raw").write_bytes(compiled.stdout)
            (target / "compile.stderr.raw").write_bytes(compiled.stderr)
            compile_row = {
                "argv": argv, "exit_code": compiled.returncode, "timed_out": False,
                "timeout_seconds": TIMEOUT, "seconds": time.monotonic()-started,
                "compiler": {"path": str(compiler_path), **compiler_id},
                "stdout": {"bytes": len(compiled.stdout), "sha256": contract.digest(compiled.stdout)},
                "stderr": {"bytes": len(compiled.stderr), "sha256": contract.digest(compiled.stderr)},
            }
            save(target / "compile.json", compile_row)
            contract.require(compiled.returncode == 0 and not compiled.stdout and not compiled.stderr,
                             "Ordinary public consumer did not compile: "+name)
            before = fixtures.snapshot(filesystem)
            started = time.monotonic()
            timed_out = False
            code = None
            try:
                observed = subprocess.run([str(binary), str(filesystem)], capture_output=True, timeout=TIMEOUT)
                code, stdout, stderr = observed.returncode, observed.stdout, observed.stderr
            except subprocess.TimeoutExpired as error:
                timed_out = True
                stdout, stderr = error.stdout or b"", error.stderr or b""
            (target / "stdout.raw").write_bytes(stdout)
            (target / "stderr.raw").write_bytes(stderr)
            row = {
                "name": name, "calls": 5, "argv": [str(binary), str(filesystem)],
                "exit_code": code, "timed_out": timed_out, "timeout_seconds": TIMEOUT,
                "seconds": time.monotonic()-started,
                "binary": identity(binary), "library": library_id, "source": source_id,
                "compiler": compiler_id, "compile": compile_row,
                "stdout": {"bytes": len(stdout), "sha256": contract.digest(stdout)},
                "stderr": {"bytes": len(stderr), "sha256": contract.digest(stderr)},
                "before": before, "after": fixtures.snapshot(filesystem),
            }
            save(target / "observation.json", row)
            contract.require(code == 0 and not timed_out and stdout == b"C_CALLS_PASS 5\n" and not stderr,
                             "Actual ordinary public consumer failed: "+name)
            contract.require(identity(source) == source_id and identity(library) == library_id
                             and identity(compiler_path) == compiler_id,
                             "Public consumer input changed")
            rows.append(row)
    save(directory / "consumers.json", rows)
    return rows
