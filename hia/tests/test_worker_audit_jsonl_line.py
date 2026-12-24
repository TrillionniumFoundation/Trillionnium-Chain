"""JSON-only HIA row measurement/emission against the original locked Serde.

The production handler still owns two separate writes for each row. These
tests exercise only the complete typed row native ABI; they do not claim
whole Worker or persistence equivalence.
"""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_worker_audit_jsonl_row import (
    FIELDS, TEXT, WIRE, build_rust_oracle, frame, invalid_frames, records,
)

HIA = Path(__file__).resolve().parents[1] / "src/worker_agent"
LINE = HIA / "audit_jsonl_line.hepta"
MEASURE = HIA / "audit_jsonl_line_measure.hepta"
INVALID, INSUFFICIENT = 0xffffffff, 0xfffffffe
FILL, SCRATCH = b"\xa5", b"\x19\x7e\xa3"


def qualification_rows():
    rows = records()
    base = ("", 0, "", *([None] * 15))
    # Every combination of the nine text option presence bits, using empty
    # strings, independently distinguishes None from Some("").
    for mask in range(1 << 9):
        row = list(base)
        for bit in range(9):
            row[bit + 3] = "" if mask & (1 << bit) else None
        rows.append(tuple(row))
    # All numeric option masks use present zero values, so payload equality
    # cannot hide a misplaced or lost presence bit.
    for mask in range(1 << 6):
        row = list(base)
        for bit in range(6):
            row[bit + 12] = 0 if mask & (1 << bit) else None
        rows.append(tuple(row))
    controls = "".join(chr(i) for i in range(32))
    unicode_edges = "\x7f\u0080\u07ff\u0800\ud7ff\ue000\uffff\U00010000\U0010ffff\u2028\u2029"
    row = list(base)
    for index in TEXT:
        row[index] = controls + '"\\/' + unicode_edges + "e\u0301"
    row[1] = (1 << 64) - 1
    row[12:] = [-(1 << 31), 255, 65535, (1 << 31) - 1, 255, -1]
    rows.append(tuple(row))
    # UTF-8 sequences straddle common transport sizes; native validation
    # must cover the complete field rather than independent byte chunks.
    for boundary in (63, 64, 127, 128, 4095, 4096, 65535):
        row = list(base)
        row[0] = "a" * (boundary - 1) + "\U00010000\x00\n"
        row[2] = "arbitrary status \u2028"
        rows.append(tuple(row))
    for value in (-(1 << 31), -(1 << 31) + 1, -1, 0, 1, (1 << 31) - 1):
        row = list(base)
        row[1] = (1 << 64) - 1
        row[12], row[15], row[17] = value, value, value
        row[13], row[14], row[16] = 255, 65535, 255
        rows.append(tuple(row))
    return rows


def extra_invalid_frames(valid):
    bad = list(invalid_frames(valid))
    for mask in (1 << 16, 1 << 31, 0xffffffff):
        bad.append(valid[:4] + struct.pack("<I", mask) + valid[8:])
    for invalid in (b"\x80", b"\xc0\x80", b"\xe0\x80\x80", b"\xed\xa0\x80",
                    b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"\xc2",
                    b"\xe2\x82", b"\xf0\x90\x80"):
        bad.append(WIRE.pack(b"WJL1", 1 << 8, *([0] * 7),
                             0, 0, *([0] * 8), len(invalid)) + invalid)
    return bad


class WorkerAuditJsonlLine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = qualification_rows()
        cls.payloads = [frame(row) for row in cls.rows]
        with tempfile.TemporaryDirectory(prefix="trnm-worker-json-only-") as tmp:
            oracle, cls.proof = build_rust_oracle(Path(tmp))
            raw = b"".join((json.dumps(dict(zip(FIELDS, row, strict=True)),
                                       ensure_ascii=False, sort_keys=True) + "\n").encode()
                           for row in cls.rows)
            replay = subprocess.run([str(oracle)], input=raw, capture_output=True,
                                    check=True, timeout=30)
        if replay.stderr or not replay.stdout.endswith(b"\n"):
            raise AssertionError("Original Rust oracle did not emit complete JSONL")
        cls.expected = replay.stdout[:-1].split(b"\n")
        if len(cls.expected) != len(cls.rows):
            raise AssertionError("Original Rust oracle row extent differs")
        cls.oracle_output_sha256 = hashlib.sha256(replay.stdout).hexdigest()
        for expected in cls.expected:
            if not expected.endswith(b"}") or expected.endswith(b"\n"):
                raise AssertionError("JSON-only row incorrectly retained its delimiter")

    def test_complete_typed_rows_measure_and_emit_exact_original_bytes(self):
        runs = {}
        for backend in ("selfhost", "direct"):
            observed = {}
            for entry, source in (("measure", MEASURE), ("line", LINE)):
                with self.subTest(backend=backend, entry=entry), NativeModule(
                        source, backend=backend, byte_exports=("f0",)) as native:
                    cases = []
                    for j, (request, expected) in enumerate(zip(
                            self.payloads, self.expected, strict=True)):
                        if entry == "measure":
                            capacity = 0 if j % 2 else 7
                            after = FILL * capacity
                        else:
                            capacity = len(expected) + (31 if j % 2 else 0)
                            after = expected + FILL * (capacity - len(expected))
                        cases.append((request, capacity, len(expected), after))
                    for start in range(0, len(cases), 32):
                        batch = cases[start:start + 32]
                        answers = native.call_many([
                            ("f0", [request, FILL * capacity, SCRATCH])
                            for request, capacity, _, _ in batch])
                        for (request, capacity, expected, after), answer in zip(batch, answers, strict=True):
                            answer.require_returned()
                            self.assertEqual(answer.value, expected)
                            self.assertEqual(answer.arguments, [request, after, SCRATCH])
                    observed[entry] = {"artifact_sha256": native.artifact_sha256,
                                       "rows": len(cases)}
            runs[backend] = observed
        print(json.dumps({**self.proof, "native": runs,
                          "oracle_output_sha256": self.oracle_output_sha256,
                          "scope": "complete typed JSON-only row, not Worker CLI"}, sort_keys=True))

    def test_complete_validation_precedes_capacity_and_refusals_are_atomic(self):
        valid = self.payloads[1]
        invalid = extra_invalid_frames(valid)
        runs = {}
        for backend in ("selfhost", "direct"):
            observed = {}
            for entry, source in (("measure", MEASURE), ("line", LINE)):
                with self.subTest(backend=backend, entry=entry), NativeModule(
                        source, backend=backend, byte_exports=("f0",)) as native:
                    cases = [(request, capacity, INVALID)
                             for request in invalid for capacity in (0, 619)]
                    if entry == "line":
                        for index in (0, 1, 2, len(self.payloads) - 1):
                            cases.extend((self.payloads[index], capacity, INSUFFICIENT)
                                         for capacity in (0, len(self.expected[index]) - 1))
                    for start in range(0, len(cases), 32):
                        batch = cases[start:start + 32]
                        answers = native.call_many([
                            ("f0", [request, FILL * capacity, SCRATCH])
                            for request, capacity, _ in batch])
                        for (request, capacity, expected), answer in zip(batch, answers, strict=True):
                            answer.require_returned()
                            self.assertEqual(answer.value, expected)
                            self.assertEqual(answer.arguments, [request, FILL * capacity, SCRATCH])
                    observed[entry] = len(cases)
            runs[backend] = observed
        print(json.dumps({"atomic_refusals": runs}, sort_keys=True))

    def test_versioned_core_preserves_original_field_and_value_logic(self):
        original = (HIA / "audit_jsonl_row.hepta").read_bytes()
        current = LINE.read_bytes()
        self.assertEqual(hashlib.sha256(original).hexdigest(),
                         "04056d8f5c03220a90ac5998cf224c40396505ebdfb30fc6867333fab71b06bf")
        def function(raw, name):
            found = re.findall(rb"(?ms)^fn " + name + rb"\([^\n]*\n.*?^end(?:\n|$)", raw)
            self.assertEqual(len(found), 1)
            return found[0]
        restored = function(current, b"wj_json_row").replace(
            b"fn wj_json_row(", b"fn wj_row(", 1).replace(
                b'"function":"wj_json_close"', b'"function":"wj_close"', 1)
        self.assertEqual(restored, function(original, b"wj_row"))
        original_entry = function(original, b"f0")
        restored_entry = function(current, b"f0").replace(
            b'"function":"wj_json_row"', b'"function":"wj_row"')
        self.assertEqual(restored_entry, original_entry)


if __name__ == "__main__":
    unittest.main(verbosity=2)
