"""Actual 100000-record and 64 MiB boundaries in separate private processes.

This runner does not widen the ordinary NativeModule fixture. Each process owns
its buffers, retains the 60-second bound, and has an explicit 1 GiB address limit.
"""
from __future__ import annotations
import argparse
import ctypes
from hashlib import sha256
import json
import lzma
import os
from pathlib import Path
import struct
import sys
import time
from . import build, cases, qualify as ordinary

LIMIT = 64 << 20
require, identity, save = build.require, build.identity, build.save
FILL = b"\xa7"


def fixture(spec):
    row = cases.typed.base_record()
    row.update(task_id=17, status="COMMIT_QUEUED")
    if spec["kind"] == "count":
        records = [row] * 100000
    elif spec["kind"] == "json":
        row["text"] = "x" * (spec["target"] - spec["empty_json_bytes"])
        records = [row]
    elif spec["kind"] == "large-status":
        row["status"] = " " * (LIMIT + 1) + "COMMIT_QUEUED"
        records = [row]
    elif spec["kind"] == "large-replaced-string":
        row["commit_tx_hash"] = "x" * (LIMIT + 1)
        records = [row]
    elif spec["kind"] == "large-unmatched":
        row["text"] = "x" * (LIMIT + 1)
        row["status"] = "invalid-state-is-not-parsed"
        records = [row]
    elif spec["kind"] == "baseline":
        records = [row]
    else:
        raise ValueError("Unknown large typed fixture")
    return cases.Case(spec["name"], records, task=17 if spec.get("matching", True) else 18,
                      target=spec.get("target_state", 3), commit=None, reveal=None, reason="", group="large")


def load_entry(path, digest):
    import fcntl
    raw = Path(path).read_bytes()
    require(sha256(raw).hexdigest() == digest, "Large native artifact changed")
    fd = os.memfd_create("ingress-update-large", os.MFD_ALLOW_SEALING)
    try:
        position = 0
        while position < len(raw):
            got = os.write(fd, raw[position:])
            require(got > 0, "Short actual artifact capture")
            position += got
        fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        library = ctypes.CDLL("/proc/self/fd/" + str(fd))
    except BaseException:
        os.close(fd)
        raise
    function = library.f0
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    # Retain this descriptor until both images are released. Closing it here
    # permits a later memfd to reuse the same /proc/self/fd path, which dlopen
    # can resolve to its cached first image instead of the new file.
    return library, function, fd


def worker(request_path):
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    request = json.loads(Path(request_path).read_bytes())
    raw = lzma.decompress(Path(request["input"]).read_bytes())
    require(identity(raw) == request["input_identity"], "Large private input changed")
    update_library, update, update_fd = load_entry(request["update"], request["update_sha256"])
    encode_library, encoder, encoder_fd = load_entry(request["encoder"], request["encoder_sha256"])
    require(update_fd != encoder_fd and update_library._handle != encode_library._handle
            and ctypes.cast(update, ctypes.c_void_p).value != ctypes.cast(encoder, ctypes.c_void_p).value,
            "The two independently captured native entries alias")
    source = ctypes.create_string_buffer(raw + FILL * 17, len(raw) + 17)
    capacity = request["updated_capacity"]
    output = ctypes.create_string_buffer(FILL * (capacity + 17), capacity + 17)
    work = ctypes.create_string_buffer(FILL * 289, 289)
    started = time.monotonic()
    status = update(source, len(raw), output, capacity, work, 289)
    require(status in (0, 1), "Large native update failed or trapped")
    require(source.raw == raw + FILL * 17 and work.raw[256:] == FILL * 33,
            "Large update changed input or workspace canary")
    metadata = struct.unpack_from("<8Q", work.raw)
    require(list(metadata) == request["metadata"], "Large update metadata differs")
    used = metadata[4]
    require(output.raw[used:] == FILL * (capacity + 17 - used), "Large update suffix changed")
    updated = output.raw[:used]
    require(identity(updated) == request["updated_identity"], "Large update fields differ")
    result = {"status": status, "input": identity(raw), "updated": identity(updated),
              "metadata": metadata, "update_seconds": time.monotonic() - started,
              "input_and_output_canaries": True, "workspace_suffix": True, "native_images_distinct": True}
    if status == 0:
        encode_capacity = request["encode_capacity"]
        encoded = ctypes.create_string_buffer(FILL * (encode_capacity + 17), encode_capacity + 17)
        scratch = ctypes.create_string_buffer(FILL * 160, 160)
        started = time.monotonic()
        encoded_status = encoder(output, used, encoded, encode_capacity, scratch, 160)
        require(encoded_status >> 32 == 0 and output.raw[:used] == updated
                and output.raw[used:] == FILL * (capacity + 17 - used)
                and scratch.raw[128:] == FILL * 32, "Large encoder ABI or source/canary differs")
        result.update(encoder_status=encoded_status, encoder_seconds=time.monotonic() - started)
        if encoded_status <= LIMIT:
            payload = encoded.raw[:encoded_status]
            require(encoded.raw[encoded_status:] == FILL * (encode_capacity + 17 - encoded_status),
                    "Large encoded suffix changed")
            result["encoded"] = ordinary.retain(Path(request["directory"]) / "encoded.raw.xz", payload)
        else:
            require(encoded.raw == FILL * (encode_capacity + 17), "Refused large encoder wrote bytes")
            result["encoded"] = None
    require(update_library is not None and encode_library is not None, "Native image lifetime ended early")
    require(not any(name.startswith("hepta") for name in sys.modules), "Large native child loaded a compiler module")
    os.close(encoder_fd); os.close(update_fd)
    save(Path(request["directory"]) / "native-result.json", result)
    print(json.dumps(result, sort_keys=True))


def observe_original(commands, name, artifact, case):
    packet = case.request()
    request = struct.pack("<2Q", 1, len(packet)) + packet
    process = commands.run(name, [artifact], input=request, capture_output=True, timeout=60)
    require(process.returncode == 0 and not process.stderr and len(process.stdout) >= 24,
            "Large original operation failed: " + name)
    status, count, size = struct.unpack_from("<3Q", process.stdout)
    require(count == len(case.records) and len(process.stdout) == size + 24 and status in (0, 1, 4),
            "Large original result extent or kind differs")
    return status, process.stdout[24:]


def qualify(directory, native_directory, original_directory):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    before = build.sources(); save(directory / "source-before.json", before)
    artifact, original_receipt = ordinary.check_original(original_directory)
    native = build.module(native_directory, "update")
    encoder = build.module(native_directory, "encoder")
    commands = ordinary.Commands(directory / "commands")
    baseline = fixture({"name": "baseline", "kind": "baseline"})
    status, payload = observe_original(commands, "baseline-original", artifact, baseline)
    require(status == 0, "Original large-case calibration failed")
    baseline_proof = {"bytes": len(payload), "sha256": sha256(payload).hexdigest()}
    specs = [
        {"name": "count-100000-matching", "kind": "count"},
        {"name": "count-100000-unmatched", "kind": "count", "matching": False},
        {"name": "wire-over-64mib-unmatched", "kind": "large-unmatched", "matching": False},
        {"name": "wire-over-64mib-status-replaced", "kind": "large-status"},
        {"name": "wire-over-64mib-commit-replaced", "kind": "large-replaced-string"},
    ]
    specs.extend({"name": f"json-{size}", "kind": "json", "target": size,
                  "empty_json_bytes": len(payload)} for size in (LIMIT - 1, LIMIT, LIMIT + 1))
    observations = []
    for spec in specs:
        owned = directory / spec["name"]; owned.mkdir()
        case = fixture(spec)
        original_status, original_payload = observe_original(commands, spec["name"] + "-original", artifact, case)
        raw = case.request()
        updated = case.successful_wire() if case.matching() else b""
        metadata = [int.from_bytes(b"WJIGFR01", "little"), 0 if case.matching() else 1,
                    len(case.records), case.matching(), len(updated), cases.MAX_U64, 255, case.target]
        require(original_status == 1 if not case.matching() else original_status in (0, 4),
                "Large original no-match/updated branch differs")
        if spec["kind"].startswith("large-"):
            require(struct.unpack_from("<Q", raw, 64)[0] > LIMIT, "Large typed wire does not cross 64 MiB")
        if spec["kind"] == "json":
            require((original_status == 0 and len(original_payload) == spec["target"])
                    if spec["target"] <= LIMIT else original_status == 4,
                    "Actual original JSON boundary differs from requested size")
        input_path = owned / "input.raw.xz"
        input_proof = ordinary.retain(input_path, raw)
        request = {"directory": str(owned), "input": str(input_path), "input_identity": identity(raw),
                   "update": str(native.library), "update_sha256": native.artifact_sha256,
                   "encoder": str(encoder.library), "encoder_sha256": encoder.artifact_sha256,
                   "updated_capacity": len(updated), "updated_identity": identity(updated),
                   "metadata": metadata,
                   "encode_capacity": len(original_payload) + 17 if original_status == 0 else LIMIT + 17}
        request_path = owned / "request.json"; save(request_path, request)
        process = commands.run(spec["name"] + "-native", [sys.executable, "-B", "-m", __name__,
                               "--worker", str(request_path)], capture_output=True, timeout=60)
        require(process.returncode == 0 and not process.stderr, "Large native process failed: " + spec["name"])
        actual = json.loads(process.stdout)
        require(actual == json.loads((owned / "native-result.json").read_bytes()), "Large native receipt differs")
        if original_status == 0:
            require(actual["encoder_status"] == len(original_payload)
                    and actual["encoded"]["raw"] == identity(original_payload),
                    "Large native JSON bytes differ from actual original")
            packed = Path(actual["encoded"]["path"]).read_bytes()
            require(lzma.decompress(packed) == original_payload, "Large complete original/native byte equality failed")
        elif original_status == 4:
            require(actual["encoder_status"] == cases.typed.BYTES and actual["encoded"] is None,
                    "Large native encoder did not preserve original byte limit")
        else:
            require(actual["status"] == 1 and "encoder_status" not in actual,
                    "Unmatched large snapshot unexpectedly ran the encoder")
        row = {"specification": spec, "original_status": original_status,
               "original_payload": identity(original_payload), "input": input_proof,
               "native": actual, "complete_bytes_equal": True}
        observations.append(row); save(directory / "observations.json", observations)
        del raw, updated, original_payload, case
    after = build.sources(); save(directory / "source-after.json", after)
    require(before == after and ordinary.check_original(original_directory) == (artifact, original_receipt),
            "Large source or original executable changed")
    result = {"status": "PASS", "cases": len(specs), "commands": len(commands.records),
              "seconds": time.monotonic() - started,
              "source_unchanged": True, "sources": before, "original_calibration": baseline_proof,
              "case_observations": observations, "original_json_limit": LIMIT,
              "original_record_limit": 100000, "native_process_address_limit": 1 << 30,
              "each_process_timeout_seconds": 60, "ordinary_native_runner_changed": False,
              "whole_worker_native": False, "production_activation": False}
    save(directory / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", required=True)
    arguments = parser.parse_args()
    worker(arguments.worker)
