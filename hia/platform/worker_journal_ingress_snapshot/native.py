"""Ordinary observation of freshly built native ingress snapshot owners.

This process moves owned bytes and calls the public API. It does not parse JSON,
construct records, hash journals for the owner, or replace native business code.
"""
from pathlib import Path
import ctypes
import fcntl
import hashlib
import json
import os
import resource
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.worker_journal_ingress_snapshot import contract

FILL = b"\xa7"


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class Record(ctypes.Structure):
    _fields_ = [("encoded", ctypes.c_void_p), ("encoded_length", ctypes.c_uint64),
                ("physical_line", ctypes.c_uint64), ("raw_offset", ctypes.c_uint64),
                ("raw_length", ctypes.c_uint64)]


def readonly_mapping(address, length):
    for line in Path("/proc/self/maps").read_text().splitlines():
        extent, permissions, *_ = line.split()
        begin, end = (int(value, 16) for value in extent.split("-"))
        if begin <= address and address + length <= end:
            contract.require(permissions[:3] == "r--", "Snapshot allocation is not read-only/non-executable")
            return {"permissions": permissions, "complete_allocation_in_mapping": True}
    raise ValueError("Complete owned snapshot mapping was not observed")


def observe(request):
    directory = Path(request["directory"])
    directory.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    def stage(name):
        with (directory / "stages.jsonl").open("a") as stream:
            stream.write(json.dumps({"stage": name, "seconds": time.monotonic() - started}) + "\n")
    stage("start")
    library_path = Path(request["library"]["path"])
    contract.require(identity(library_path) == request["library"]["identity"], "Snapshot native product changed")
    library = ctypes.CDLL(str(library_path))
    functions = {}
    for name in ("read", "view", "metadata", "record", "digest", "release"):
        function = getattr(library, "trnm_worker_journal_ingress_snapshot_" + name + "_v1")
        function.restype = ctypes.c_uint64
        functions[name] = function
    functions["read"].argtypes = (ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_void_p)
    functions["view"].argtypes = (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    functions["metadata"].argtypes = (ctypes.c_void_p, ctypes.c_void_p)
    functions["record"].argtypes = (ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p)
    functions["digest"].argtypes = (ctypes.c_void_p, ctypes.c_void_p)
    functions["release"].argtypes = (ctypes.c_void_p,)
    raw_path = bytes.fromhex(request["path_hex"])
    supplied = ctypes.create_string_buffer(raw_path, max(1, len(raw_path)))
    marker = 0x13579
    owner = ctypes.c_void_p(marker)
    error = ctypes.create_string_buffer(FILL * contract.ERROR_BYTES, contract.ERROR_BYTES)
    status = functions["read"](supplied, len(raw_path), ctypes.byref(owner), error)
    stage("native-read-returned")
    contract.require(supplied.raw[:len(raw_path)] == raw_path, "Snapshot read changed borrowed path")
    (directory / "error.bin").write_bytes(error.raw)
    result = {"schema": "trnm.worker-journal-ingress-snapshot-observation.v1", "status": status,
              "owner_published": status == 0, "error_sha256": hashlib.sha256(error.raw).hexdigest(),
              "ordinary_public_calls": 1, "record_calls": 0}
    if status:
        contract.require(owner.value == marker, "Failed snapshot read published or changed an owner")
        result["owner_output_unchanged"] = True
        (directory / "observation.json").write_text(json.dumps(result, indent=2) + "\n")
        return result
    contract.require(owner.value not in (None, marker), "Successful snapshot did not publish an owner")
    live = True
    def call(name, *args):
        value = functions[name](*args)
        result["ordinary_public_calls"] += 1
        contract.require(value == 0, "Public snapshot operation refused: " + name + ": " + str(value))
    try:
        metadata = (ctypes.c_uint64 * 20)()
        call("metadata", owner, metadata)
        blob_pointer, blob_length = ctypes.c_void_p(), ctypes.c_uint64()
        call("view", owner, ctypes.byref(blob_pointer), ctypes.byref(blob_length))
        contract.require(blob_pointer.value == owner.value and metadata[1] == blob_length.value
                         and metadata[2] == 2, "Immutable snapshot view differs")
        digest_buffer = ctypes.create_string_buffer(FILL * 49, 49)
        call("digest", owner, digest_buffer)
        contract.require(digest_buffer.raw[32:] == FILL * 17, "Digest copy changed caller suffix")
        actual_digest = digest_buffer.raw[:32]
        blob = ctypes.string_at(blob_pointer, blob_length.value)
        contract.require(blob[:160] == bytes(metadata), "Snapshot metadata differs from the immutable view")
        header, records = contract.inspect_blob(blob, 2)
        stage("complete-view-validated")
        contract.require(metadata[13] >= blob_length.value + contract.PRIVATE_TAIL_BYTES,
                         "Snapshot allocation does not cover its private digest")
        result.update({"digest_hex": actual_digest.hex(), "metadata": list(metadata),
                       "view_sha256": hashlib.sha256(blob).hexdigest(),
                       "readonly": readonly_mapping(owner.value, metadata[13])})
        for index, (line, offset, raw_length, packet) in enumerate(records):
            record = Record()
            call("record", owner, index, ctypes.byref(record))
            result["record_calls"] += 1
            expected_at = struct.unpack_from("<Q", blob, 160 + 40 * index + 24)[0]
            contract.require(record.encoded == owner.value + expected_at
                             and (record.encoded_length, record.physical_line, record.raw_offset, record.raw_length)
                             == (len(packet), line, offset, raw_length), "Public record view metadata differs")
            contract.require(ctypes.string_at(record.encoded, record.encoded_length) == packet,
                             "Public record packet differs from immutable owned bytes")
        untouched = ctypes.create_string_buffer(FILL * 40, 40)
        refused = functions["record"](owner, metadata[3], untouched)
        result["ordinary_public_calls"] += 1
        contract.require(refused == (4 << 32 | 3) and untouched.raw == FILL * 40,
                         "Out-of-range public record changed caller output")
        stage("all-public-records-observed")
        (directory / "view.bin").write_bytes(blob)
        (directory / "digest.bin").write_bytes(actual_digest)

        if request.get("pack"):
            pack = request["pack"]
            pack_path = Path(pack["path"])
            contract.require(identity(pack_path) == pack["identity"], "Actual HIA ingress packer changed")
            pack_library = ctypes.CDLL(str(pack_path))
            packer = pack_library.f0
            packer.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
            packer.restype = ctypes.c_uint64
            empty = ctypes.create_string_buffer(b"x", 1)
            work = ctypes.create_string_buffer(FILL * 81, 81)
            measured = packer(blob_pointer, blob_length.value, empty, 0, work, 81)
            stage("native-pack-measured")
            contract.require(measured == 0xfffffffe and empty.raw == b"x" and work.raw[64:] == FILL * 17,
                             "HIA ingress packing measurement differs")
            required, count = struct.unpack_from("<2Q", work.raw)
            contract.require(count == metadata[3] and 16 <= required < 0xfffffffb,
                             "HIA ingress packer extent differs")
            output = ctypes.create_string_buffer(FILL * (required + 17), required + 17)
            emitted = packer(blob_pointer, blob_length.value, output, required + 17, work, 81)
            stage("native-pack-emitted")
            contract.require(emitted == required and output.raw[required:] == FILL * 17
                             and work.raw[64:] == FILL * 17, "HIA ingress packer changed owned suffixes")
            packed = output.raw[:required]
            contract.require(packed[:16] == b"WJINGE01" + struct.pack("<Q", count), "Packed wire header differs")
            position = 16
            for _, _, _, packet in records:
                body = packet[272:]
                contract.require(packed[position:position + len(body)] == body, "HIA packing changed a typed field")
                position += len(body)
            contract.require(position == len(packed), "HIA packer left trailing bytes")
            (directory / "packed.bin").write_bytes(packed)
            result["packing"] = {"calls": 2, "bytes": required, "record_count": count,
                                 "sha256": hashlib.sha256(packed).hexdigest(),
                                 "direct_borrow_of_actual_snapshot": True,
                                 "all_fields_and_owned_suffixes_equal": True}

        if request.get("lifetime"):
            path = os.fsdecode(raw_path)
            descriptor = os.open(path, os.O_WRONLY)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                os.ftruncate(descriptor, 0)
                contract.require(os.write(descriptor, b"{}\n") == 3, "Lifetime fixture rewrite failed")
            finally:
                os.close(descriptor)
            candidate = ctypes.c_void_p(owner.value)
            next_error = ctypes.create_string_buffer(FILL * contract.ERROR_BYTES, contract.ERROR_BYTES)
            next_status = functions["read"](supplied, len(raw_path), ctypes.byref(candidate), next_error)
            result["ordinary_public_calls"] += 1
            contract.require(next_status >> 32 == 9 and candidate.value == owner.value,
                             "Later invalid file published an owner or changed the original")
            os.unlink(path)
            ctypes.memset(supplied, ord("?"), len(raw_path))
            after = ctypes.create_string_buffer(FILL * 49, 49)
            call("digest", owner, after)
            contract.require(after.raw == actual_digest + FILL * 17
                             and ctypes.string_at(blob_pointer, blob_length.value) == blob,
                             "Snapshot changed after independent file/path lifetime ended")
            result["lifetime"] = {"path_buffer_changed": True, "source_file_rewritten_and_unlinked": True,
                                  "original_digest_and_full_view_unchanged": True,
                                  "source_lock_released": True, "later_invalid_read_status": next_status}
        call("release", owner)
        live = False
        stage("owner-released")
        contract.require(digest_buffer.raw[:32] == actual_digest, "Digest scalar copy changed after release")
        contract.require(identity(library_path) == request["library"]["identity"], "Snapshot product changed during calls")
        (directory / "observation.json").write_text(json.dumps(result, indent=2) + "\n")
        return result
    finally:
        if live:
            value = functions["release"](owner)
            contract.require(value == 0, "Cleanup failed after snapshot observation")


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    print(json.dumps(observe(json.load(sys.stdin))))
