"""Actual Direct/Selfhost typed value kernels with complete buffer observations."""
from pathlib import Path
import json
import shutil
import struct
from hia.platform.worker_journal_append import fixtures
from hia.tests.native_support import NativeModule
from hia.tests.test_worker_workflow_templates import expected as template_value
from . import cases
from .build import HERE, identity, save
from .contract import require


def prepare_expected(specification):
    fields = [fixtures.materialize(value) for value in specification["fields"]]
    task = specification["task"]
    first = struct.pack("<8s5Q", b"WFTMPL01", 1, task, task, len(fields[0]), len(fields[1])) + b"".join(fields[:2])
    second = struct.pack("<8s5Q", b"WFTMPL01", 2, task, 0, len(fields[2]), len(fields[3])) + b"".join(fields[2:])
    return struct.pack("<8s2Q", b"WPMTPL01", len(first), len(second)) + first + second


def record_frame(specification):
    fields = [fixtures.materialize(value) for value in specification["fields"]]
    task = specification["task"]
    fields += [template_value(1, task, task, fields[0], fields[1])[8:],
               template_value(2, task, 0, fields[2], fields[3])[8:]]
    millis = max(0, specification["seconds"] * 1000 + specification["nanoseconds"] // 1000000)
    return struct.pack("<8s9Q", b"WPMREC01", task, millis & ((1 << 64) - 1), millis >> 64,
                       *(len(value) for value in fields)) + b"".join(fields)


def record_expected(raw):
    _, task, low, high, *lengths = struct.unpack_from("<8s9Q", raw)
    header = [0] * 32
    header[0] = int.from_bytes(b"WJLOGR01", "little"); header[1] = len(raw) + 176; header[2] = 3
    header[5] = 1; header[6] = task; header[12] = low; header[13] = high; header[14] = task; header[15] = 63
    at = 0
    for slot, length in enumerate(lengths):
        header[16 + slot * 2:18 + slot * 2] = (at, length); at += length
    header[28] = len(raw) - 80
    return struct.pack("<32Q", *header) + raw[80:]


def catalog():
    rows = {"prepare": [], "record": []}
    # All typed values in the ordinary corpus participate; filesystem-only
    # duplicates add no distinct value behavior to these two pure kernels.
    values = cases.values()
    for specification in values:
        name = specification["name"]
        raw = cases.arguments(specification); expected = prepare_expected(specification)
        rows["prepare"].append((name, raw, len(expected) + 17, 0, expected))
        raw = record_frame(specification); expected = record_expected(raw)
        rows["record"].append((name, raw, len(expected) + 17, 0, expected))
    for name in rows:
        base = rows[name][0][1]; needed = len(rows[name][0][4])
        for capacity in (0, 7, needed - 1):
            rows[name].append(("short-output-" + str(capacity), base, capacity, 102, None))
        header, offsets = (48, (16, 24, 32, 40)) if name == "prepare" else (80, (32, 40, 48, 56, 64, 72))
        invalid = [b"", base[:header - 1], b"wrongtag" + base[8:], base + b"x", base[:-1]]
        for offset in offsets:
            raw = bytearray(base); struct.pack_into("<Q", raw, offset, (1 << 64) - 1); invalid.append(bytes(raw))
        body_at = header
        for offset in offsets:
            raw = bytearray(base); raw[body_at] = 255; invalid.append(bytes(raw))
            body_at += struct.unpack_from("<Q", base, offset)[0]
        for index, raw in enumerate(invalid):
            rows[name].append(("refusal-" + str(index), raw, needed + 17, 100, None))
    return rows


def qualify_values(directory):
    directory = Path(directory); directory.mkdir()
    catalogs = catalog()
    proof = {"status": "PASS", "actual_native_hia_executed": True,
             "whole_original_function_compared_by_this_unit": False, "kernels": {}}
    for name, checks in catalogs.items():
        output = directory / name; output.mkdir()
        observations, artifacts = {}, {}
        for backend in ("direct", "selfhost"):
            rows = []
            with NativeModule(HERE / (name + ".hepta"), backend=backend, byte_exports=("f0",)) as native:
                for label, raw, capacity, expected_status, expected in checks:
                    arguments = [raw, b"\xa7" * capacity, b"typed-owned-scratch\0\xff"]
                    observed = native.call("f0", arguments, timeout=60).require_returned()
                    wanted = arguments[1] if expected is None else expected + arguments[1][len(expected):]
                    require((observed.abi_status, observed.value, observed.arguments)
                            == (0, expected_status, [raw, wanted, arguments[2]]),
                            "Actual typed genuine HIA value differs: " + name + "/" + label)
                    rows.append({"name": label, "value": observed.value, "request_sha256": __import__("hashlib").sha256(raw).hexdigest(),
                        "output_bytes": len(wanted), "output_sha256": __import__("hashlib").sha256(wanted).hexdigest(),
                        "complete_output_and_suffix_compared": True, "all_borrowed_input_and_scratch_preserved": True})
                save(output / (backend + "-build.json"), native.receipt)
                shutil.copy2(native.library, output / (backend + ".so"))
                artifacts[backend] = identity(output / (backend + ".so"))
            observations[backend] = rows
        require(observations["direct"] == observations["selfhost"], "Typed HIA backend values differ")
        proof["kernels"][name] = {"observations": observations, "artifacts": artifacts, "cases": len(checks)}
    save(directory / "cases.json", proof)
    return proof


def verify_values(directory, proof):
    directory = Path(directory)
    require(json.loads((directory / "cases.json").read_bytes()) == proof, "Typed value observations changed")
    for name, checks in catalog().items():
        row = proof["kernels"][name]
        require(row["cases"] == len(checks) and row["observations"]["direct"] == row["observations"]["selfhost"],
                "Typed genuine value roster changed")
        for backend, artifact in row["artifacts"].items():
            require(identity(directory / name / (backend + ".so")) == artifact, "Typed native value artifact changed")
        for observed, (label, raw, capacity, status, expected) in zip(row["observations"]["selfhost"], checks):
            wanted = b"\xa7" * capacity if expected is None else expected + b"\xa7" * (capacity - len(expected))
            require(observed == {"name": label, "value": status, "request_sha256": __import__("hashlib").sha256(raw).hexdigest(),
                "output_bytes": len(wanted), "output_sha256": __import__("hashlib").sha256(wanted).hexdigest(),
                "complete_output_and_suffix_compared": True, "all_borrowed_input_and_scratch_preserved": True},
                "Typed complete independent value readback differs")
    return proof
