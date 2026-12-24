"""Explicit large-span Selfhost ABI qualification for the WIG2 production domain.

This opt-in utility owns a separate disposable process and resource limit.
It never widens NativeModule or the Direct wrapper's existing 1 MiB caps.
Build the three original-profile shared artifacts first, then invoke with
--native-directory and an absent external --output directory.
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

COUNT = 100000
INPUT_BYTES = 35400008
WIRE_BOUND = 46400040
SCRATCH_BYTES = 93027440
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
    for name in ("group", "measure", "wire"):
        spec = request["artifacts"][name]
        raw = Path(spec["path"]).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != spec["sha256"]:
            raise AssertionError("Large ABI artifact changed before capture")
        fd = os.memfd_create("trnm-hia-index-large-" + name, os.MFD_ALLOW_SEALING)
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
    if (len({item["sealed_fd"] for item in loaded_symbols.values()}) != 3
            or len({item["library_handle"] for item in loaded_symbols.values()}) != 3
            or len({item["function_pointer"] for item in loaded_symbols.values()}) != 3
            or any(item["seals"] != 15 for item in loaded_symbols.values())):
        raise AssertionError("Distinct pinned native libraries did not bind distinct sealed entrypoints")

    calls = []
    def invoke(label, name, source, source_length, output, output_length, scratch, scratch_length, want):
        if any(length < 0 or length > span.length for span, length in (
                (source, source_length), (output, output_length), (scratch, scratch_length))):
            raise AssertionError("Native test span exceeds its backing allocation")
        before = source.digest(source_length)
        start = time.monotonic()
        raw = libraries[name][1](source.ptr, source_length, output.ptr, output_length,
                                 scratch.ptr, scratch_length)
        elapsed = time.monotonic() - start
        status, value = raw >> 32, raw & 0xffffffff
        if status != 0 or value != want:
            raise AssertionError((label, "ABI or return mismatch", status, value, want))
        after = source.digest(source_length)
        if after != before:
            raise AssertionError("Native call changed its complete read-only input")
        for span in (source, output, scratch):
            span.guards()
        calls.append({"name": label, "entry": name, "abi_status": status, "value": value,
                      "input_bytes": source_length, "input_sha256_before": before,
                      "input_sha256_after": after, "output_span_bytes": output_length,
                      "scratch_span_bytes": scratch_length, "elapsed_seconds": elapsed,
                      "external_guards_unchanged": True})
        return value

    directory = Path(request["directory"])
    data = (directory / "input.wig2.raw").read_bytes()
    expected_wire = (directory / "expected.wix1.raw").read_bytes()
    expected_json = (directory / "expected.index.json").read_bytes()
    if len(data) != INPUT_BYTES or data[:8] != struct.pack("<4sI", b"WIG2", COUNT):
        raise AssertionError("Large fixture is not the complete maximum-width production frame")
    source = Span(len(data), 0)
    source.put(data)
    input_sha = source.digest()
    del data
    wire = Span(WIRE_BOUND + 37, OUTPUT_FILL)
    scratch = Span(SCRATCH_BYTES + 41, SCRATCH_FILL)
    invoke("full_100000_group", "group", source, source.length, wire, wire.length,
           scratch, scratch.length, len(expected_wire))
    if wire.bytes(len(expected_wire)) != expected_wire:
        raise AssertionError("Full native grouped wire differs byte-for-byte from the independent oracle")
    wire.filled(len(expected_wire), OUTPUT_FILL)
    scratch.filled(SCRATCH_BYTES, SCRATCH_FILL)
    (directory / "actual.wix1.raw").write_bytes(wire.bytes(len(expected_wire)))
    complete_scratch_sha = scratch.digest()

    small_output = Span(71, OUTPUT_FILL)
    small_scratch = Span(43, SCRATCH_FILL)
    invoke("full_wix1_measure", "measure", wire, len(expected_wire),
           small_output, small_output.length, small_scratch, small_scratch.length, len(expected_json))
    small_output.filled(0, OUTPUT_FILL)
    small_scratch.filled(0, SCRATCH_FILL)
    rendered = Span(len(expected_json) + 73, OUTPUT_FILL)
    invoke("original_full_wix1_emit", "wire", wire, len(expected_wire),
           rendered, rendered.length, small_scratch, small_scratch.length, len(expected_json))
    if rendered.bytes(len(expected_json)) != expected_json:
        raise AssertionError("Original native serializer differs byte-for-byte from the full oracle")
    rendered.filled(len(expected_json), OUTPUT_FILL)
    small_scratch.filled(0, SCRATCH_FILL)
    (directory / "actual.index.json").write_bytes(rendered.bytes(len(expected_json)))

    # The final map's final ordinal is rejected only after the earlier maps
    # and their complete keys and hit lists have been traversed.
    original_ordinal = wire.bytes(4, len(expected_wire) - 4)
    if original_ordinal != struct.pack("<I", COUNT - 1):
        raise AssertionError("Large fixture lost its last-map late-invalid position")
    wire.put(struct.pack("<I", COUNT), len(expected_wire) - 4)
    late_wire_sha = wire.digest(len(expected_wire))
    for name in ("measure", "wire"):
        invoke("late_invalid_full_wix1_" + name, name, wire, len(expected_wire),
               small_output, small_output.length, small_scratch, small_scratch.length, INVALID)
        small_output.filled(0, OUTPUT_FILL)
        small_scratch.filled(0, SCRATCH_FILL)
    wire.put(original_ordinal, len(expected_wire) - 4)
    if wire.bytes(len(expected_wire)) != expected_wire:
        raise AssertionError("Large test failed to restore the original native wire")

    wire.fill(OUTPUT_FILL)
    invoke("full_100000_short_output", "group", source, source.length,
           wire, len(expected_wire) - 1, scratch, scratch.length, INSUFFICIENT)
    wire.filled(0, OUTPUT_FILL)
    scratch.filled(SCRATCH_BYTES, SCRATCH_FILL)

    original_last = source.bytes(1, source.length - 1)
    source.put(b"\x00", source.length - 1)
    late_row_sha = source.digest()
    invoke("full_100000_late_invalid_row", "group", source, source.length,
           small_output, small_output.length, scratch, scratch.length, INVALID)
    small_output.filled(0, OUTPUT_FILL)
    scratch.filled(SCRATCH_BYTES, SCRATCH_FILL)
    source.put(original_last, source.length - 1)
    if source.digest() != input_sha:
        raise AssertionError("Large test failed to restore its original complete WIG2 input")

    scratch.fill(SCRATCH_FILL)
    invoke("full_100000_short_scratch", "group", source, source.length,
           small_output, small_output.length, scratch, SCRATCH_BYTES - 1, INSUFFICIENT)
    small_output.filled(0, OUTPUT_FILL)
    scratch.filled(0, SCRATCH_FILL)
    host_compilers = [name for name in sys.modules if name.startswith("hepta")]
    if host_compilers:
        raise AssertionError("Native invocation child imported a host compiler")
    result = {
        "status": "PASS", "rows": COUNT, "input_bytes": source.length,
        "input_sha256": input_sha, "max_frame_bytes_observed": INPUT_BYTES,
        "scratch_contract_bytes": SCRATCH_BYTES, "scratch_span_bytes": scratch.length,
        "scratch_after_success_sha256": complete_scratch_sha,
        "group_output_bound": WIRE_BOUND, "group_output_span_bytes": wire.length,
        "wire_bytes": len(expected_wire), "json_bytes": len(expected_json),
        "wire_full_byte_equality": True, "json_full_byte_equality": True,
        "late_wire_mutation": {"offset": len(expected_wire) - 4, "bytes_hex": struct.pack("<I", COUNT).hex(),
                               "sha256": late_wire_sha},
        "late_row_mutation": {"offset": source.length - 1, "bytes_hex": "00", "sha256": late_row_sha},
        "calls": calls, "actual_native_call_count": len(calls),
        "artifact_sha256": artifact_hashes, "loaded_symbols": loaded_symbols,
        "host_compiler_modules_loaded": host_compilers,
        "resource_limits": {"address_space_bytes": 1024 << 20, "cpu_seconds": 180},
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scratch_is_not_total_memory": True,
        "direct_large_domain_claim": False, "existing_native_module_caps_changed": False,
    }
    for fd in sealed_fds:
        os.close(fd)
    print(json.dumps(result, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from hia.tests.native_support import unlinked_path
    from hia.tests.test_worker_audit_index_group import row
    from hia.tests.test_worker_audit_index_group_wig2 import frame, oracle, scratch_bytes
    from hia.tools.toolchain import HIA_ROOT, pinned_toolchain
    pinned_toolchain()
    native_directory = unlinked_path(args.native_directory, directory=True)
    directory = args.output.absolute()
    if directory.is_relative_to(root) or any(path.is_symlink() for path in (directory, *directory.parents)):
        raise ValueError("Large ABI evidence must use a new external unlinked directory")
    directory.mkdir(mode=0o700)
    artifacts, source_map = {}, {}
    sources = {"group": "src/worker_agent/audit_index_group_wig2.hepta",
               "measure": "src/worker_agent/audit_index_wire_measure.hepta",
               "wire": "src/worker_agent/audit_index_wire.hepta"}
    for name, source in sources.items():
        library = unlinked_path(native_directory / ("selfhost-" + name + ".so"))
        receipt_path = unlinked_path(native_directory / ("selfhost-" + name + ".receipt.json"))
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
            raise ValueError("Large ABI library is not the exact current pinned Selfhost artifact")
        for entry in migration["inputs"]:
            path = unlinked_path(HIA_ROOT / entry["path"])
            got = identity(path)
            if got["sha256"] != entry["sha256"]:
                raise ValueError("Large ABI source closure changed since native emission")
            if entry["path"] in source_map and source_map[entry["path"]] != got:
                raise ValueError("Native artifacts disagree about a source identity")
            source_map[entry["path"]] = got
        artifacts[name] = {"path": str(library), **identity(library), "receipt": receipt,
                           "receipt_file": {"path": str(receipt_path), **identity(receipt_path)}}
    helper_paths = [Path(__file__), root / "hia/tests/test_worker_audit_index_group_wig2.py",
                    root / "hia/tests/test_worker_audit_index_group.py",
                    root / "hia/tests/test_worker_audit_index_wire.py",
                    root / "hia/tests/native_support.py", root / "hia/tools/toolchain.py",
                    root / "hia/toolchain.lock.json"]
    helpers = {path.relative_to(root).as_posix(): identity(path) for path in helper_paths}
    rows = [row(i if i != COUNT - 1 else (1 << 64) - 1, "failed_submission",
                provider='A"\\' + "x" * 61, model="M" + "x" * 127,
                agent_protocol="mcp", compliance_profile="c" * 64,
                provenance_fingerprint="f" * 64) for i in range(COUNT)]
    data = frame(rows)
    expected_wire, expected_json, index = oracle(rows)
    if (len(data) != INPUT_BYTES or scratch_bytes(COUNT) != SCRATCH_BYTES
            or max(i for hits in index["by_task_id"].values() for i in hits) != COUNT - 1
            or index["by_model"]["M" + "x" * 127] != list(range(COUNT))
            or len(index["by_task_id"]) != COUNT
            or list(index["by_task_id"])[:3] != ["0", "1", "10"]
            or list(index["by_task_id"]).index("10") >= list(index["by_task_id"]).index("2")):
        raise AssertionError("Full-domain test fixture lost its specified coverage")
    (directory / "input.wig2.raw").write_bytes(data)
    (directory / "expected.wix1.raw").write_bytes(expected_wire)
    (directory / "expected.index.json").write_bytes(expected_json)
    del data, expected_wire, expected_json, rows, index
    import gc
    gc.collect()
    request = {"directory": str(directory), "artifacts": artifacts}
    (directory / "request.json").write_text(json.dumps(request, indent=2, sort_keys=True) + "\n")
    command = [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--worker"]
    start = time.monotonic()
    try:
        observed = subprocess.run(command, input=json.dumps(request).encode(), capture_output=True,
                                  timeout=240, check=False)
    except subprocess.TimeoutExpired as error:
        (directory / "worker.stdout.raw").write_bytes(error.stdout or b"")
        (directory / "worker.stderr.raw").write_bytes(error.stderr or b"")
        (directory / "result.json").write_text(json.dumps({"status": "FAIL", "reason": "worker timeout",
                                                         "timeout_seconds": 240}, indent=2) + "\n")
        raise
    (directory / "worker.stdout.raw").write_bytes(observed.stdout)
    (directory / "worker.stderr.raw").write_bytes(observed.stderr)
    if observed.returncode != 0 or observed.stderr:
        (directory / "result.json").write_text(json.dumps({"status": "FAIL",
            "worker_returncode": observed.returncode, "worker_stderr_nonempty": bool(observed.stderr)},
            indent=2) + "\n")
        raise AssertionError("Large native ABI child failed; raw stdout/stderr retained")
    report = json.loads(observed.stdout)
    if (report.get("status") != "PASS" or report.get("actual_native_call_count") != 8
            or report.get("artifact_sha256") != {name: item["sha256"] for name, item in artifacts.items()}
            or report.get("host_compiler_modules_loaded") != []
            or set(report.get("loaded_symbols", {})) != {"group", "measure", "wire"}
            or any(len({item[key] for item in report["loaded_symbols"].values()}) != 3
                   for key in ("sealed_fd", "library_handle", "function_pointer"))
            or any(item.get("text_full_byte_equality") is not True or not item.get("executable_loads")
                   or any(load.get("full_byte_equality") is not True for load in item["executable_loads"])
                   for item in report["loaded_symbols"].values())):
        raise AssertionError("Incomplete or unrelated large native ABI observation")
    for name in ("wix1.raw", "index.json"):
        if (directory / ("actual." + name)).read_bytes() != (directory / ("expected." + name)).read_bytes():
            raise AssertionError("Parent full-byte native output comparison differs")
    for relative, expected in source_map.items():
        if identity(unlinked_path(HIA_ROOT / relative)) != expected:
            raise AssertionError("Native source closure changed during large observation")
    for relative, expected in helpers.items():
        if identity(unlinked_path(root / relative)) != expected:
            raise AssertionError("Test harness source changed during large observation")
    for name, artifact in artifacts.items():
        if identity(unlinked_path(artifact["path"])) != {k: artifact[k] for k in ("bytes", "sha256")}:
            raise AssertionError("Native artifact changed during large observation")
        if identity(unlinked_path(artifact["receipt_file"]["path"])) != {
                k: artifact["receipt_file"][k] for k in ("bytes", "sha256")}:
            raise AssertionError("Native build receipt changed during large observation")
    report.update({
        "schema": "trnm.worker-audit-index-wig2-large-selfhost-abi.v1",
        "worker_returncode": observed.returncode, "elapsed_seconds": time.monotonic() - start,
        "source_map_before_after": source_map, "harness_before_after": helpers,
        "artifacts": artifacts, "test_oracle": "independent Python maps; native receives only complete rows",
        "production_worker_cli_executed": False, "cargo_used": False,
        "files": {path.name: identity(path) for path in sorted(directory.iterdir()) if path.is_file()},
    })
    (directory / "result.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: report[key] for key in (
        "status", "rows", "input_bytes", "wire_bytes", "json_bytes", "scratch_contract_bytes",
        "actual_native_call_count", "max_rss_kib", "elapsed_seconds")}, sort_keys=True), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        _worker()
    else:
        main()
