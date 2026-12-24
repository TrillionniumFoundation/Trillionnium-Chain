"""Measure real native crypto stages with V24 private matrix reuse and fixed inputs.

This standard-library-only worker performs no signing, verification or matrix
arithmetic itself. Its stage entry is a diagnostic HIA unit, not a request API.
"""
from __future__ import annotations
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time
import traceback


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    plan = json.load(sys.stdin)
    output = Path(plan["output"])
    output.mkdir()
    image = Path(plan["image"]).read_bytes()
    if digest(image) != plan["image_sha256"]:
        raise ValueError("Diagnostic image changed before capture")
    fd = os.memfd_create("trnm-v24-crypto-stage-probe", os.MFD_ALLOW_SEALING)
    try:
        at = 0
        while at < len(image):
            count = os.write(fd, image[at:])
            if count <= 0:
                raise OSError("Short image capture")
            at += count
        fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        library = ctypes.CDLL("/proc/self/fd/" + str(fd))
    finally:
        os.close(fd)
    function = library.f0
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    function.restype = ctypes.c_uint64
    owner_bytes, work_bytes = 98304, 162088
    owner = ctypes.create_string_buffer(bytes(owner_bytes) + b"\xa5" * 17, owner_bytes + 17)
    work = ctypes.create_string_buffer(bytes(work_bytes) + b"\xa5" * 17, work_bytes + 17)
    rows = []
    result = {"status": "FAIL", "diagnostic_only": True, "qualified": False,
              "actual_image_sha256": digest(image), "original_deadline_gate_replaced": False,
              "cache_scope": "one-private-signing-call", "stale_cache_poisoned_before_each_full_sign": True,
              "cpu_affinity": sorted(os.sched_getaffinity(0)), "loadavg_before": os.getloadavg(),
              "repetitions": plan["repetitions"], "corpus_sha256": plan["corpus_sha256"]}
    stream = (output / "observations.jsonl").open("x")

    def invoke(operation, payload, case, repetition, expected):
        packet = struct.pack("<Q", operation) + payload
        incoming = ctypes.create_string_buffer(packet, len(packet))
        # A stale, falsely valid cache must never influence the actual signing call.
        if operation == 1:
            ctypes.memset(work, 0xa5, 162056)
        before_wall, before_cpu = time.monotonic_ns(), time.process_time_ns()
        code = int(function(incoming, len(packet), owner, owner_bytes, work, work_bytes))
        after_cpu, after_wall = time.process_time_ns(), time.monotonic_ns()
        row = {"case": case, "repetition": repetition, "operation": operation,
               "native_return": code, "wall_ns": after_wall - before_wall,
               "process_cpu_ns": after_cpu - before_cpu,
               "counters": dict(zip(("attempts", "rejected", "last_kappa", "a_polynomial_samples"),
                                    struct.unpack("<4Q", work.raw[162056:162088]))),
               "input_sha256": digest(packet), "input_unchanged": incoming.raw == packet,
               "owner_guard_unchanged": owner.raw[owner_bytes:] == b"\xa5" * 17,
               "work_guard_unchanged": work.raw[work_bytes:] == b"\xa5" * 17,
               "original_work_zero": work.raw[:131328] == bytes(131328),
               "private_work_zero": work.raw[:162056] == bytes(162056),
               "cache_zero": work.raw[131328:162056] == bytes(30728),
               "cache_mask": struct.unpack("<Q", work.raw[162048:162056])[0]}
        if operation in (1, 2, 3):
            signature = owner.raw[8216:11525]
            row["signature_sha256"] = digest(signature)
            row["signature_file"] = f"{case}-{repetition}-{operation}.signature.bin"
            (output / row["signature_file"]).write_bytes(signature)
        rows.append(row)
        stream.write(json.dumps(row, sort_keys=True) + "\n")
        stream.flush()
        if code != expected or not all(row[k] for k in (
                "input_unchanged", "owner_guard_unchanged", "work_guard_unchanged")):
            raise ValueError("Actual native stage or span guard failed: " + str(row))
        return row

    try:
        if type(plan["repetitions"]) is not int or not 1 <= plan["repetitions"] <= 10:
            raise ValueError("Invalid fixed diagnostic repetition count")
        if not plan["cases"]:
            raise ValueError("No source-bound cases")
        invoke(6, bytes(56) + bytes([74]) * 32, "derive-public", 0, 2030)
        actual_key_id = owner.raw[10190:10222]
        invoke(0, bytes([74]) * 32 + bytes(24) + actual_key_id, "initialize", 0, 2030)
        for repetition in range(plan["repetitions"]):
            for index, case in enumerate(plan["cases"]):
                label = f"case-{index:03d}"
                message = Path(case["message"]).read_bytes()
                signature = Path(case["signature"]).read_bytes()
                if len(message) != 289 or len(signature) != 3309:
                    raise ValueError("Actual Witness crypto corpus extents differ")
                if digest(message) != case["message_sha256"] or digest(signature) != case["signature_sha256"]:
                    raise ValueError("Archived crypto input/output changed")
                full = invoke(1, message, label, repetition, 3333)
                if full["signature_sha256"] != case["signature_sha256"] or not full["private_work_zero"]:
                    raise ValueError("Full sign/selfverify differs from the archived real signature")
                invoke(5, b"", label, repetition, 0)
                expanded = invoke(4, b"", label, repetition, 0)
                if expanded["counters"]["a_polynomial_samples"] != 30:
                    raise ValueError("The complete six-by-five matrix was not actually sampled")
                sign = invoke(2, message, label, repetition, 0)
                verified = invoke(3, message, label, repetition, 0)
                if (sign["signature_sha256"] != case["signature_sha256"]
                        or verified["signature_sha256"] != case["signature_sha256"]
                        or sign["counters"] != full["counters"]
                        or not verified["private_work_zero"]
                        or sign["cache_mask"] != (1 << 30) - 1):
                    raise ValueError("Segmented actual signing/selfverify differs")
                counter = full["counters"]
                if (counter["attempts"] < 1 or counter["rejected"] != counter["attempts"] - 1
                        or counter["last_kappa"] != 5 * counter["rejected"]
                        or counter["a_polynomial_samples"] != 30):
                    raise ValueError("Observed cached attempt/matrix census differs")
        result.update(status="ACTUAL_NATIVE_CRYPTO_STAGES_OBSERVED",
                      actual_cases=len(plan["cases"]), actual_stage_calls=len(rows),
                      host_crypto_callbacks=0,
                      same_signatures_as_archived_real_owned_requests=True)
    except BaseException as error:
        result["error"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        ctypes.memset(owner, 0, owner_bytes)
        ctypes.memset(work, 0, work_bytes)
        stream.close()
        result["loadavg_after"] = os.getloadavg()
        result["host_compiler_modules_loaded"] = [name for name in sys.modules if name.startswith("hepta")]
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "ACTUAL_NATIVE_CRYPTO_STAGES_OBSERVED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
