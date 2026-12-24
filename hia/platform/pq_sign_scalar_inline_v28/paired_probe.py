"""Observe two actual private HIA images in balanced call quartets.

This worker performs no cryptography. It checks actual native signature bytes,
rejection counters and cleanup. It does not certify a whole Witness deadline.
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


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class DlInfo(ctypes.Structure):
    _fields_ = [("filename", ctypes.c_char_p), ("base", ctypes.c_void_p),
                ("symbol", ctypes.c_char_p), ("address", ctypes.c_void_p)]


def loaded_binding(library, function, descriptor, expected):
    """Bind the actual executed address to the still-open, sealed image inode."""
    loader_path = "/proc/self/fd/" + str(descriptor)
    pointer = ctypes.cast(function, ctypes.c_void_p).value
    libc = ctypes.CDLL(None)
    libc.dladdr.argtypes = [ctypes.c_void_p, ctypes.POINTER(DlInfo)]
    libc.dladdr.restype = ctypes.c_int
    loaded = DlInfo()
    if libc.dladdr(pointer, ctypes.byref(loaded)) != 1 or loaded.filename.decode() != loader_path:
        raise ValueError("Actual native entry did not load from the bound sealed descriptor")
    info = os.fstat(descriptor)
    matches = []
    for line in Path("/proc/self/maps").read_text().splitlines():
        columns = line.split(maxsplit=5)
        first, last = (int(value, 16) for value in columns[0].split("-"))
        if first <= pointer < last:
            matches.append(columns)
    if len(matches) != 1 or "x" not in matches[0][1] or int(matches[0][4]) != info.st_ino:
        raise ValueError("The actual native mapping is another image inode")
    seals = fcntl.fcntl(descriptor, getattr(fcntl, "F_GET_SEALS", 1034))
    captured = os.pread(descriptor, info.st_size, 0)
    if seals != 15 or len(captured) != info.st_size or sha(captured) != expected:
        raise ValueError("The executed descriptor is not the complete sealed image")
    return {"loader_path": loader_path, "descriptor": descriptor,
            "library_handle": library._handle, "f0_address": pointer,
            "load_base": loaded.base, "mapped_inode": int(matches[0][4]),
            "sealed_inode": info.st_ino, "sealed_sha256": sha(captured), "seals": seals}


def image_context(path, expected):
    raw = Path(path).read_bytes()
    if sha(raw) != expected:
        raise ValueError("Native diagnostic image identity differs")
    descriptor = os.memfd_create("trnm-v28-paired-private-probe", os.MFD_ALLOW_SEALING)
    try:
        position = 0
        while position < len(raw):
            count = os.write(descriptor, raw[position:])
            if count <= 0:
                raise OSError("Short sealed native image capture")
            position += count
        fcntl.fcntl(descriptor, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        library = ctypes.CDLL("/proc/self/fd/" + str(descriptor))
        function = library.f0
        function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        function.restype = ctypes.c_uint64
        binding = loaded_binding(library, function, descriptor, expected)
        owner = ctypes.create_string_buffer(bytes(98304) + b"\xa5" * 17, 98304 + 17)
        work = ctypes.create_string_buffer(bytes(162088) + b"\xa5" * 17, 162088 + 17)
    except BaseException:
        os.close(descriptor)
        raise
    # Keep the descriptor open throughout all observations. Reusing its loader
    # pathname for another memfd can return this same cached dlopen image.
    return {"library": library, "function": function, "owner": owner, "work": work,
            "image_bytes": len(raw), "image_sha256": sha(raw), "descriptor": descriptor,
            "load_binding": binding}


def main():
    plan = json.load(sys.stdin)
    output = Path(plan["output"])
    output.mkdir()
    if set(plan["images"]) != {"baseline", "candidate"}:
        raise ValueError("Both explicitly bound images are required")
    allowed = set(os.sched_getaffinity(0))
    if type(plan["cpu"]) is not int or plan["cpu"] not in allowed:
        raise ValueError("The fixed CPU must be in the actual allowed set")
    if type(plan["quartets"]) is not int or not 2 <= plan["quartets"] <= 10:
        raise ValueError("An explicit bounded quartet count is required")
    if len(plan["cases"]) != 2:
        raise ValueError("Exactly the two source-bound Witness inputs are required")
    contexts, cases, rows = {}, [], []
    report = {
        "schema": "trnm.v28.tight-private-probe-observation.v1", "status": "FAIL",
        "diagnostic_only": True, "qualified": False, "whole_witness_deadline_qualified": False,
        "fresh_original_qualification_claimed": False, "owner_api_qualified": False,
        "all_samples_retained": True, "hardware_frequency_controlled": False,
        "allowed_cpus_before": sorted(allowed), "selected_cpu": plan["cpu"],
        "quartets": plan["quartets"], "corpus_sha256": plan["corpus_sha256"],
        "quartet_orders": [["baseline", "candidate", "candidate", "baseline"],
                           ["candidate", "baseline", "baseline", "candidate"]],
        "host_crypto_callbacks": 0, "original_results_supplied_to_native": False,
    }
    stream = (output / "observations.jsonl").open("x")

    def invoke(variant, operation, payload, case, quartet, position, expected):
        context = contexts[variant]
        packet = struct.pack("<Q", operation) + payload
        incoming = ctypes.create_string_buffer(packet, len(packet))
        if operation == 1:
            ctypes.memset(context["work"], 0xa5, 162056)
        before_wall, before_cpu = time.monotonic_ns(), time.process_time_ns()
        code = int(context["function"](incoming, len(packet), context["owner"], 98304,
                                       context["work"], 162088))
        after_cpu, after_wall = time.process_time_ns(), time.monotonic_ns()
        row = {
            "variant": variant, "operation": operation, "case": case, "quartet": quartet,
            "position": position, "native_return": code, "process_cpu_ns": after_cpu - before_cpu,
            "wall_ns": after_wall - before_wall, "input_sha256": sha(packet),
            "input_unchanged": incoming.raw == packet,
            "owner_guard_unchanged": context["owner"].raw[98304:] == b"\xa5" * 17,
            "work_guard_unchanged": context["work"].raw[162088:] == b"\xa5" * 17,
            "private_work_zero": context["work"].raw[:162056] == bytes(162056),
            "counters": dict(zip(("attempts", "rejected", "last_kappa", "a_polynomial_samples"),
                                 struct.unpack("<4Q", context["work"].raw[162056:162088]))),
        }
        if operation == 1:
            signature = context["owner"].raw[8216:11525]
            filename = f"{case}-{quartet}-{position}-{variant}.signature.bin"
            (output / filename).write_bytes(signature)
            row.update(signature_sha256=sha(signature), signature_file=filename,
                       signature_equals_original_bytes=signature == expected)
        rows.append(row)
        stream.write(json.dumps(row, sort_keys=True) + "\n")
        stream.flush()
        if (code != (3333 if operation == 1 else 2030)
                or not all(row[key] for key in ("input_unchanged", "owner_guard_unchanged",
                                                "work_guard_unchanged"))):
            raise ValueError("Actual private native result or span guard failed")
        if operation == 1:
            expected_counts = {"attempts": 22 - case, "rejected": 21 - case,
                               "last_kappa": 105 - 5 * case, "a_polynomial_samples": 30}
            if (not row["signature_equals_original_bytes"] or not row["private_work_zero"]
                    or row["counters"] != expected_counts):
                raise ValueError("Actual signature, private cleanup or rejection sequence changed")
        return row

    try:
        for case in plan["cases"]:
            message, signature = Path(case["message"]).read_bytes(), Path(case["signature"]).read_bytes()
            if (len(message) != 289 or len(signature) != 3309
                    or sha(message) != case["message_sha256"]
                    or sha(signature) != case["signature_sha256"]):
                raise ValueError("The preserved original input/output bytes differ")
            cases.append((message, signature))
        for variant, row in plan["images"].items():
            contexts[variant] = image_context(row["image"], row["sha256"])
        report["images"] = {name: {key: context[key] for key in ("image_bytes", "image_sha256", "load_binding")}
                            for name, context in contexts.items()}
        for key in ("descriptor", "library_handle", "f0_address", "mapped_inode"):
            if len({context["load_binding"][key] for context in contexts.values()}) != 2:
                raise ValueError("The two actual loaded native images alias: " + key)
        if len({context["image_sha256"] for context in contexts.values()}) != 2:
            raise ValueError("A comparison requires two distinct source-bound images")
        report["distinct_loaded_images_verified"] = True
        os.sched_setaffinity(0, {plan["cpu"]})
        report["effective_cpus"] = sorted(os.sched_getaffinity(0))
        report["loadavg_before"] = os.getloadavg()
        for variant in ("baseline", "candidate"):
            invoke(variant, 6, bytes(56) + bytes([74]) * 32, -1, -1, 0, None)
            key_id = contexts[variant]["owner"].raw[10190:10222]
            invoke(variant, 0, bytes([74]) * 32 + bytes(24) + key_id, -1, -1, 1, None)
        for quartet in range(plan["quartets"]):
            order = report["quartet_orders"][quartet % 2]
            for case, (message, signature) in enumerate(cases):
                for position, variant in enumerate(order):
                    invoke(variant, 1, message, case, quartet, position, signature)
        report.update(status="PAIRED_NATIVE_SIGNING_OBSERVED", actual_native_calls=len(rows),
                      actual_signatures=8 * plan["quartets"],
                      expected_signatures_supplied_to_native=False)
    except BaseException:
        report["traceback"] = traceback.format_exc()
        (output / "failure.txt").write_text(report["traceback"])
    finally:
        for context in contexts.values():
            ctypes.memset(context["owner"], 0, 98304)
            ctypes.memset(context["work"], 0, 162088)
            os.close(context["descriptor"])
        os.sched_setaffinity(0, allowed)
        stream.close()
        report["loadavg_after"] = os.getloadavg()
        report["host_compiler_modules_loaded"] = [name for name in sys.modules if name.startswith("hepta")]
        (output / "result.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "PAIRED_NATIVE_SIGNING_OBSERVED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
