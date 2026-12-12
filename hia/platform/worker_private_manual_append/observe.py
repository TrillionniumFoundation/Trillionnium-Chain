"""Complete retained observations from ordinary C clients and owned files."""
from pathlib import Path
import hashlib
import json
import lzma
import os
import shutil
import struct
import subprocess
import time
from hia.platform.worker_journal_append import fixtures
from .build import HERE, identity, save
from .contract import RESULT, MAGIC, require

HEADER = struct.Struct("<7Q")
OBSERVATION_MAGIC = 0x313053424f4d5057
CHILD_SECONDS = 60


def compile_client(source, target, *, language="c", optimization="O2", threads=False):
    source, target = Path(source), Path(target)
    compiler = Path("/usr/bin/cc" if language == "c" else "/usr/bin/g++").resolve(strict=True)
    inputs = {str(p): identity(p) for p in (compiler, source, HERE / "qualification/caller_common.h",
                                          HERE / "worker_private_manual_append.h")}
    argv = [str(compiler), "-std=" + ("c11" if language == "c" else "c++17"), "-" + optimization,
            "-Wall", "-Wextra", "-Werror", "-x", language, "-I", str(HERE), str(source),
            "-ldl", "-o", str(target)]
    if threads:
        argv.insert(1, "-pthread")
    result = subprocess.run(argv, capture_output=True, timeout=60)
    target.with_suffix(".compile.stdout.raw").write_bytes(result.stdout)
    target.with_suffix(".compile.stderr.raw").write_bytes(result.stderr)
    from .readback import CLIENT_BUILD_SCHEMA
    receipt = {"schema": CLIENT_BUILD_SCHEMA, "status": "FAIL",
         "argv": argv, "exit_code": result.returncode, "timed_out": False,
         "timeout_seconds": 60, "inputs": inputs,
         "stdout": identity(target.with_suffix(".compile.stdout.raw")),
         "stderr": identity(target.with_suffix(".compile.stderr.raw")),
         "artifact": None, "transitive_toolchain_hermetic": False}
    save(target.with_suffix(".compile.json"), receipt)
    require(result.returncode == 0 and not result.stdout and not result.stderr,
            "Ordinary private owner client compilation failed: " + str(target))
    require(all(identity(p) == value for p, value in inputs.items()), "Ordinary client input changed")
    artifact = identity(target)
    save(target.with_suffix(".compile.json"), {**receipt, "status": "PASS", "artifact": artifact})
    return artifact


def capture_files(directory, label):
    directory = Path(directory)
    root = directory / "fs"
    entries = fixtures.snapshot(root)
    contents, physical = {}, {}
    retained_root = directory / (label + "-files")
    retained_root.mkdir()
    for name, row in entries.items():
        path = root / os.fsdecode(bytes.fromhex(name))
        st = path.lstat()
        physical[name] = {"device": st.st_dev, "inode": st.st_ino, "size": st.st_size,
                          "mode": st.st_mode, "uid": st.st_uid, "gid": st.st_gid,
                          "links": st.st_nlink, "atime_ns": st.st_atime_ns,
                          "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns}
        if row["type"] != "file":
            continue
        retained = retained_root / (name + ".xz")
        with path.open("rb") as source, lzma.open(retained, "wb", preset=1) as output:
            shutil.copyfileobj(source, output, 1 << 20)
        contents[name] = {"retained": retained.relative_to(directory).as_posix(), **identity(retained)}
    proof = {"entries": entries, "physical_metadata": physical, "content": contents}
    save(directory / (label + ".json"), proof)
    return proof


def verify_files(directory, label):
    directory = Path(directory)
    proof = json.loads((directory / (label + ".json")).read_bytes())
    require(set(proof["content"]) == {name for name, row in proof["entries"].items() if row["type"] == "file"},
            "Private complete retained file roster differs")
    require(set(proof["physical_metadata"]) == set(proof["entries"]), "Physical file observation roster differs")
    for name, row in proof["content"].items():
        retained = directory / row["retained"]
        require(identity(retained) == {key: row[key] for key in ("bytes", "sha256")},
                "Retained complete compressed file changed")
        count, digest = 0, hashlib.sha256()
        with lzma.open(retained, "rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                count += len(block)
                digest.update(block)
        require(count == proof["entries"][name]["bytes"] and digest.hexdigest() == proof["entries"][name]["sha256"],
                "Retained complete private file content differs")
    return proof


def compare_files(left, right, label):
    a, b = verify_files(left, label), verify_files(right, label)
    require(a["entries"] == b["entries"], "Complete original/native filesystem metadata differs: " + label)
    for name in a["content"]:
        with lzma.open(Path(left) / a["content"][name]["retained"], "rb") as x, \
                lzma.open(Path(right) / b["content"][name]["retained"], "rb") as y:
            while True:
                before, after = x.read(1 << 20), y.read(1 << 20)
                require(before == after, "Complete original/native file bytes differ: " + label)
                if not before:
                    break


def parse_reply(raw):
    require(len(raw) >= HEADER.size + RESULT.size, "Short complete private owner observation")
    header = list(HEADER.unpack_from(raw))
    result = list(RESULT.unpack_from(raw, HEADER.size))
    require(header[0] == OBSERVATION_MAGIC and result[:2] == [MAGIC, 1]
            and result[3:5] == [header[1] >> 32, header[1] & 0xffffffff]
            and result[14:] == [0, 0] and header[2] == len(raw) - HEADER.size - RESULT.size,
            "Complete private owner observation ABI differs")
    return {"header": header, "result": result,
            "message": raw[HEADER.size + RESULT.size:].decode("utf8")}


def execute(caller, library, role, directory, *, fault=0, held=0):
    directory = Path(directory)
    inputs = {str(p): identity(p) for p in (Path(caller), Path(library), directory / "path.raw",
                                          directory / "line.raw")}
    before = capture_files(directory, "before")
    argv = [str(caller), str(library), role, str(directory / "fs"), str(directory / "path.raw"),
            str(directory / "line.raw"), str(fault), str(held)]
    start = time.monotonic()
    try:
        process = subprocess.run(argv, capture_output=True, timeout=CHILD_SECONDS,
                                 env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, close_fds=True)
        code, stdout, stderr, timed_out = process.returncode, process.stdout, process.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    seconds = time.monotonic() - start
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = capture_files(directory, "after")
    receipt = {"argv": argv, "cwd": str(Path.cwd()), "environment": {"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
               "exit_code": code, "timed_out": timed_out, "timeout_seconds": CHILD_SECONDS,
               "seconds": seconds, "inputs": inputs,
               "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
               "before": identity(directory / "before.json"), "after": identity(directory / "after.json"),
               "fault": fault, "held_caller_fds": held}
    save(directory / "observation.json", receipt)
    require(all(identity(p) == value for p, value in inputs.items()), "Executed private caller input changed")
    require(code == 0 and not timed_out and not stderr,
            "Ordinary complete private owner caller failed: " + str(directory))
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
    require(original["header"] == native["header"] and original["message"] == native["message"],
            "Complete original/native status, error message or descriptor effects differ: " + specification["name"])
    require(original["header"][1] == specification["expect"],
            "Unexpected complete original result: " + specification["name"])
    expected_fds = native["header"][3]
    fault = specification.get("fault", 0)
    if fault in (13, 14):
        expected_fds |= 1 << native["header"][5 if fault == 13 else 6]
        close = native["result"][9 if fault == 13 else 10]
        require(close == (1 << 64) - 5, "Actual ignored close EIO was hidden")
    require(native["header"][4] == expected_fds, "Unexpected caller descriptor leak or premature close")
    stage = native["result"][2]
    if stage > 3:
        require(native["result"][11] == 1, "Native transaction did not release its shared local owner")
    if native["header"][1] == 0:
        require(stage == 20 and native["result"][12:14] == [1, 1],
                "Successful private transaction did not finish both synchronization stages")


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
        (target / "line.raw").write_bytes(fixtures.materialize(specification["line"]))
        receipt, reply, before, after = execute(caller, library, role, target,
            fault=specification.get("fault", 0), held=specification.get("held", 0))
        replies[role] = reply
        rows[role] = {"observation": identity(target / "observation.json"), "seconds": receipt["seconds"]}
    compare_replies(replies["original"], replies["native"], specification)
    compare_files(directory / "original", directory / "native", "before")
    compare_files(directory / "original", directory / "native", "after")
    value = {"status": "PASS", "name": specification["name"], "roles": rows,
             "status_code": replies["original"]["header"][1], "message": replies["original"]["message"],
             "native_stage": replies["native"]["result"][2], "native_result": replies["native"]["result"],
             "complete_before_after_bytes_compared": True, "complete_error_message_compared": True,
             "closed_fd_effects_compared": True}
    save(directory / "comparison.json", value)
    return value


def verify_pair(directory):
    directory = Path(directory)
    specification = json.loads((directory / "case.json").read_bytes())
    replies = {}
    for role in ("original", "native"):
        target = directory / role
        receipt = json.loads((target / "observation.json").read_bytes())
        require(receipt["exit_code"] == 0 and receipt["timed_out"] is False
                and receipt["timeout_seconds"] == CHILD_SECONDS, "Retained process outcome or deadline changed")
        for name in ("stdout", "stderr", "before", "after"):
            path = target / (name + (".raw" if name in ("stdout", "stderr") else ".json"))
            require(identity(path) == receipt[name], "Retained complete observation changed: " + name)
        require((target / "stderr.raw").read_bytes() == b"", "Unexpected private caller stderr")
        require(all(identity(p) == value for p, value in receipt["inputs"].items()),
                "Executed private input changed after observation")
        replies[role] = parse_reply((target / "stdout.raw").read_bytes())
        require(replies[role] == json.loads((target / "reply.json").read_bytes()), "Private reply readback differs")
    compare_replies(replies["original"], replies["native"], specification)
    compare_files(directory / "original", directory / "native", "before")
    compare_files(directory / "original", directory / "native", "after")
    return {"case": specification["name"], "status": "PASS", "complete_content_readback": True}
