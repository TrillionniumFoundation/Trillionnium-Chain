"""Sample interrupted PCs of the unchanged, actual private signing image.

The C observer supplies signals only. Every signature, counter and cleanup is
checked against bound inputs. Sampling overhead is not a performance gate.
"""
from __future__ import annotations
import ctypes
import hashlib
import importlib.util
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


def main():
    plan = json.load(sys.stdin)
    output = Path(plan["output"])
    output.mkdir()
    report = {"schema": "trnm.v28.actual-interrupted-pc.v1", "status": "FAIL",
              "diagnostic_only": True, "performance_qualified": False,
              "original_freshly_run": False, "native_image_changed": False,
              "observer_implements_crypto": False, "raw_pcs_retained": True}
    stream = (output / "observations.jsonl").open("x")
    allowed = set(os.sched_getaffinity(0))
    context = observer = None
    active = False
    rows = []
    try:
        assert type(plan["cpu"]) is int and plan["cpu"] in allowed
        assert type(plan["repetitions"]) is int and 2 <= plan["repetitions"] <= 6
        assert len(plan["cases"]) == 2
        helper = Path(__file__).resolve().parent.parent / "paired_probe.py"
        assert sha(helper.read_bytes()) == plan["helper_sha256"]
        spec = importlib.util.spec_from_file_location("bound_paired_probe", helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        context = module.image_context(plan["image"], plan["image_sha256"])
        assert sha(Path(plan["observer"]).read_bytes()) == plan["observer_sha256"]
        observer = ctypes.CDLL(plan["observer"])
        observer.v28_sample_begin.argtypes = [ctypes.c_uint]
        observer.v28_sample_begin.restype = ctypes.c_int
        observer.v28_sample_end.restype = ctypes.c_int
        for name in ("v28_sample_count", "v28_sample_at", "v28_sample_dropped"):
            getattr(observer, name).restype = ctypes.c_uint64
        observer.v28_sample_at.argtypes = [ctypes.c_uint64]
        libc = ctypes.CDLL(None)
        libc.dladdr.argtypes = [ctypes.c_void_p, ctypes.POINTER(DlInfo)]
        libc.dladdr.restype = ctypes.c_int
        loaded = DlInfo()
        pointer = ctypes.cast(context["function"], ctypes.c_void_p).value
        assert libc.dladdr(pointer, ctypes.byref(loaded)) == 1
        assert pointer - loaded.base == plan["f0_offset"]
        report.update(load_base=loaded.base, actual_f0_address=pointer,
                      actual_image_sha256=context["image_sha256"],
                      observer_sha256=plan["observer_sha256"], interval_us=plan["interval_us"],
                      allowed_cpus_before=sorted(allowed), selected_cpu=plan["cpu"])
        os.sched_setaffinity(0, {plan["cpu"]})
        report["effective_cpus"] = sorted(os.sched_getaffinity(0))

        def invoke(operation, payload):
            packet = struct.pack("<Q", operation) + payload
            incoming = ctypes.create_string_buffer(packet, len(packet))
            code = int(context["function"](incoming, len(packet), context["owner"], 98304,
                                           context["work"], 162088))
            assert incoming.raw == packet
            assert context["owner"].raw[98304:] == b"\xa5" * 17
            assert context["work"].raw[162088:] == b"\xa5" * 17
            return code

        assert invoke(6, bytes(56) + bytes([74]) * 32) == 2030
        key_id = context["owner"].raw[10190:10222]
        assert invoke(0, bytes([74]) * 32 + bytes(24) + key_id) == 2030
        for repetition in range(plan["repetitions"]):
            for case, bound in enumerate(plan["cases"]):
                message = Path(bound["message"]).read_bytes()
                expected = Path(bound["signature"]).read_bytes()
                assert len(message) == 289 and len(expected) == 3309
                assert sha(message) == bound["message_sha256"]
                assert sha(expected) == bound["signature_sha256"]
                ctypes.memset(context["work"], 0xa5, 162056)
                assert observer.v28_sample_begin(plan["interval_us"]) == 0
                active = True
                before_wall, before_cpu = time.monotonic_ns(), time.process_time_ns()
                code = invoke(1, message)
                after_cpu, after_wall = time.process_time_ns(), time.monotonic_ns()
                assert observer.v28_sample_end() == 0
                active = False
                count = observer.v28_sample_count()
                pcs = b"".join(struct.pack("<Q", observer.v28_sample_at(i)) for i in range(count))
                signature = context["owner"].raw[8216:11525]
                counts = struct.unpack("<4Q", context["work"].raw[162056:162088])
                prefix = f"{repetition}-{case}"
                (output / (prefix + ".pcs.u64le")).write_bytes(pcs)
                (output / (prefix + ".signature.bin")).write_bytes(signature)
                row = {"repetition": repetition, "case": case, "native_return": code,
                       "samples": count, "pc_bytes_sha256": sha(pcs),
                       "dropped": observer.v28_sample_dropped(), "prefix": prefix,
                       "signature_sha256": sha(signature), "signature_equals_original": signature == expected,
                       "counters": list(counts), "wall_ns": after_wall - before_wall,
                       "cpu_ns": after_cpu - before_cpu,
                       "private_work_zero": context["work"].raw[:162056] == bytes(162056)}
                rows.append(row)
                stream.write(json.dumps(row, sort_keys=True) + "\n")
                stream.flush()
                assert code == 3333 and row["signature_equals_original"] and row["private_work_zero"]
                assert counts == (22 - case, 21 - case, 105 - 5 * case, 30)
                assert count and not row["dropped"]
        report.update(status="ACTUAL_NATIVE_PC_SAMPLES_OBSERVED", actual_native_calls=2 + len(rows),
                      actual_signatures=len(rows), samples=sum(row["samples"] for row in rows))
    except BaseException:
        report["traceback"] = traceback.format_exc()
        (output / "failure.txt").write_text(report["traceback"])
    finally:
        if active and observer is not None:
            observer.v28_sample_end()
        if context is not None:
            ctypes.memset(context["owner"], 0, 98304)
            ctypes.memset(context["work"], 0, 162088)
            os.close(context["descriptor"])
        os.sched_setaffinity(0, allowed)
        stream.close()
        report["host_compiler_modules_loaded"] = [n for n in sys.modules if n.startswith("hepta")]
        (output / "result.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "ACTUAL_NATIVE_PC_SAMPLES_OBSERVED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
