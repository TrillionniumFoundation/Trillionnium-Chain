"""Exact BindingV2 value/codec/ID differential against the unchanged Rust owner.

This pure value kernel does not reserve a task, consume a begin gate, authorize
funds or a physical target, persist events, or implement Node owner wiring.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/service_settlement/task_operation_binding_v2.hepta"
ADAPTER = Path(__file__).with_name("rust_task_operation_binding_v2_reference.rs")
STORE = ROOT / "trillionnium/crates/trnm-service-settlement"
ORIGINAL_INPUTS = {
    STORE / "src/native_budget/task_operation_v2.rs":
        "ff74be236b76a82053f647f31547bb673a4546c7965869909d86c94345e07a5e",
    STORE / "src/native_budget.rs":
        "ca9cbdcf910d777d703793fcb0667426f3003c7c76b4c99feb750dc01815fe81",
}
NAMESPACE = b"pon-native-task-operation-v2"
INVALID = 'Invalid("TASK_OPERATION_BINDING_V2")'
TRUNCATED = 'Io(Custom { kind: InvalidData, error: "Unexpected length of input" })'
TRAILING = 'Io(Custom { kind: InvalidData, error: "Not all bytes read" })'
MAX = (1 << 64) - 1
OUTPUT_BYTES = 249
WORK_BYTES = 4096


def execute(argv, *, timeout=30, **kwargs):
    answer = subprocess.run(argv, capture_output=True, timeout=timeout, **kwargs)
    if answer.returncode:
        raise AssertionError((answer.returncode, answer.stderr.decode(errors="replace")))
    return answer


def original_adapter(out):
    """Build the actual original crate under the pinned locked Cargo graph."""
    before = {path: path.read_bytes() for path in ORIGINAL_INPUTS}
    if any(hashlib.sha256(before[path]).hexdigest() != wanted
           for path, wanted in ORIGINAL_INPUTS.items()):
        raise AssertionError("Original BindingV2 source differs")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise AssertionError("BindingV2 original requires the exact pinned Rust")
    _, events = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                   package="trnm-service-settlement", execute=execute)
    selected = {}
    for name in ("trnm_service_settlement", "borsh"):
        [event] = [event for event in events if event.get("reason") == "compiler-artifact"
                   and event["target"]["name"] == name and not event["profile"]["test"]]
        [selected[name]] = [unlinked_path(path) for path in event["filenames"]
                            if path.endswith(".rlib")]
        if name == "trnm_service_settlement" and (
                Path(event["target"]["src_path"]) != STORE / "src/lib.rs"
                or event["features"] != ["default"]):
            raise AssertionError("Original BindingV2 crate/profile differs")
    [sqlite] = [event for event in events if event.get("reason") == "build-script-executed"
                and event["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sqlite["linked_paths"]
    if not native.startswith("native=") or sqlite["linked_libs"] != ["static=sqlite3"]:
        raise AssertionError("Original BindingV2 requires the locked bundled SQLite")
    argv = [rustc, "--edition=2024", "-Dwarnings"]
    for name, path in selected.items():
        argv += ["--extern", f"{name}={path}"]
    binary = out / "original"
    # Cargo publishes the requested crate at debug/ and dependency crates at
    # debug/deps/. Retain both actual artifact directories so rustc can locate
    # the transitive rlibs and proc-macro libraries from this fresh build.
    for directory in sorted({path.parent for path in selected.values()}):
        argv += ["-L", f"dependency={directory}"]
    argv += ["-L", native, str(ADAPTER), "-o", str(binary)]
    execute(argv, timeout=60)
    if any(path.read_bytes() != raw for path, raw in before.items()):
        raise AssertionError("Original BindingV2 source changed during link")
    return binary


def wire(lane=1, first=1, second=0, *, hashes=None, extra=(0, 0)):
    hashes = [bytes([i + 1]) * 32 for i in range(6)] if hashes is None else hashes
    if len(hashes) != 6 or any(len(value) != 32 for value in hashes):
        raise AssertionError("Invalid synthetic hash fields")
    resources = (first, second, *extra) if lane == 4 else (first, second)
    return b"".join(hashes) + bytes([lane]) + b"".join(value.to_bytes(8, "little") for value in resources)


def decode_cases():
    rows = []
    rng = random.Random(0xB12026)
    for lane in (1, 2):
        limits = [(0, 0), (0, 1), (1, 0), (1, 1), (MAX, 0), (0, MAX),
                  (MAX, MAX), (1 << 63, 1 << 63), (MAX, 1)]
        limits += [(1 << bit, 0) for bit in range(64)]
        limits += [(0, 1 << bit) for bit in range(64)]
        limits += [(rng.getrandbits(64), rng.getrandbits(64)) for _ in range(32)]
        rows += [(f"lane-{lane}-resource-{index}", wire(lane, first, second))
                 for index, (first, second) in enumerate(limits)]
        for field in range(6):
            fields = [bytes([index + 1]) * 32 for index in range(6)]
            fields[field] = bytes(32)
            rows.append((f"lane-{lane}-zero-hash-{field}", wire(lane, hashes=fields)))
            for at in range(32):
                fields[field] = bytes(at) + b"\x80" + bytes(31 - at)
                rows.append((f"lane-{lane}-single-hash-{field}-{at}", wire(lane, hashes=fields)))
        rows.append((f"lane-{lane}-all-maximum", wire(lane, MAX, MAX, hashes=[b"\xff" * 32] * 6)))
    for lane in range(6):
        for values in ((0, 0), (1, 0), (MAX, MAX)):
            rows.append((f"all-variants-{lane}-{values}", wire(lane, *values, extra=(MAX, MAX))))
    for lane in (1, 2, 4):
        encoded = wire(lane)
        rows += [(f"truncate-{lane}-{length}", encoded[:length]) for length in range(len(encoded))]
    # All enum bytes are observed at tag-only, ordinary, Repair, maximum and
    # over-maximum sizes. Syntax must precede semantic zero-hash refusals.
    for tag in range(256):
        for length in (193, 209, 225, 512, 513):
            rows.append((f"tag-{tag}-extent-{length}",
                         bytes(192) + bytes([tag]) + bytes(length - 193)))
    for length in (210, 211, 224, 225, 511, 512, 513, 1024):
        rows.append((f"trailing-{length}", wire() + bytes(length - 209)))
    for length in (0, 1, 31, 32, 191, 192, 193, 208, 209, 225, 512, 513):
        rows.append((f"all-zero-{length}", bytes(length)))
    if len({label for label, _ in rows}) != len(rows):
        raise AssertionError("Duplicate BindingV2 fixture label")
    return rows


def value_cases():
    rows = []
    for lane in range(6):
        for first, second in ((0, 0), (1, 0), (0, 1), (MAX, MAX)):
            rows.append((f"value-lane-{lane}-{first}-{second}",
                         wire(lane, first, second, extra=(MAX, MAX))))
        for field in range(6):
            hashes = [bytes([index + 1]) * 32 for index in range(6)]
            hashes[field] = bytes(32)
            rows.append((f"value-lane-{lane}-zero-{field}", wire(lane, hashes=hashes)))
    return rows


def error_code(error):
    if error == INVALID:
        return 1
    if error == TRUNCATED:
        return 2
    if error == TRAILING:
        return 3
    match = re.fullmatch(r'Io\(Custom \{ kind: InvalidData, error: "Unexpected variant tag: (\d+)" \}\)', error)
    if match and 6 <= int(match[1]) <= 255:
        return 1000 + int(match[1])
    raise AssertionError("Unmapped actual Rust BindingV2 error: " + error)


def reference_rows(binary, rows, *, mode="decode", observe=None):
    request = b"".join(mode.encode() + b" " + raw.hex().encode() + b"\n" for _, raw in rows)
    result = execute([str(binary)], input=request)
    if observe:
        observe("original", {"mode": mode, "labels": [label for label, _ in rows],
                             "stdin": request, "stdout": result.stdout, "stderr": result.stderr,
                             "returncode": result.returncode})
    if result.stderr:
        raise AssertionError(result.stderr)
    answers = result.stdout.decode("ascii").splitlines()
    if len(answers) != len(rows):
        raise AssertionError("Original BindingV2 response count differs")
    return [answer.split("\t") for answer in answers]


def decoded_result(row):
    if len(row) == 2 and row[0] == "ERR":
        return error_code(row[1]), None
    if len(row) != 3 or row[0] != "OK":
        raise AssertionError(row)
    encoded, digest = bytes.fromhex(row[1]), bytes.fromhex(row[2])
    if len(encoded) != 209 or len(digest) != 32:
        raise AssertionError("Original BindingV2 encoded/ID extent differs")
    # Secondary independent framing check. The native comparison below uses
    # the actual original ID, rather than trusting this Python calculation.
    framed = NAMESPACE + (7).to_bytes(8, "little") + b"binding" + (209).to_bytes(8, "little") + encoded
    if digest != hashlib.sha256(framed).digest():
        raise AssertionError("Original BindingV2 ID differs from declared framing")
    return 0, (209).to_bytes(8, "little") + digest + encoded


def check_invocations(native, rows, *, observe=None):
    """rows are label, wire, output-before, work-before, status, output-after."""
    for start in range(0, len(rows), 32):
        batch = rows[start:start + 32]
        calls = native.call_many([("f0", [raw, output, work])
                                  for _, raw, output, work, _, _ in batch])
        if observe:
            observe("native", {"labels": [row[0] for row in batch],
                               "inputs": [[row[1], row[2], row[3]] for row in batch],
                               "calls": [asdict(call) for call in calls]})
        if len(calls) != len(batch):
            raise AssertionError("Native BindingV2 terminal count differs")
        for call, (label, raw, before, work, status, after) in zip(calls, batch, strict=True):
            call.require_returned()
            if call.value != status or call.arguments[0] != raw or call.arguments[1] != after:
                raise AssertionError((label, "BindingV2 exact native result differs", call.value, status))
            if status and call.arguments[2] != work:
                raise AssertionError((label, "BindingV2 refusal changed scratch"))
            if len(after) != len(before):
                raise AssertionError("Fixture output extent differs")


def verify_decode(native, original, *, observe=None):
    cases = decode_cases()
    original_rows = reference_rows(original, cases, observe=observe)
    invocations = []
    counts = Counter()
    for index, ((label, raw), row) in enumerate(zip(cases, original_rows, strict=True)):
        status, result = decoded_result(row)
        before = bytes([0x90 + index % 32]) * (OUTPUT_BYTES + 17)
        after = before if status else result + before[len(result):]
        invocations.append((label, raw, before, b"\x6d" * WORK_BYTES, status, after))
        counts[str(status)] += 1
    check_invocations(native, invocations, observe=observe)
    return {"cases": len(cases), "statuses": dict(sorted(counts.items()))}


def verify_value_methods(native, original, *, observe=None):
    cases = value_cases()
    original_rows = reference_rows(original, cases, mode="value", observe=observe)
    invocations = []
    for (label, raw), row in zip(cases, original_rows, strict=True):
        if len(row) != 4 or row[0] != "VALUE":
            raise AssertionError((label, row))
        if row[1] == "OK":
            if not row[2].startswith("OK:") or not row[3].startswith("OK:"):
                raise AssertionError((label, "Original validate/encode/id disagree"))
            status, result = decoded_result(["OK", row[2][3:], row[3][3:]])
        else:
            if row[1:] != ["ERR:" + INVALID] * 3:
                raise AssertionError((label, "Original method refusal order/code differs", row))
            status, result = 1, None
        before = b"\xb7" * (OUTPUT_BYTES + 3)
        after = before if status else result + before[len(result):]
        invocations.append((label, raw, before, b"\x2e" * WORK_BYTES, status, after))
    check_invocations(native, invocations, observe=observe)
    return {"cases": len(cases), "actual_original_methods": ["validate", "encode", "id"]}


def verify_capacity(native, original, *, observe=None):
    cases = [(f"capacity-lane-{lane}", wire(lane, MAX, MAX)) for lane in (1, 2)]
    original_rows = reference_rows(original, cases, observe=observe)
    invocations = []
    for (label, raw), row in zip(cases, original_rows, strict=True):
        status, result = decoded_result(row)
        if status:
            raise AssertionError("Maximum resource binding was rejected by original")
        for size in range(OUTPUT_BYTES):
            before = b"\xc5" * size
            invocations.append((f"{label}-short-output-{size}", raw, before, b"", 100, before))
        for output_size in (249, 250, 4096):
            for work_size in (0, 1, 1200, 2048, 2307, 2308, 4095, 4096, 4097):
                before, work = b"\xa8" * output_size, b"\x3e" * work_size
                status = 101 if work_size < WORK_BYTES else 0
                after = before if status else result + before[len(result):]
                invocations.append((f"{label}-output-{output_size}-work-{work_size}",
                                    raw, before, work, status, after))
    refused = [("capacity-short-wire", b""), ("capacity-zero-hash", bytes(192) + wire()[192:]),
               ("capacity-trailing", wire() + b"\0"), ("capacity-oversized", wire() + bytes(304)),
               ("capacity-tag", bytes(192) + b"\xff")]
    for (label, raw), row in zip(refused, reference_rows(original, refused, observe=observe), strict=True):
        status, _ = decoded_result(row)
        if not status:
            raise AssertionError("Expected real original refusal")
        invocations.append((label, raw, b"", b"", status, b""))
    check_invocations(native, invocations, observe=observe)
    return {"cases": len(invocations), "output_bytes": OUTPUT_BYTES, "work_bytes": WORK_BYTES}


class TaskOperationBindingV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory(prefix="trnm-task-binding-v2-")
        cls.addClassCleanup(work.cleanup)
        cls.original = original_adapter(Path(work.name))
        cls.modules = {}
        for backend in ("direct", "selfhost"):
            module = NativeModule(SOURCE, byte_exports=("f0",), backend=backend)
            cls.addClassCleanup(module.close)
            cls.modules[backend] = module

    def test_decode_complete_enum_syntax_boundaries_and_exact_original_id(self):
        for backend, module in self.modules.items():
            with self.subTest(backend=backend):
                verify_decode(module, self.original)

    def test_direct_original_validate_encode_and_id_for_all_resource_variants(self):
        for backend, module in self.modules.items():
            with self.subTest(backend=backend):
                verify_value_methods(module, self.original)

    def test_output_workspace_boundaries_and_refusal_atomicity(self):
        for backend, module in self.modules.items():
            with self.subTest(backend=backend):
                verify_capacity(module, self.original)
