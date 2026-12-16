"""Exercise the real V24 auth entry against separately executed Rust bytes.

The worker uses only the standard library, owns every buffer, and performs no
cryptography beyond SHA-256 artifact identities. It is a qualification caller,
not a production API or an implementation of an acceptance decision.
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

OWNER_BYTES, WORK_BYTES = 98304, 162056
REFUSAL = 4294967293
GUARD = b"\xa5" * 17


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def packet(operation, first=b"", second=b"", third=b"", payload_total=0):
    return struct.pack("<8s7Q", b"TRNMPQA1", operation, len(first), len(second),
                       len(third), payload_total, 0, 0) + first + second + third


def main():
    plan = json.load(sys.stdin)
    output = Path(plan["output"])
    output.mkdir()
    image = Path(plan["image"]).read_bytes()
    if digest(image) != plan["image_sha256"]:
        raise ValueError("Actual auth image changed")
    requests_raw = Path(plan["requests"]).read_bytes()
    original_raw = Path(plan["original"]).read_bytes()
    if digest(requests_raw) != plan["requests_sha256"] or digest(original_raw) != plan["original_sha256"]:
        raise ValueError("Actual original observations changed")
    requests = [json.loads(line) for line in requests_raw.splitlines()]
    originals = [json.loads(line) for line in original_raw.splitlines()]
    if len(requests) != 50 or len(originals) != 50:
        raise ValueError("The complete fixed signing corpus is required")
    fd = os.memfd_create("trnm-pq-cache-v24-auth", os.MFD_ALLOW_SEALING)
    try:
        at = 0
        while at < len(image):
            written = os.write(fd, image[at:])
            if written <= 0:
                raise OSError("Short auth image capture")
            at += written
        fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        library = ctypes.CDLL("/proc/self/fd/" + str(fd))
    finally:
        os.close(fd)
    function = library.f0
    function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    function.restype = ctypes.c_uint64
    owner = ctypes.create_string_buffer(bytes(OWNER_BYTES) + GUARD, OWNER_BYTES + len(GUARD))
    work = ctypes.create_string_buffer(bytes(WORK_BYTES) + GUARD, WORK_BYTES + len(GUARD))
    rows = []
    stream = (output / "observations.jsonl").open("x")
    result = {"status": "FAIL", "qualified": False, "actual_auth_entry": True,
              "actual_image_sha256": digest(image), "requests_sha256": digest(requests_raw),
              "original_observations_sha256": digest(original_raw),
              "private_work_bytes": WORK_BYTES, "owned_carrier_tested": False,
              "deadline_performance_closed": False, "whole_chain_native": False,
              "source_corpus_cases": len(requests), "host_crypto_callbacks": 0}

    def invoke(index, label, raw, expected, *, short_work=False, poison=False, clear=False):
        if poison:
            ctypes.memset(work, 0xa5, WORK_BYTES)
        incoming = ctypes.create_string_buffer(raw, len(raw))
        before_owner, before_work = owner.raw, work.raw
        began_wall, began_cpu = time.monotonic_ns(), time.process_time_ns()
        returned = int(function(incoming, len(raw), owner, OWNER_BYTES,
                                work, WORK_BYTES - 1 if short_work else WORK_BYTES))
        ended_cpu, ended_wall = time.process_time_ns(), time.monotonic_ns()
        reply = owner.raw[8192:8192 + returned] if returned <= OWNER_BYTES - 8192 else b""
        name = f"{index:03d}-{label}"
        (output / (name + ".request.bin")).write_bytes(raw)
        (output / (name + ".reply.bin")).write_bytes(reply)
        row = {"case": index, "label": label, "native_return": returned,
               "wall_ns": ended_wall - began_wall, "process_cpu_ns": ended_cpu - began_cpu,
               "input_sha256": digest(raw), "reply_sha256": digest(reply),
               "reply_header": list(struct.unpack("<3Q", reply[:24])) if len(reply) >= 24 else None,
               "input_unchanged": incoming.raw == raw,
               "owner_guard_unchanged": owner.raw[OWNER_BYTES:] == GUARD,
               "work_guard_unchanged": work.raw[WORK_BYTES:] == GUARD,
               "private_work_zero": work.raw[:WORK_BYTES] == bytes(WORK_BYTES),
               "cache_zero": work.raw[131328:WORK_BYTES] == bytes(WORK_BYTES - 131328),
               "owner_unchanged": owner.raw == before_owner,
               "work_unchanged": work.raw == before_work,
               "private_work_poisoned_before_call": poison,
               "short_work_extent": short_work}
        rows.append(row)
        stream.write(json.dumps(row, sort_keys=True) + "\n")
        stream.flush()
        if returned != expected or not all(row[key] for key in (
                "input_unchanged", "owner_guard_unchanged", "work_guard_unchanged")):
            raise ValueError("Actual auth entry/guard differs: " + str(row))
        if clear and not row["private_work_zero"]:
            raise ValueError("Actual auth operation left private work or matrix cache live")
        if short_work and not (row["owner_unchanged"] and row["work_unchanged"]):
            raise ValueError("Short work capacity changed buffers before refusing")
        return reply, row

    try:
        for index, (request, original) in enumerate(zip(requests, originals)):
            seed, message = bytes.fromhex(request["seed"]), bytes.fromhex(request["message"])
            spki, key_id, signature = (bytes.fromhex(original[key]) for key in ("spki", "key_id", "signature"))
            if len(seed) != 32 or len(spki) != 1974 or len(key_id) != 32 or len(signature) != 3309:
                raise ValueError("Original cryptographic extents differ")
            if not (original["code"] == 0 and original["bad_signature_rejected"]
                    and original["wrong_message_rejected"]):
                raise ValueError("Original Rust methods did not complete the required checks")
            ctypes.memset(owner, 0, OWNER_BYTES)
            invoke(index, "short-work", packet(2, seed), REFUSAL, short_work=True, poison=True)
            reply, _ = invoke(index, "derive-public", packet(2, seed), 2030, clear=True)
            if reply[:24] != struct.pack("<3Q", 0, 1974, 32) or reply[24:] != spki + key_id:
                raise ValueError("Actual derived public identity differs from original Rust")
            bad_pin = bytes([key_id[0] ^ 1]) + key_id[1:]
            ctypes.memmove(ctypes.addressof(owner) + 3008, seed, 32)
            reply, _ = invoke(index, "wrong-pin", packet(0, bad_pin), 24, poison=True, clear=True)
            if reply != struct.pack("<3Q", 3, 0, 0):
                raise ValueError("Wrong original identity pin was accepted")
            ctypes.memmove(ctypes.addressof(owner) + 3008, seed, 32)
            reply, _ = invoke(index, "from-owned-seed", packet(0, key_id), 2030, poison=True, clear=True)
            if reply[24:] != spki + key_id:
                raise ValueError("Actual private owner identity differs from original Rust")
            reply, _ = invoke(index, "key-id", packet(3), 56)
            if reply != struct.pack("<3Q", 0, 32, 0) + key_id:
                raise ValueError("Actual owner key-id query differs")
            reply, _ = invoke(index, "public-spki", packet(4), 2030)
            if reply[24:] != spki + key_id:
                raise ValueError("Actual owner public query differs")
            reply, _ = invoke(index, "sign", packet(6, message), 3333, poison=True, clear=True)
            if reply != struct.pack("<3Q", 0, 3309, 0) + signature:
                raise ValueError("Full real auth signing/selfverify differs from original Rust")
            reply, _ = invoke(index, "verify", packet(5, message, signature), 56 + len(message), clear=True)
            if reply != struct.pack("<3Q", 0, len(message), 32) + message + key_id:
                raise ValueError("Actual auth verifier rejected the original signature")
            bad_signature = bytes([signature[0] ^ 1]) + signature[1:]
            reply, _ = invoke(index, "bad-signature", packet(5, message, bad_signature), 24, clear=True)
            if reply != struct.pack("<3Q", 4, 0, 0):
                raise ValueError("Actual auth verifier accepted an altered signature")
            reply, _ = invoke(index, "wrong-message", packet(5, message + b"\0", signature), 24, clear=True)
            if reply != struct.pack("<3Q", 4, 0, 0):
                raise ValueError("Actual auth verifier accepted the signature on another message")
            invoke(index, "clear", packet(11), 24, poison=True, clear=True)
            if owner.raw[:OWNER_BYTES] != bytes(OWNER_BYTES):
                raise ValueError("Actual owner clear retained private state")
            _, row = invoke(index, "sign-after-clear", packet(6, message), REFUSAL)
            if not (row["owner_unchanged"] and row["work_unchanged"]):
                raise ValueError("Closed owner changed state before refusing")
        if len(rows) != 600:
            raise ValueError("Full actual auth call roster did not execute")
        result.update(status="ACTUAL_AUTH_ORIGINAL_BYTES_PASS", actual_calls=len(rows),
                      actual_signatures_compared=50, actual_negative_signature_checks=100,
                      actual_short_work_refusals=50, actual_owner_clears=50,
                      all_original_public_keys_and_signatures_match=True)
    except BaseException as error:
        result["error"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        ctypes.memset(owner, 0, OWNER_BYTES)
        ctypes.memset(work, 0, WORK_BYTES)
        stream.close()
        result["actual_calls"] = len(rows)
        result["host_compiler_modules_loaded"] = [name for name in sys.modules if name.startswith("hepta")]
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "ACTUAL_AUTH_ORIGINAL_BYTES_PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
