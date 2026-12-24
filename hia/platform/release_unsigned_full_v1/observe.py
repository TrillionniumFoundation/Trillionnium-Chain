"""Ordinary full-count observations against the complete unchanged Rust crate.

Each case owns three disjoint live buffers. Large fixtures are streamed, used
sequentially, and removed only after the exact Rust/HIA comparison succeeds.
This runner confers no signature, builder, release or production authority.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import mmap
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

from fixtures import Case, OUTPUT_BYTES, full_cases, small_cases, write_fixture

HEPTA = "f33d8da316de8fdf27b504371f1a5310997ff548"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
RUST = "59807616e1fa2540724bfbac14d7976d7e4a3860"
DIRECT_LIMIT = 1048576
GUARD = 64


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    value, size = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            value.update(block)
            size += len(block)
    return {"bytes": size, "sha256": value.hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def bind_library(path, backend):
    path = Path(path).resolve(strict=True)
    report_path = path.with_name("build.json")
    source_path = path.with_name("release_unsigned_full_v1.hepta")
    report = json.loads(report_path.read_text())
    require(report["schema"] == "trnm.release-unsigned-full-build.v1"
            and report["status"] == "PASS" and report["backend"] == backend
            and report["source_unchanged"] is True and report["fallback_used"] is False
            and report["toolchain"]["revision"] == HEPTA,
            "Actual HIA build identity differs")
    library, source = identity(path), identity(source_path)
    require(report["library"] == library and report["source"] == source,
            "Native source/library bytes differ from their actual build")
    if backend == "selfhost":
        require(report["compiler"]["identity"] == {"bytes": 673903, "sha256": COMPILER}
                and report["compiler"]["returncode"] == 0,
                "Selfhost compiler differs from the exact pinned image")
    else:
        require(report["borrowed_buffer_extent_limit"] == DIRECT_LIMIT,
                "Pinned Direct borrowed-buffer guard changed")
    return {"path": str(path), "library": library, "source": source,
            "build": {"path": str(report_path), **identity(report_path)},
            "source_path": str(source_path), "backend": backend,
            "core_sha256": report["core_sha256"], "hepta_revision": HEPTA}


def bind_reference(directory):
    directory = Path(directory).resolve(strict=True)
    report_path = directory / "result.json"
    result = json.loads(report_path.read_text())
    require(result["schema"] == "trnm.release-unsigned-full-original-crate.v1"
            and result["status"] == "PASS" and result["complete_original_crate_built"] is True
            and result["source_unchanged"] is True and result["rust_commit"] == RUST
            and result["original_function_extraction_used"] is False
            and result["signature_approval"] is False,
            "A complete original crate reference build is required")
    require(Path(result["binary"]["path"]).resolve(strict=True).is_relative_to(directory),
            "Original reference binary left its build output")
    for name in ("binary", "adapter", "library"):
        expected = {key: result[name][key] for key in ("bytes", "sha256")}
        require(identity(result[name]["path"]) == expected, "Original " + name + " changed")
    return {"path": str(directory), "result": identity(report_path),
            **{key: result[key] for key in ("binary", "adapter", "library", "rust_commit",
                "genuine_commit", "original_anchor", "source_trees", "source_inventory",
                "locked_registry_packages", "original_guard_sources")}}


class OwnedBuffer:
    """Keep the mapping and its ctypes borrow alive for the synchronous call."""

    def __init__(self, size, fill=0):
        self.size = size
        self.mapping = mmap.mmap(-1, size + 2 * GUARD)
        self.mapping[:GUARD] = bytes([0xA7]) * GUARD
        self.mapping[GUARD + size:] = bytes([0xD3]) * GUARD
        if fill:
            block = bytes([fill]) * min(size, 1 << 20)
            for offset in range(0, size, len(block)):
                count = min(len(block), size - offset)
                self.mapping[GUARD + offset:GUARD + offset + count] = block[:count]
        self.borrow = ctypes.c_ubyte.from_buffer(self.mapping, GUARD)
        self.pointer = ctypes.addressof(self.borrow)

    def read_file(self, path):
        with Path(path).open("rb", buffering=0) as stream, memoryview(self.mapping) as view:
            offset = 0
            while offset < self.size:
                piece = view[GUARD + offset:GUARD + min(self.size, offset + (1 << 20))]
                try:
                    count = stream.readinto(piece)
                finally:
                    piece.release()
                require(count, "Normal input file ended before its declared extent")
                offset += count
            require(not stream.read(1), "Normal input file exceeds its declared extent")

    def digest(self):
        with memoryview(self.mapping) as view:
            payload = view[GUARD:GUARD + self.size]
            try:
                return hashlib.sha256(payload).hexdigest()
            finally:
                payload.release()

    def guards_unchanged(self):
        return (self.mapping[:GUARD] == bytes([0xA7]) * GUARD
                and self.mapping[GUARD + self.size:] == bytes([0xD3]) * GUARD)

    def close(self):
        del self.borrow
        self.mapping.close()


def native_observation(library_path, backend, wire_path, specification):
    require(platform.system() == "Linux" and platform.machine() == "x86_64"
            and ctypes.sizeof(ctypes.c_void_p) == 8, "Original native ABI host differs")
    before = bind_library(library_path, backend)
    spec = json.loads(Path(specification).read_text())
    case = Case(**spec["case"])
    case.validate()
    require(case.wire_bytes == spec["wire"]["bytes"]
            and case.workspace_bytes == spec["workspace_bytes"], "Normal fixture extent differs")
    if backend == "direct":
        require(max(case.wire_bytes, case.workspace_bytes, OUTPUT_BYTES) <= DIRECT_LIMIT,
                "This ordinary case is outside the pinned Direct extent domain")
    buffers = []
    try:
        borrowed = OwnedBuffer(case.wire_bytes)
        buffers.append(borrowed)
        borrowed.read_file(wire_path)
        output = OwnedBuffer(OUTPUT_BYTES, 0xCC)
        buffers.append(output)
        workspace = OwnedBuffer(case.workspace_bytes, 0x5A)
        buffers.append(workspace)
        ranges = sorted((buffer.pointer - GUARD, buffer.pointer + buffer.size + GUARD)
                        for buffer in buffers)
        require(all(0 < first < last < 1 << 64 for first, last in ranges)
                and all(left[1] <= right[0] for left, right in zip(ranges, ranges[1:])),
                "Ordinary caller allocations overlap")
        input_before = borrowed.digest()
        require(input_before == spec["wire"]["sha256"], "Actual owned input differs")
        library = ctypes.CDLL(before["path"])
        entry = library.f0
        entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        entry.restype = ctypes.c_uint64
        started = time.monotonic()
        status = entry(borrowed.pointer, borrowed.size, output.pointer, output.size,
                       workspace.pointer, workspace.size)
        seconds = time.monotonic() - started
        raw = output.mapping[GUARD:GUARD + OUTPUT_BYTES]
        input_after = borrowed.digest()
        guards = [buffer.guards_unchanged() for buffer in buffers]
        require(input_after == input_before and all(guards),
                "Ordinary call changed input or allocation guards")
        require(bind_library(library_path, backend) == before, "Executed HIA image/source changed")
        return {"backend": backend, "status_word": status, "abi_status": status >> 32,
                "business_status": status & 0xFFFFFFFF, "seconds": seconds,
                "output_hex": raw.hex(), "output_sha256": hashlib.sha256(raw).hexdigest(),
                "input_before_sha256": input_before, "input_after_sha256": input_after,
                "input_unchanged": True, "allocation_guards_unchanged": guards,
                "allocation_ranges_disjoint": True, "workspace_bytes": workspace.size,
                "library": before["library"], "source": before["source"]}
    finally:
        for buffer in reversed(buffers):
            buffer.close()


def run_retained(directory, argv, *, stdin_path=None, timeout=900):
    directory.mkdir()
    argv = list(map(str, argv))
    environment = {key: value for key, value in os.environ.items()
                   if key not in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "PYTHONPATH")}
    environment.update(PYTHONDONTWRITEBYTECODE="1", LC_ALL="C", LANG="C", LANGUAGE="C")
    started, timed_out = time.monotonic(), False
    stream = None
    try:
        if stdin_path is not None:
            stream = Path(stdin_path).open("rb")
        try:
            process = subprocess.run(argv, stdin=stream, capture_output=True,
                                     env=environment, timeout=timeout, cwd=directory)
            code, stdout, stderr = process.returncode, process.stdout, process.stderr
        except subprocess.TimeoutExpired as error:
            code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    finally:
        if stream is not None:
            stream.close()
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    save(directory / "command.json", {"argv": argv, "exit_code": code, "timed_out": timed_out,
        "timeout_seconds": timeout, "seconds": time.monotonic() - started,
        "stdin_path": None if stdin_path is None else str(stdin_path),
        "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw")})
    require(code == 0 and not timed_out and not stderr,
            "Ordinary observation command failed; retained " + str(directory))
    return stdout


def observe(reference_dir, selfhost_so, direct_so, output_dir, full=False):
    reference = bind_reference(reference_dir)
    libraries = {"selfhost": bind_library(selfhost_so, "selfhost")}
    if direct_so is not None:
        libraries["direct"] = bind_library(direct_so, "direct")
    require(len({row["source"]["sha256"] for row in libraries.values()}) == 1,
            "Actual backend source versions differ")
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=False)
    script = Path(__file__).resolve(strict=True)
    scripts = {str(path): identity(path) for path in (script, script.with_name("fixtures.py"))}
    result = {"schema": "trnm.release-unsigned-full-normal-differential.v1", "status": "FAIL",
              "normal_cases_only": True, "complete_original_crate_reference": reference,
              "libraries": libraries, "scripts": scripts, "cases": {},
              "execution_host": {"system": platform.system(), "machine": platform.machine(),
                                 "python": platform.python_version(),
                                 "python_binary": identity(Path(sys.executable).resolve(strict=True))},
              "crate_test_suite_executed": False, "signature_approval": False,
              "production_activation": False, "whole_crate_qualified": False,
              "large_fixture_policy": "stream one case, compare, then remove its wire"}
    try:
        for case in small_cases() + (full_cases() if full else []):
            directory = output / case.name
            directory.mkdir()
            wire = directory / "input.wire"
            spec = write_fixture(case, wire)
            spec_path = directory / "fixture.json"
            save(spec_path, spec)
            original = run_retained(directory / "original", [reference["binary"]["path"]],
                                    stdin_path=wire)
            require(original.hex() == spec["expected_hex"] and len(original) == OUTPUT_BYTES,
                    "Complete original crate differs from independent normal fixture expectation")
            row = {"fixture": spec, "original": {"output_hex": original.hex(),
                   "output_sha256": hashlib.sha256(original).hexdigest(),
                   "reached_original_signature_boundary_once": True,
                   "signature_callback_refused": True}, "native": {}, "not_run": {}}
            result["cases"][case.name] = row
            for backend, library in libraries.items():
                if backend == "direct" and max(case.wire_bytes, case.workspace_bytes) > DIRECT_LIMIT:
                    row["not_run"][backend] = "exceeds unchanged upstream Direct 1 MiB extent guard"
                    continue
                raw = run_retained(directory / backend, [sys.executable, "-B", script, "native",
                    "--library", library["path"], "--backend", backend, "--wire", wire,
                    "--specification", spec_path])
                native = json.loads(raw)
                row["native"][backend] = native
                require(native["status_word"] == 0 and native["output_hex"] == original.hex()
                        and native["input_unchanged"] is True
                        and all(native["allocation_guards_unchanged"])
                        and native["library"] == library["library"]
                        and native["source"] == library["source"],
                        "Actual normal HIA observation differs from the complete original crate")
            require(identity(wire) == spec["wire"], "Normal fixture changed during observation")
            row.update(status="PASS", retained_wire=False)
            save(directory / "result.json", row)
            wire.unlink()
            save(output / "result.json", result)
            print(json.dumps({"case": case.name, "status": "PASS", "bytes": case.wire_bytes,
                              "backends": sorted(row["native"])}), flush=True)
        require(bind_reference(reference_dir) == reference
                and all(bind_library(row["path"], backend) == row for backend, row in libraries.items())
                and all(identity(path) == wanted for path, wanted in scripts.items()),
                "Normal differential reference/source interval changed")
        result.update(status="PASS", case_count=len(result["cases"]),
                      full_domain_boundary_cases_executed=bool(full),
                      direct_full_domain_qualified=False)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    normal = commands.add_parser("observe")
    normal.add_argument("--reference", type=Path, required=True)
    normal.add_argument("--selfhost", type=Path, required=True)
    normal.add_argument("--direct", type=Path)
    normal.add_argument("--output", type=Path, required=True)
    normal.add_argument("--full", action="store_true")
    child = commands.add_parser("native")
    child.add_argument("--library", type=Path, required=True)
    child.add_argument("--backend", choices=("selfhost", "direct"), required=True)
    child.add_argument("--wire", type=Path, required=True)
    child.add_argument("--specification", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "native":
        print(json.dumps(native_observation(args.library, args.backend, args.wire, args.specification),
                         sort_keys=True))
    else:
        result = observe(args.reference, args.selfhost, args.direct, args.output, args.full)
        print(json.dumps({"status": result["status"], "case_count": result["case_count"]}, sort_keys=True))


if __name__ == "__main__":
    main()
