"""Fresh-process observations through the public v2 snapshot and diagnostic API."""
from pathlib import Path
import ctypes
import hashlib
import json
import os
import resource
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.worker_journal_ingress_snapshot_v2 import contract
from hia.platform.worker_journal_ingress_snapshot.native import readonly_mapping, Record

FILL = b"\xa7"
MARKER = 0x13579


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def run(request):
    directory = Path(request["directory"])
    directory.mkdir(parents=True, exist_ok=False)
    library = Path(request["library"])
    contract.require(identity(library) == request["library_identity"], "V2 native product differs")
    native = ctypes.CDLL(str(library))
    functions = {}
    for name, arguments in {
        "read": (ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p),
        "view": (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p),
        "metadata": (ctypes.c_void_p, ctypes.c_void_p),
        "record": (ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p),
        "digest": (ctypes.c_void_p, ctypes.c_void_p),
        "release": (ctypes.c_void_p,),
        "diagnostic_view": (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p),
        "diagnostic_context": (ctypes.c_void_p, ctypes.c_void_p),
        "diagnostic_release": (ctypes.c_void_p,),
    }.items():
        function = getattr(native, "trnm_worker_journal_ingress_snapshot_" + name + "_v2")
        function.argtypes = arguments
        function.restype = ctypes.c_uint64
        functions[name] = function
    results = []
    for case in request["cases"]:
        out = directory / case["name"]
        out.mkdir()
        raw_path = os.fsencode(case["path"])
        path = ctypes.create_string_buffer(raw_path, len(raw_path))
        snapshot, diagnostic = ctypes.c_void_p(MARKER), ctypes.c_void_p(MARKER)
        error = ctypes.create_string_buffer(FILL * 337, 337)
        status = functions["read"](path, len(raw_path), ctypes.byref(snapshot), error, ctypes.byref(diagnostic))
        contract.require(path.raw == raw_path and error.raw[320:] == FILL * 17,
                         "V2 read changed a borrowed path or error suffix")
        error_bytes = error.raw[:320]
        (out / "error.raw").write_bytes(error_bytes)
        row = {"name": case["name"], "status": status, "snapshot_published": status == 0,
               "diagnostic_published": status >> 32 == 9}
        if status == 0:
            contract.require(snapshot.value not in (None, MARKER) and diagnostic.value == MARKER,
                             "Snapshot success published the wrong outputs")
            pointer, length = ctypes.c_void_p(), ctypes.c_uint64()
            contract.require(functions["view"](snapshot, ctypes.byref(pointer), ctypes.byref(length)) == 0,
                             "V2 snapshot view refused")
            blob = ctypes.string_at(pointer, length.value)
            header, records = contract.inspect_blob(blob, 2)
            metadata = (ctypes.c_uint64 * 20)()
            digest = ctypes.create_string_buffer(FILL * 49, 49)
            contract.require(functions["metadata"](snapshot, metadata) == 0 and bytes(metadata) == blob[:160],
                             "V2 snapshot metadata differs")
            contract.require(functions["digest"](snapshot, digest) == 0 and digest.raw[32:] == FILL * 17,
                             "V2 digest copy differs")
            row["readonly"] = readonly_mapping(snapshot.value, header[13])
            for index, (line, offset, raw_length, packet) in enumerate(records):
                record = Record()
                contract.require(functions["record"](snapshot, index, ctypes.byref(record)) == 0,
                                 "V2 record view refused")
                contract.require((record.encoded_length, record.physical_line, record.raw_offset, record.raw_length)
                                 == (len(packet), line, offset, raw_length)
                                 and ctypes.string_at(record.encoded, record.encoded_length) == packet,
                                 "V2 public record changed a field")
            (out / "view.raw").write_bytes(blob)
            (out / "digest.raw").write_bytes(digest.raw[:32])
            row["records"] = len(records)
            contract.require(functions["release"](snapshot) == 0, "Snapshot release refused")
            row["released"] = True
        elif status >> 32 == 9:
            contract.require(snapshot.value == MARKER and diagnostic.value not in (None, MARKER),
                             "Typed failure published the wrong owner")
            pointer, length = ctypes.c_void_p(), ctypes.c_uint64()
            context = ctypes.create_string_buffer(FILL * 49, 49)
            contract.require(functions["diagnostic_view"](diagnostic, ctypes.byref(pointer), ctypes.byref(length)) == 0
                             and functions["diagnostic_context"](diagnostic, context) == 0
                             and context.raw[32:] == FILL * 17, "Diagnostic public view/context refused")
            blob = ctypes.string_at(pointer, length.value)
            header, string = contract.inspect_diagnostic(blob)
            contract.require(blob[32:288] == error_bytes[64:] and header[5] == status & 0xffffffff,
                             "Diagnostic changed the first failed decoder header")
            context_words = struct.unpack("<4Q", context.raw[:32])
            outer = struct.unpack("<8Q", error_bytes[:64])
            contract.require(context_words[:3] == outer[3:6], "Diagnostic physical coordinates changed")
            row["readonly"] = readonly_mapping(diagnostic.value, 64 + length.value)
            (out / "diagnostic.raw").write_bytes(blob)
            (out / "context.raw").write_bytes(context.raw[:32])
            row.update(string_present=string is not None, string_bytes=0 if string is None else len(string),
                       physical_line=context_words[0])
            if case.get("lifetime"):
                # Only the observer's own fixture changes. No decoder or native
                # call receives its contents again after the failed read.
                Path(case["path"]).write_bytes(b"{}\n")
                Path(case["path"]).unlink()
                ctypes.memset(path, ord("?"), len(raw_path))
                again, again_length = ctypes.c_void_p(), ctypes.c_uint64()
                contract.require(functions["diagnostic_view"](diagnostic, ctypes.byref(again), ctypes.byref(again_length)) == 0
                                 and again.value == pointer.value and again_length.value == length.value
                                 and ctypes.string_at(again, again_length.value) == blob,
                                 "Diagnostic depended on the later path or file lifetime")
                row["retained_after_path_and_file_lifetime"] = True
            contract.require(functions["diagnostic_release"](diagnostic) == 0, "Diagnostic release refused")
            row["released"] = True
        else:
            contract.require(snapshot.value == diagnostic.value == MARKER,
                             "Reader/private refusal published an owner")
            row["both_output_slots_unchanged"] = True
        results.append(row)
    contract.require(identity(library) == request["library_identity"], "V2 native product changed during execution")
    result = {"schema": "trnm.worker-ingress-snapshot-v2-observations.v1", "cases": results,
              "runtime_host_business_parser": False, "snapshot_v1_unchanged": True}
    (directory / "observations.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    print(json.dumps(run(json.load(sys.stdin))))
