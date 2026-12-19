"""Actual Direct/Selfhost path values against unchanged complete Rust Path code."""
from pathlib import Path
import ctypes
import struct
from hia.tests.native_support import NativeModule
from .build import ROOT, identity, save
from .contract import PATH_SOURCE, require
from .cases import path_corpus

CANARY = b"\xa7" * 17
SCRATCH = b"unchanged-task-path-scratch"


def frame(path, task):
    return b"WTLPATH1" + struct.pack("<QQ", task, len(path)) + path


def output(path):
    return b"WTLPO001" + struct.pack("<Q", len(path)) + path


def qualify(directory, original):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    library = ctypes.CDLL(str(original))
    call = library.trnm_original_task_lock_path_v1
    call.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint64,
                    ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p]
    call.restype = ctypes.c_uint64
    records = []
    for path, task in path_corpus():
        source = ctypes.create_string_buffer(path, len(path) + 1)
        capacity = len(path) + 96
        destination = ctypes.create_string_buffer(b"\xa7" * capacity, capacity)
        written = ctypes.c_uint64((1 << 64) - 1)
        status = int(call(source, len(path), task, destination, capacity, ctypes.byref(written)))
        require(status == 0 and written.value <= capacity and source.raw == path + b"\0"
                and destination.raw[written.value:] == b"\xa7" * (capacity - written.value),
                "Unchanged original task path failed or crossed its output")
        expected = destination.raw[:written.value]
        records.append({"path_hex": path.hex(), "task": task, "original_hex": expected.hex(),
                        "original_status": status, "original_input_unchanged": True,
                        "original_output_tail_unchanged": True, "native": {}})
    builds = {}
    for backend in ("direct", "selfhost"):
        with NativeModule(ROOT / PATH_SOURCE, backend=backend, byte_exports=("f0",)) as native:
            for start in range(0, len(records), 128):
                group = records[start:start + 128]
                requests = []
                for row in group:
                    raw = frame(bytes.fromhex(row["path_hex"]), row["task"])
                    expected = output(bytes.fromhex(row["original_hex"]))
                    requests.append(("f0", [raw, b"\xa7" * (len(expected) + 17), SCRATCH]))
                actual = native.call_many(requests, timeout=60)
                for row, request, observed in zip(group, requests, actual, strict=True):
                    observed.require_returned()
                    expected = output(bytes.fromhex(row["original_hex"]))
                    require((observed.value, observed.arguments) ==
                            (0, [request[1][0], expected + CANARY, SCRATCH]),
                            "Genuine HIA task path differs from unchanged Rust: " + backend + " " + row["path_hex"])
                    row["native"][backend] = {"value": observed.value, "abi_status": observed.abi_status,
                                              "arguments_hex": [value.hex() for value in observed.arguments]}
            refusal_input = frame(b"a", 0)
            refusal_cases = (
                ("empty", b"", 80, 100),
                ("wrong-tag", b"bad-tag!" + refusal_input[8:], 80, 100),
                ("short-frame", refusal_input[:23], 80, 100),
                ("short-path", refusal_input[:-1], 80, 100),
                ("trailing-input", refusal_input + b"x", 80, 100),
                ("empty-output", refusal_input, 0, 102),
                ("short-output", refusal_input, len(output(b".a.task-0.lock")) - 1, 102),
            )
            refusals = []
            requests = [("f0", [raw, b"\xa7" * capacity, SCRATCH])
                        for _, raw, capacity, _ in refusal_cases]
            for spec, request, observed in zip(refusal_cases, requests, native.call_many(requests), strict=True):
                observed.require_returned()
                require((observed.value, observed.arguments) == (spec[3], request[1]),
                        "Genuine HIA task path refusal mutated caller state")
                refusals.append({"name": spec[0], "value": observed.value,
                                 "arguments_hex": [value.hex() for value in observed.arguments]})
            save(directory / (backend + "-build.json"), native.receipt)
            (directory / (backend + ".so")).write_bytes(native.library.read_bytes())
            builds[backend] = {"build": native.receipt, "artifact": identity(directory / (backend + ".so")),
                               "refusals": refusals}
    proof = {"schema": "trnm.worker-task-lock-path-values.v1", "status": "PASS", "cases": records,
             "builds": builds, "original_artifact": identity(original),
             "complete_original_function_compared": True, "host_path_business_proxy": False}
    save(directory / "result.json", proof)
    validate(directory, proof)
    return proof


def validate(directory, proof):
    directory = Path(directory)
    expected = path_corpus()
    require(proof["status"] == "PASS" and len(proof["cases"]) == len(expected), "Incomplete native path corpus")
    require(proof["complete_original_function_compared"] is True and proof["host_path_business_proxy"] is False,
            "Path qualification boundaries changed")
    for (path, task), row in zip(expected, proof["cases"], strict=True):
        require((row["path_hex"], row["task"]) == (path.hex(), task) and row["original_status"] == 0
                and row["original_input_unchanged"] is True and row["original_output_tail_unchanged"] is True,
                "Original path corpus order, inputs or execution status changed")
        wanted = [frame(path, task).hex(), (output(bytes.fromhex(row["original_hex"])) + CANARY).hex(), SCRATCH.hex()]
        require(set(row["native"]) == {"direct", "selfhost"}, "Missing actual native path backend")
        for backend in ("direct", "selfhost"):
            got = row["native"][backend]
            require(got == {"value": 0, "abi_status": 0, "arguments_hex": wanted},
                    "Native path output, input or canary differs")
    for backend in ("direct", "selfhost"):
        value = proof["builds"][backend]
        require(identity(directory / (backend + ".so")) == value["artifact"], "Retained native path artifact changed")
        require(len(value["refusals"]) == 7 and [row["value"] for row in value["refusals"]] == [100] * 5 + [102] * 2,
                "Native path refusal corpus changed")
    return {"status": "PASS", "cases": len(expected), "native_backends": 2}
