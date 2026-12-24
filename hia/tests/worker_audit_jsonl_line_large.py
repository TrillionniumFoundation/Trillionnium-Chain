"""Isolated large Selfhost JSON-only row ABI with the original Rust oracle.

NativeModule and Direct keep their existing 1 MiB fixture caps. This utility
checks complete UTF-8 rows, actual R-X text mappings, atomic refusal and full
original/native byte equality in a separate bounded execution process.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
INVALID = 0xffffffff
INSUFFICIENT = 0xfffffffe
GUARD_BYTES = 64
OUTPUT_FILL = 0xa7
SCRATCH_FILL = 0x53
GUARD_FILL = 0xd3

def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def _worker():
    import ctypes
    import fcntl
    import resource
    request = json.load(sys.stdin)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (1024 << 20, 1024 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (180, 180))
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(4, 0, 0, 0, 0):
        raise OSError(ctypes.get_errno(), "disable core dumps")

    class Span:
        def __init__(self, length, fill):
            self.length = length
            self.storage = (ctypes.c_ubyte * (length + 2 * GUARD_BYTES))()
            self.base = ctypes.addressof(self.storage)
            self.ptr = self.base + GUARD_BYTES
            ctypes.memset(self.base, GUARD_FILL, length + 2 * GUARD_BYTES)
            self.fill(fill)

        def fill(self, value):
            ctypes.memset(self.ptr, value, self.length)

        def put(self, raw, offset=0):
            if offset < 0 or len(raw) > self.length - offset:
                raise AssertionError("Test attempted an out-of-span write")
            ctypes.memmove(self.ptr + offset, raw, len(raw))

        def bytes(self, count=None, offset=0):
            count = self.length - offset if count is None else count
            if offset < 0 or not 0 <= count <= self.length - offset:
                raise AssertionError("Test attempted an out-of-span observation")
            return ctypes.string_at(self.ptr + offset, count)

        def digest(self, count=None):
            count = self.length if count is None else count
            if not 0 <= count <= self.length:
                raise AssertionError("Invalid digest extent")
            view = memoryview(self.storage).cast("B")[GUARD_BYTES:GUARD_BYTES + count]
            return hashlib.sha256(view).hexdigest()

        def guards(self):
            want = bytes([GUARD_FILL]) * GUARD_BYTES
            if (ctypes.string_at(self.base, GUARD_BYTES) != want
                    or ctypes.string_at(self.ptr + self.length, GUARD_BYTES) != want):
                raise AssertionError("Native call overwrote an external span guard")

        def filled(self, start, value):
            if not 0 <= start <= self.length:
                raise AssertionError("Invalid suffix extent")
            at = start
            while at < self.length:
                amount = min(1 << 20, self.length - at)
                if self.bytes(amount, at) != bytes([value]) * amount:
                    raise AssertionError("Native call changed a required unchanged suffix")
                at += amount

    class DlInfo(ctypes.Structure):
        _fields_ = [("dli_fname", ctypes.c_char_p), ("dli_fbase", ctypes.c_void_p),
                    ("dli_sname", ctypes.c_char_p), ("dli_saddr", ctypes.c_void_p)]

    dladdr = libc.dladdr
    dladdr.argtypes = [ctypes.c_void_p, ctypes.POINTER(DlInfo)]
    dladdr.restype = ctypes.c_int

    def loaded_identity(name, raw, fd, fn):
        pointer = ctypes.cast(fn, ctypes.c_void_p).value
        info = DlInfo()
        if (dladdr(pointer, ctypes.byref(info)) != 1 or not info.dli_fbase
                or info.dli_fname.decode() != "/proc/self/fd/" + str(fd)
                or info.dli_sname != b"f0" or info.dli_saddr != pointer):
            raise AssertionError("Loaded f0 does not belong to its exact sealed descriptor")
        if raw[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<HH", raw, 16) != (3, 62):
            raise AssertionError("Unexpected native shared ELF target")
        phoff, shoff = struct.unpack_from("<QQ", raw, 32)
        phentsize, phnum, shentsize, shnum, shstrndx = struct.unpack_from("<HHHHH", raw, 54)
        if phentsize != 56 or shentsize != 64 or not 0 < shstrndx < shnum:
            raise AssertionError("Unexpected native ELF table geometry")
        sections = [struct.unpack_from("<IIQQQQIIQQ", raw, shoff + i * shentsize)
                    for i in range(shnum)]
        names_header = sections[shstrndx]
        strings = raw[names_header[4]:names_header[4] + names_header[5]]
        text_sections = [item for item in sections
                         if strings[item[0]:].split(b"\0", 1)[0] == b".text"]
        if len(text_sections) != 1:
            raise AssertionError("Native ELF does not have one complete text section")
        text = text_sections[0]
        if text[1] != 1 or text[2] != 6 or not text[5]:
            raise AssertionError("Native text section flags or extent differ")
        text_start = info.dli_fbase + text[3]
        expected_text = raw[text[4]:text[4] + text[5]]
        loaded_text = ctypes.string_at(text_start, text[5])
        if loaded_text != expected_text or not text_start <= pointer < text_start + text[5]:
            raise AssertionError("Complete loaded native text or f0 placement differs")
        (Path(request["directory"]) / ("loaded-" + name + ".text.raw")).write_bytes(loaded_text)
        stat = os.fstat(fd)
        maps = []
        for line in Path("/proc/self/maps").read_text().splitlines():
            fields = line.split(maxsplit=5)
            if int(fields[4]) == stat.st_ino:
                start, end = (int(part, 16) for part in fields[0].split("-"))
                maps.append({"start": start, "end": end, "permissions": fields[1],
                             "offset": int(fields[2], 16), "line": line})
        loads = []
        for i in range(phnum):
            item = struct.unpack_from("<IIQQQQQQ", raw, phoff + i * phentsize)
            kind, flags, offset, virtual, _, filesz, memsz, _ = item
            if kind != 1 or not flags & 1:
                continue
            if flags != 5 or filesz != memsz or not filesz:
                raise AssertionError("Executable load is not complete read-execute file-backed text")
            address = info.dli_fbase + virtual
            wanted = raw[offset:offset + filesz]
            got = ctypes.string_at(address, filesz)
            matching = [entry for entry in maps if entry["start"] <= address
                        and address + filesz <= entry["end"] and entry["permissions"] == "r-xp"
                        and entry["offset"] + address - entry["start"] == offset]
            if got != wanted or len(matching) != 1:
                raise AssertionError("Executable PT_LOAD memory, backing inode or R-X mapping differs")
            (Path(request["directory"]) / ("loaded-" + name + "-load-" + str(i) + ".raw")).write_bytes(got)
            loads.append({"program_header": i, "address": address, "bytes": filesz,
                          "sha256": hashlib.sha256(got).hexdigest(), "file_offset": offset,
                          "flags": flags, "mapping": matching[0], "full_byte_equality": True})
        if not loads or not any(item["address"] <= text_start
                                and text_start + text[5] <= item["address"] + item["bytes"]
                                for item in loads):
            raise AssertionError("Complete text is not covered by an observed executable load")
        return {"dladdr_file": info.dli_fname.decode(), "base_address": info.dli_fbase,
                "backing_inode": stat.st_ino, "text_address": text_start, "text_bytes": text[5],
                "text_sha256": hashlib.sha256(loaded_text).hexdigest(), "text_full_byte_equality": True,
                "executable_loads": loads}

    libraries = {}
    artifact_hashes = {}
    sealed_fds = []
    loaded_symbols = {}
    for name in ("measure", "line"):
        spec = request["artifacts"][name]
        raw = Path(spec["path"]).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != spec["sha256"]:
            raise AssertionError("Large ABI artifact changed before capture")
        fd = os.memfd_create("trnm-hia-jsonl-large-" + name, os.MFD_ALLOW_SEALING)
        try:
            at = 0
            while at < len(raw):
                wrote = os.write(fd, raw[at:])
                if wrote <= 0:
                    raise OSError("Short captured native artifact write")
                at += wrote
            fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
            library = ctypes.CDLL("/proc/self/fd/" + str(fd))
        except BaseException:
            os.close(fd)
            raise
        # Keep every sealed descriptor alive until all calls finish. Closing
        # here lets the next memfd reuse its pathname, which dlopen may cache
        # and resolve to an earlier module despite different captured bytes.
        sealed_fds.append(fd)
        fn = library.f0
        fn.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        fn.restype = ctypes.c_uint64
        libraries[name] = (library, fn)
        artifact_hashes[name] = digest
        loaded_symbols[name] = {"sealed_fd": fd, "library_handle": library._handle,
                                "function_pointer": ctypes.cast(fn, ctypes.c_void_p).value,
                                "seals": fcntl.fcntl(fd, getattr(fcntl, "F_GET_SEALS", 1034)),
                                **loaded_identity(name, raw, fd, fn)}
    if (len({item["sealed_fd"] for item in loaded_symbols.values()}) != 2
            or len({item["library_handle"] for item in loaded_symbols.values()}) != 2
            or len({item["function_pointer"] for item in loaded_symbols.values()}) != 2
            or any(item["seals"] != 15 for item in loaded_symbols.values())):
        raise AssertionError("Distinct pinned native libraries did not bind distinct sealed entrypoints")

    calls = []
    def invoke(label, name, source, output, capacity, scratch, expected):
        before = source.digest()
        start = time.monotonic()
        raw = libraries[name][1](source.ptr, source.length, output.ptr, capacity,
                                 scratch.ptr, scratch.length)
        elapsed = time.monotonic() - start
        status, value = raw >> 32, raw & 0xffffffff
        if status != 0 or value != expected:
            raise AssertionError((label, "ABI or result mismatch", status, value, expected))
        if source.digest() != before:
            raise AssertionError("Native call modified its complete read-only input")
        for span in (source, output, scratch):
            span.guards()
        scratch.filled(0, SCRATCH_FILL)
        calls.append({"name": label, "entry": name, "abi_status": status, "value": value,
                      "input_bytes": source.length, "input_sha256_before": before,
                      "input_sha256_after": source.digest(), "output_span_bytes": capacity,
                      "scratch_span_bytes": scratch.length, "elapsed_seconds": elapsed,
                      "external_guards_unchanged": True, "complete_scratch_unchanged": True})
        return value

    results = []
    for case in request["cases"]:
        directory = Path(case["directory"])
        raw = (directory / "input.wjl1.raw").read_bytes()
        expected = (directory / "expected.json").read_bytes()
        if (identity(directory / "input.wjl1.raw") != case["input"]
                or identity(directory / "expected.json") != case["expected"]
                or not expected.endswith(b"}") or expected.endswith(b"\n")):
            raise AssertionError("Large input or original JSON-only oracle changed")
        source = Span(len(raw), 0)
        source.put(raw)
        original_input_sha = source.digest()
        tail_byte = raw[-1:]
        del raw
        output = Span(len(expected) + 37, OUTPUT_FILL)
        small = Span(7, OUTPUT_FILL)
        scratch = Span(11, SCRATCH_FILL)
        prefix = case["name"]
        invoke(prefix + ":measure_zero_output", "measure", source, small, 0, scratch, len(expected))
        small.filled(0, OUTPUT_FILL)
        invoke(prefix + ":measure_nonempty_output", "measure", source, small, small.length, scratch,
               len(expected))
        small.filled(0, OUTPUT_FILL)
        invoke(prefix + ":emit_short_atomic", "line", source, output, len(expected) - 1, scratch,
               INSUFFICIENT)
        output.filled(0, OUTPUT_FILL)
        invoke(prefix + ":emit_complete", "line", source, output, output.length, scratch, len(expected))
        actual = output.bytes(len(expected))
        if actual != expected:
            raise AssertionError("Complete native JSON differs from original Serde bytes")
        output.filled(len(expected), OUTPUT_FILL)
        (directory / "actual.json").write_bytes(actual)
        del actual
        output.fill(OUTPUT_FILL)
        source.put(b"\xff", source.length - 1)
        malformed_sha = source.digest()
        invoke(prefix + ":measure_invalid_late_utf8", "measure", source, small, 0, scratch, INVALID)
        small.filled(0, OUTPUT_FILL)
        invoke(prefix + ":emit_invalid_late_utf8", "line", source, output, output.length, scratch, INVALID)
        output.filled(0, OUTPUT_FILL)
        source.put(tail_byte, source.length - 1)
        if source.digest() != original_input_sha:
            raise AssertionError("Test failed to restore its late-byte mutation")
        results.append({"name": prefix, "input": case["input"], "expected": case["expected"],
                        "actual": identity(directory / "actual.json"),
                        "full_byte_equality": True, "malformed_input_sha256": malformed_sha,
                        "complete_output_tail_unchanged": True})
        del source, output, small, scratch, expected
    compiler_modules = [name for name in sys.modules if name == "hepta" or name.startswith("hepta.")]
    if compiler_modules:
        raise AssertionError("Host compiler imported by isolated native execution process")
    for fd in sealed_fds:
        os.close(fd)
    print(json.dumps({"status": "PASS", "artifact_sha256": artifact_hashes,
                      "loaded_symbols": loaded_symbols, "cases": results, "calls": calls,
                      "actual_native_call_count": len(calls),
                      "host_compiler_modules_loaded": compiler_modules,
                      "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}, sort_keys=True))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-directory", type=Path, required=True)
    parser.add_argument("--oracle-directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[2]
    if str(project) not in sys.path:
        sys.path.insert(0, str(project))
    from hia.tests.native_support import unlinked_path
    from hia.tests.test_worker_audit_jsonl_row import (
        FIELDS, LOCK, ROOT, build_rust_oracle, frame, rust_declaration,
    )
    from hia.tools.toolchain import HIA_ROOT, pinned_toolchain
    pinned_toolchain()
    native_directory = unlinked_path(args.native_directory, directory=True)
    directory = args.output.absolute()
    if (directory.is_relative_to(ROOT) or directory.is_relative_to(HIA_ROOT)
            or any(path.is_symlink() for path in (directory, *directory.parents))):
        raise ValueError("Large ABI evidence requires a new external unlinked directory")
    directory.mkdir(mode=0o700)
    artifacts, source_map = {}, {}
    for name in ("measure", "line"):
        source = "src/worker_agent/audit_jsonl_line" + ("_measure" if name == "measure" else "") + ".hepta"
        library = unlinked_path(native_directory / (name + "-selfhost.so"))
        receipt_path = unlinked_path(native_directory / (name + "-selfhost.so.receipt.json"))
        receipt = json.loads(receipt_path.read_bytes())
        migration = receipt["chain_migration"]
        compiler = unlinked_path(os.environ["HIA_NATIVE_COMPILER"])
        if (receipt.get("schema") != "trnm.hia.selfhost-build.v1" or receipt.get("ok") is not True
                or receipt.get("kind") != "shared" or receipt.get("exports") != ["f0"]
                or receipt.get("borrowed_entry_profile") != "legacy-f0-private-buffers"
                or migration.get("backend") != "selfhost"
                or receipt.get("compiler_sha256") != os.environ["HIA_NATIVE_COMPILER_SHA256"]
                or identity(compiler)["sha256"] != receipt["compiler_sha256"]
                or receipt.get("artifact_sha256") != identity(library)["sha256"]
                or migration["source_sha256"] != identity(HIA_ROOT / source)["sha256"]):
            raise ValueError("Large ABI artifact is not the exact pinned Selfhost source")
        for entry in migration["inputs"]:
            path = unlinked_path(HIA_ROOT / entry["path"])
            got = identity(path)
            if got["sha256"] != entry["sha256"]:
                raise ValueError("Native source closure changed after emission")
            if entry["path"] in source_map and source_map[entry["path"]] != got:
                raise ValueError("Native artifacts disagree about source identity")
            source_map[entry["path"]] = got
        artifacts[name] = {"path": str(library), **identity(library), "receipt": receipt,
                           "receipt_file": {"path": str(receipt_path), **identity(receipt_path)}}
    helpers = {str(path): identity(path) for path in (
        Path(__file__), ROOT / "hia/tests/test_worker_audit_jsonl_row.py",
        ROOT / "hia/tests/native_support.py", ROOT / "hia/tools/toolchain.py",
        ROOT / "trillionnium/Cargo.lock")}
    if args.oracle_directory is None:
        oracle_directory = directory / "original-oracle"
        oracle_directory.mkdir()
        oracle, oracle_proof = build_rust_oracle(oracle_directory)
        (oracle_directory / "proof.json").write_text(json.dumps(oracle_proof, indent=2, sort_keys=True) + "\n")
    else:
        oracle_directory = unlinked_path(args.oracle_directory, directory=True)
        oracle = unlinked_path(oracle_directory / "target/debug/trnm-worker-audit-jsonl-reference")
        oracle_proof = json.loads((oracle_directory / "proof.json").read_bytes())
    if (oracle_proof["oracle_sha256"] != identity(oracle)["sha256"]
            or oracle_proof["cargo_lock_sha256"] != identity(LOCK)["sha256"]
            or oracle_proof["rust_declaration_sha256"] != hashlib.sha256(rust_declaration()).hexdigest()):
        raise ValueError("Original oracle is not bound to the exact current Rust declaration and lock")
    oracle_before = identity(oracle)
    base = ["", (1 << 64) - 1, "failed_submission", "", "llm.v2", "f" * 64,
            "provider", "model", "adapter", "mcp", "default", "adapter_retry_exhausted",
            -(1 << 31), 255, 65535, (1 << 31) - 1, 255, -1]
    cases = []
    specs = ("multiple_large_utf8_fields", "control_escape_expansion", "near_journal_extent")
    for name in specs:
        row = base.copy()
        if name == specs[0]:
            row[0] = "a" * 1_200_003 + "\U00010000\x00\r\n"
            row[6] = "p" * 1_200_001 + "é\u2028"
            row[7] = "m" * 1_200_002 + '"\\\u2029'
        elif name == specs[1]:
            row[0] = "\x00" * 1_200_005 + '"\\\b\f\n\r\t\U0010ffff'
        else:
            row[0] = "j" * ((64 << 20) - 8192) + "\U00010000\x00"
        case_directory = directory / name
        case_directory.mkdir()
        typed = (json.dumps(dict(zip(FIELDS, row, strict=True)),
                            ensure_ascii=False, sort_keys=True) + "\n").encode()
        wire = frame(row)
        (case_directory / "typed.input.jsonl").write_bytes(typed)
        (case_directory / "input.wjl1.raw").write_bytes(wire)
        command = [str(oracle)]
        start = time.monotonic()
        try:
            replay = subprocess.run(command, input=typed, capture_output=True, check=False, timeout=90)
        except subprocess.TimeoutExpired as error:
            (case_directory / "oracle.stdout.raw").write_bytes(error.stdout or b"")
            (case_directory / "oracle.stderr.raw").write_bytes(error.stderr or b"")
            raise
        (case_directory / "oracle.stdout.raw").write_bytes(replay.stdout)
        (case_directory / "oracle.stderr.raw").write_bytes(replay.stderr)
        (case_directory / "oracle.command.json").write_text(json.dumps(
            {"command": command, "returncode": replay.returncode, "elapsed_seconds": time.monotonic() - start,
             "stdin": identity(case_directory / "typed.input.jsonl")}, indent=2, sort_keys=True) + "\n")
        if (replay.returncode or replay.stderr or not replay.stdout.endswith(b"\n")
                or replay.stdout.count(b"\n") != 1):
            raise AssertionError("Original Rust oracle did not produce exactly one complete JSON line")
        expected = replay.stdout[:-1]
        if len(expected) <= 1 << 20 or len(wire) <= 1 << 20:
            raise AssertionError("Large fixture no longer exceeds the private test-module cap")
        if name == specs[0] and len(expected) <= 2 << 20:
            raise AssertionError("Multiple large fields did not produce a result above 2 MiB")
        if name == specs[1] and len(expected) <= 6 * 1_200_005:
            raise AssertionError("Control character expansion case lost its six-byte escapes")
        if name == specs[2] and not (63 << 20) < len(wire) < (64 << 20):
            raise AssertionError("Near-journal typed extent fixture changed")
        (case_directory / "expected.json").write_bytes(expected)
        cases.append({"name": name, "directory": str(case_directory),
                      "input": identity(case_directory / "input.wjl1.raw"),
                      "expected": identity(case_directory / "expected.json"),
                      "typed": identity(case_directory / "typed.input.jsonl")})
        del typed, wire, expected, replay, row
    import gc
    gc.collect()
    request = {"directory": str(directory), "artifacts": artifacts, "cases": cases}
    (directory / "request.json").write_text(json.dumps(request, indent=2, sort_keys=True) + "\n")
    command = [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--worker"]
    start = time.monotonic()
    try:
        observed = subprocess.run(command, input=json.dumps(request).encode(), capture_output=True,
                                  timeout=240, check=False)
    except subprocess.TimeoutExpired as error:
        (directory / "worker.stdout.raw").write_bytes(error.stdout or b"")
        (directory / "worker.stderr.raw").write_bytes(error.stderr or b"")
        (directory / "result.json").write_text(json.dumps(
            {"status": "FAIL", "reason": "native worker timeout", "timeout_seconds": 240}, indent=2) + "\n")
        raise
    (directory / "worker.stdout.raw").write_bytes(observed.stdout)
    (directory / "worker.stderr.raw").write_bytes(observed.stderr)
    if observed.returncode or observed.stderr:
        (directory / "result.json").write_text(json.dumps(
            {"status": "FAIL", "worker_returncode": observed.returncode,
             "worker_stderr_nonempty": bool(observed.stderr)}, indent=2) + "\n")
        raise AssertionError("Large native child failed; original output and all streams retained")
    report = json.loads(observed.stdout)
    if (report.get("status") != "PASS" or report.get("actual_native_call_count") != 18
            or report.get("artifact_sha256") != {key: item["sha256"] for key, item in artifacts.items()}
            or report.get("host_compiler_modules_loaded") != []
            or set(report.get("loaded_symbols", {})) != {"measure", "line"}
            or len(report.get("cases", [])) != 3
            or any(len({item[key] for item in report["loaded_symbols"].values()}) != 2
                   for key in ("sealed_fd", "library_handle", "function_pointer"))
            or any(item.get("text_full_byte_equality") is not True or not item.get("executable_loads")
                   or any(load.get("full_byte_equality") is not True for load in item["executable_loads"])
                   for item in report["loaded_symbols"].values())):
        raise AssertionError("Incomplete or unrelated large native observation")
    for case in cases:
        here = Path(case["directory"])
        if (here / "actual.json").read_bytes() != (here / "expected.json").read_bytes():
            raise AssertionError("Parent complete native/original byte comparison differs")
    for relative, expected in source_map.items():
        if identity(unlinked_path(HIA_ROOT / relative)) != expected:
            raise AssertionError("Native source closure changed during observation")
    for path, expected in helpers.items():
        if identity(unlinked_path(Path(path))) != expected:
            raise AssertionError("Validation helper changed during observation")
    if identity(oracle) != oracle_before:
        raise AssertionError("Original Rust oracle changed during observation")
    result = {"schema": "trnm.worker-audit-jsonl-line-large-native.v1", "status": "PASS",
              "native": report, "artifacts": artifacts, "source_map": source_map,
              "helpers": helpers, "oracle": {"path": str(oracle), **oracle_before, "proof": oracle_proof},
              "cases": cases, "elapsed_seconds": time.monotonic() - start,
              "scope": "complete typed row serialization, not Worker CLI or whole-chain delivery",
              "direct_or_native_module_caps_modified": False}
    (directory / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "PASS", "actual_native_call_count": 18, "cases": cases,
                      "result": identity(directory / "result.json")}, sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        _worker()
    else:
        main()
