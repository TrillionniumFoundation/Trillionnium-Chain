"""Native assigned eligibility and the complete original Worker observer."""
from __future__ import annotations

import itertools
import os
from pathlib import Path
import random
import struct
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.worker_assigned_original import original_observations

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/assigned_eligibility.hepta"
WHITESPACE = "".join(chr(c) for c in (*range(9, 14), 32, 0x85, 0xa0, 0x1680,
                                     *range(0x2000, 0x200b), 0x2028, 0x2029,
                                     0x202f, 0x205f, 0x3000))
SCRATCH = b"\x6d" * 23


def request(status: str | bytes, assigned: str | bytes | None,
            worker: str | bytes) -> bytes:
    def as_bytes(value):
        return value.encode() if isinstance(value, str) else value
    status_bytes = as_bytes(status)
    assigned_bytes = b"" if assigned is None else as_bytes(assigned)
    worker_bytes = as_bytes(worker)
    return (struct.pack("<8s4Q", b"WAEL0001", int(assigned is not None),
                        len(status_bytes), len(assigned_bytes), len(worker_bytes))
            + status_bytes + assigned_bytes + worker_bytes)


def expected(status: str, assigned: str | None, worker: str) -> int:
    normalized = status.strip(WHITESPACE)
    normalized = "".join("_" if c in " -" else chr(ord(c) - 32)
                         if "a" <= c <= "z" else c for c in normalized)
    if normalized != "ASSIGNED":
        return 1
    if assigned is None:
        return 2
    return 0 if assigned == worker else 3


def public_cases():
    rows = []
    statuses = ("OPEN", "ASSIGNED", "COMMIT_QUEUED", "REVEAL_SUBMITTED", "REJECTED",
                "FAILED_ADAPTER", "FAILED_SUBMISSION", "", "not-a-state",
                "\x1cASSIGNED\x1f", "ASSIGNED\0", "a\u017f\u017figned",
                "\ufeffASSIGNED", "ASSIGNED\u200b", "ASSIGNED\u180e", "分配")
    workers = (None, "", "worker-a", "WORKER-A", "worker-a ", "\0", "链",
               "é", "e\u0301", "\U0010ffff", "👩\u200d💻")
    for status, assigned, worker in itertools.product(statuses, workers, workers[1:]):
        rows.append((status, assigned, worker))
    for left, right in itertools.product(WHITESPACE, repeat=2):
        rows += [(left + "aSsIgNeD" + right, None, ""),
                 (left + "aSsIgNeD" + right, "", ""),
                 (left + "aSsIgNeD" + right, "worker", "worker ")]
    for position in range(8):
        for char in ("\0", "\t", "\n", " ", "-", "_", "\u017f", "\u0131", "\u212a"):
            token = "ASSIGNED"[:position] + char + "ASSIGNED"[position + 1:]
            rows.append((token, "a", "a"))
    rng = random.Random(0x41535349474E)
    alphabet = "aAzZ_- \0\t链é\u00a0\u202f"
    for _ in range(384):
        worker = "".join(rng.choice(alphabet) for _ in range(rng.randrange(36)))
        assigned = rng.choice((None, worker, worker + " ", worker.swapcase()))
        status = rng.choice(("ASSIGNED", "\u3000assigned\u0085", "OPEN", "assigned-"))
        rows.append((status, assigned, worker))
    return rows


class WorkerAssignedEligibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = os.environ.get("TRNM_HIA_ASSIGNED_BACKEND", "selfhost")
        extent = (17 << 20) if cls.backend == "selfhost" else (1 << 20)
        cls.native = NativeModule(SOURCE, byte_exports=("f0",), backend=cls.backend,
                                  max_input_extent=extent)
        cls.addClassCleanup(cls.native.close)
        expected_exports = ({"f0"} if cls.backend == "selfhost" else
                            {"f0", "rs_literal_len", "rs_literal_byte",
                             "rs_normal_byte", "or_space"})
        if cls.native.exports != frozenset(expected_exports):
            raise AssertionError("Unexpected assigned eligibility export roster: "
                                 + repr(cls.native.exports))
        cls.native_calls = 0

    def check_cases(self, rows):
        rows = list(rows)
        for offset in range(0, len(rows), 48):
            batch = rows[offset:offset + 48]
            result = self.native.call_many(
                [("f0", [raw, b"\xa5" * capacity, SCRATCH])
                 for raw, code, reason, capacity in batch], timeout=60)
            self.assertEqual(len(result), len(batch))
            for sent, got in zip(batch, result):
                raw, code, reason, capacity = sent
                got.require_returned()
                self.assertEqual(got.value, code, raw[:100].hex())
                output = b"\xa5" * capacity
                if code == 0:
                    output = struct.pack("<8sQ", b"WAER0001", reason) + output[16:]
                self.assertEqual(got.arguments, [raw, output, SCRATCH])
                type(self).native_calls += 1

    def test_all_typed_status_worker_and_ordered_decisions(self):
        self.check_cases((request(*row), 0, expected(*row), 29) for row in public_cases())

    def test_none_and_some_empty_remain_distinct(self):
        self.check_cases((request(*row), 0, reason, 16) for row, reason in [
            (("ASSIGNED", None, ""), 2), (("ASSIGNED", "", ""), 0),
            (("OPEN", None, ""), 1), (("OPEN", "", ""), 1),
            (("ASSIGNED", "", " "), 3), (("ASSIGNED", " ", ""), 3)])

    def test_framing_widths_and_every_truncation(self):
        base = request("ASSIGNED", "worker", "worker")
        rows = [(base[:size], 100, 0, 29) for size in range(len(base))]
        rows.append((base + b"x", 100, 0, 29))
        for offset in range(8):
            changed = bytearray(base)
            changed[offset] ^= 128
            rows.append((bytes(changed), 100, 0, 29))
        for field in (8, 16, 24, 32):
            for value in (2, 255, 1 << 32, 1 << 63, (1 << 64) - 1):
                changed = bytearray(base)
                struct.pack_into("<Q", changed, field, value)
                rows.append((bytes(changed), 100, 0, 29))
        malformed_none = bytearray(base)
        struct.pack_into("<Q", malformed_none, 8, 0)
        rows.append((bytes(malformed_none), 100, 0, 29))
        self.check_cases(rows)

    def test_complete_utf8_admission_precedes_semantic_result_or_capacity(self):
        invalid = [bytes((byte,)) for byte in range(128, 256)]
        invalid += [b"\xc0\x80", b"\xc1\xbf", b"\xe0\x80\x80", b"\xed\xa0\x80",
                    b"\xf0\x80\x80\x80", b"\xf4\x90\x80\x80",
                    b"\xf5\x80\x80\x80", b"\xc2", b"\xe0\xa0", b"\xf0\x90\x80"]
        rows = []
        for bad in invalid:
            for raw in (request(bad, None, ""), request("OPEN", bad, ""),
                        request("OPEN", None, bad), request("ASSIGNED", "x", b"x" + bad)):
                rows += [(raw, 101, 0, 29), (raw, 101, 0, 0)]
        self.check_cases(rows)

    def test_output_capacity_and_suffix_atomicity(self):
        rows = []
        for case in [("ASSIGNED", "", ""), ("OPEN", None, ""),
                     ("ASSIGNED", None, ""), ("ASSIGNED", "a", "A")]:
            raw = request(*case)
            rows.extend((raw, 102, 0, capacity) for capacity in range(16))
            rows.extend((raw, 0, expected(*case), capacity) for capacity in (16, 17, 71))
        self.check_cases(rows)

    def test_large_unicode_spans_and_scratch_reuse(self):
        statuses = ["\u2007" * 32000 + "assigned" + "\u3000" * 32000,
                    "\u2007" * 32000 + "not-assigned" + "\u3000" * 32000]
        worker = "链\0é" * 30000
        rows = [(request(status, worker, worker), 0, expected(status, worker, worker), 33)
                for status in statuses]
        rows += [(request("ASSIGNED", worker + "x", worker + "y"), 0, 3, 16)]
        self.check_cases(rows)

    def test_selfhost_above_the_runner_default_mebibyte(self):
        if self.backend != "selfhost":
            self.skipTest("Direct foreign-buffer wrapper has its declared 1 MiB fixture bound")
        worker = "链" * 400000
        self.check_cases([
            (request("ASSIGNED", worker, worker), 0, 0, 29),
            (request("ASSIGNED", worker + "x", worker + "y"), 0, 3, 29),
            (request("\u3000" * 400000 + "assigned", "", ""), 0, 0, 29),
        ])

    def test_actual_original_worker_function_and_retained_regression(self):
        rows = public_cases()
        original = original_observations(rows)
        self.assertEqual(original, [expected(*row) for row in rows])
        self.check_cases((request(*row), 0, reason, 29) for row, reason in zip(rows, original))


if __name__ == "__main__":
    unittest.main()
