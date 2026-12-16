"""Execute the independent V23 typed-result decision in both native backends.

The cases bind concrete original Unix transport branch priorities. Python only
frames inputs and checks returned bytes; it neither performs a Witness request
nor substitutes a host decision for the compiled HIA function.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "hia/platform/generation_witness_physical_result_v23"
MAGIC = b"WPR23V1\0"
REPLY = bytes((index * 37 + 11) & 255 for index in range(3481))
SCRATCH = bytes(range(93))
MAX_U64 = (1 << 64) - 1


def packet(*, operation=1, prior=0, entered=0, until=100, now=99,
           kind=255, phase=0, errno=0, sent=0, received=0, payload=b""):
    return struct.pack("<8s11Q", MAGIC, operation, prior, entered, until, now,
                       kind, phase, errno, sent, received, len(payload)) + payload


def terminal(*, operation=1, kind, phase, sent, received=0, errno=0, now=101):
    return packet(operation=operation, entered=1, kind=kind, phase=phase,
                  sent=sent, received=received, errno=errno, now=now,
                  payload=REPLY[:received])


class GenerationWitnessPhysicalResultV23(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = []
        try:
            for backend in ("selfhost", "direct"):
                module = NativeModule(HERE / "decision.hepta", byte_exports=("f0",), backend=backend)
                cls.modules.append((backend, module))
        except BaseException:
            for _, module in cls.modules:
                module.close()
            raise

    @classmethod
    def tearDownClass(cls):
        for _, module in cls.modules:
            module.close()

    def observe(self, rows):
        """Rows state expected branch outcomes, without a Python state machine."""
        for backend, module in self.modules:
            requests = [("f0", [row[1], b"\xa5" * row[-1], SCRATCH]) for row in rows]
            actual = module.call_many(requests)
            self.assertEqual(len(actual), len(rows))
            for row, answer in zip(rows, actual):
                name, wire, code, unavailable, fence, action, copied, capacity = row
                with self.subTest(backend=backend, case=name):
                    answer.require_returned()
                    self.assertEqual(answer.value, code)
                    self.assertEqual(answer.arguments[0], wire)
                    self.assertEqual(answer.arguments[2], SCRATCH)
                    output = answer.arguments[1]
                    if code in (100, 102):
                        self.assertEqual(output, b"\xa5" * capacity)
                        continue
                    values = struct.unpack("<8s11Q", wire[:96])
                    # Physical metadata survives exactly, including a rejected
                    # descriptor, but a not-entered/unavailable owner hides it.
                    metadata = (255, 0, 0, 0, 0)
                    if values[2] == 0 and values[3] == 1:
                        metadata = (values[6], values[8], values[7], values[9], values[10])
                    expected = (code, unavailable, fence, action, *metadata, len(copied))
                    self.assertEqual(struct.unpack("<10Q", output[:80]), expected)
                    self.assertEqual(output[80:80 + len(copied)], copied)
                    self.assertEqual(output[80 + len(copied):],
                                     b"\xa5" * (capacity - 80 - len(copied)))

    @staticmethod
    def row(name, wire, code, unavailable=0, fence=0, action=0, copied=b"", capacity=3590):
        return name, wire, code, unavailable, fence, action, copied, capacity

    def test_original_deadline_and_unavailable_precedence(self):
        rows = []
        for operation in (1, 2):
            for until, now, code, action in ((100, 99, 198, 4), (100, 100, 119, 0),
                                            (100, 101, 119, 0), (0, 0, 119, 0),
                                            (MAX_U64, MAX_U64 - 1, 198, 4),
                                            (MAX_U64, MAX_U64, 119, 0)):
                rows.append(self.row(f"before-transport-{operation}-{until}-{now}",
                    packet(operation=operation, until=until, now=now), code, action=action))
            for entered in (0, 1):
                rows.append(self.row(f"unavailable-priority-{operation}-{entered}",
                    packet(operation=operation, prior=1, entered=entered, until=0,
                           now=MAX_U64, kind=999, phase=999, errno=MAX_U64,
                           sent=MAX_U64, received=MAX_U64), 109, unavailable=1))
        self.observe(rows)

    def test_complete_receipt_requires_native_authentication_even_if_late(self):
        rows = []
        for operation in (1, 2):
            for now in (99, 100, 101, MAX_U64):
                rows.append(self.row(f"complete-{operation}-{now}",
                    terminal(operation=operation, kind=0, phase=3, sent=3554,
                             received=3481, now=now), 198, action=5, copied=REPLY))
        self.observe(rows)

    def test_terminal_os_result_preserves_actual_priority_and_progress(self):
        rows = []
        for operation in (1, 2):
            fence = int(operation == 2)
            for sent in (0, 1, 3553, 3554):
                rows.append(self.row(f"write-deadline-{operation}-{sent}",
                    terminal(operation=operation, kind=1, phase=1, sent=sent, now=100),
                    119, 1, fence))
            for received in (0, 1, 3480):
                rows.append(self.row(f"read-deadline-{operation}-{received}",
                    terminal(operation=operation, kind=1, phase=2, sent=3554,
                             received=received), 119, 1, fence))
                for now in (99, 100, 101):
                    rows.append(self.row(f"eof-{operation}-{received}-{now}",
                        terminal(operation=operation, kind=2, phase=2, sent=3554,
                                 received=received, now=now), 2301, 1, fence))
            for sent in (0, 1, 3553):
                for now in (99, 100, 101):
                    rows.append(self.row(f"write-zero-{operation}-{sent}-{now}",
                        terminal(operation=operation, kind=3, phase=1, sent=sent, now=now),
                        2302, 1, fence))
            # ETIMEDOUT (110) remains the real OS error even at/after the
            # Witness deadline; it is not the Witness deadline string domain.
            for errno in (5, 9, 32, 104, 110, 2147483647):
                for phase, sent, received in ((1, 0, 0), (1, 3553, 0), (2, 3554, 3480)):
                    for now in (99, 101):
                        rows.append(self.row(f"io-{operation}-{errno}-{phase}-{sent}-{now}",
                            terminal(operation=operation, kind=4, phase=phase, sent=sent,
                                     received=received, errno=errno, now=now),
                            2303, 1, fence))
        self.observe(rows)

    def test_malformed_physical_result_cannot_clear_entered_cas_risk(self):
        malformed = [
            dict(kind=255, phase=0, sent=0),
            dict(kind=999, phase=1, sent=0),
            dict(kind=0, phase=2, sent=3554, received=3481),
            dict(kind=0, phase=3, sent=3553, received=3481),
            dict(kind=0, phase=3, sent=3554, received=3480),
            dict(kind=0, phase=3, sent=3554, received=3481, errno=1),
            dict(kind=1, phase=1, sent=0, now=99),
            dict(kind=1, phase=1, sent=0, errno=1),
            dict(kind=1, phase=3, sent=3554),
            dict(kind=2, phase=1, sent=0),
            dict(kind=2, phase=2, sent=3553),
            dict(kind=2, phase=2, sent=3554, received=3481),
            dict(kind=2, phase=2, sent=3554, errno=1),
            dict(kind=3, phase=1, sent=3554),
            dict(kind=3, phase=2, sent=3554),
            dict(kind=3, phase=1, sent=0, received=1),
            dict(kind=3, phase=1, sent=0, errno=1),
            dict(kind=4, phase=1, sent=0, errno=0),
            dict(kind=4, phase=1, sent=0, errno=4),
            dict(kind=4, phase=2, sent=3554, errno=11),
            dict(kind=4, phase=1, sent=3554, errno=32),
            dict(kind=4, phase=1, sent=3555, errno=32),
            dict(kind=4, phase=1, sent=MAX_U64, errno=32),
            dict(kind=4, phase=1, sent=0, errno=2147483648),
            dict(kind=4, phase=1, sent=0, errno=MAX_U64),
            dict(kind=4, phase=MAX_U64, sent=0, errno=32),
        ]
        rows = []
        for operation in (1, 2):
            for index, options in enumerate(malformed):
                rows.append(self.row(f"entered-invalid-{operation}-{index}",
                    terminal(operation=operation, **options), 107, 1, int(operation == 2)))
            for options in (dict(kind=0), dict(phase=1), dict(errno=1), dict(sent=1),
                            dict(received=1), dict(received=1, payload=b"x")):
                rows.append(self.row(f"not-entered-invalid-{operation}-{options}",
                    packet(operation=operation, **options), 107))
            wrong = bytearray(terminal(operation=operation, kind=2, phase=2, sent=3554, received=1))
            wrong[80:88] = struct.pack("<Q", 2)
            rows.append(self.row(f"payload-progress-mismatch-{operation}", bytes(wrong),
                                 107, 1, int(operation == 2)))
            wrong[80:88] = struct.pack("<Q", MAX_U64)
            rows.append(self.row(f"impossible-read-count-{operation}", bytes(wrong),
                                 107, 1, int(operation == 2)))
        self.observe(rows)

    def test_structural_bounds_and_output_nonpublication(self):
        valid = packet()
        rows = [self.row(f"short-header-{size}", valid[:size], 100) for size in range(96)]
        for at in range(8):
            wrong = bytearray(valid)
            wrong[at] ^= 1
            rows.append(self.row(f"magic-{at}", bytes(wrong), 100))
        for options in (dict(operation=0), dict(operation=3), dict(operation=MAX_U64),
                        dict(prior=2), dict(entered=2), dict(payload=bytes(3482))):
            rows.append(self.row(f"structure-{options.keys()}", packet(**options), 100))
        rows.append(self.row("trailing-byte", valid + b"x", 100))
        wrong = bytearray(valid)
        wrong[88:96] = struct.pack("<Q", MAX_U64)
        rows.append(self.row("overflowing-payload", bytes(wrong), 100))
        for capacity in (0, 1, 79):
            rows.append(self.row(f"short-output-{capacity}", valid, 102, capacity=capacity))
        complete = terminal(kind=0, phase=3, sent=3554, received=3481)
        rows.append(self.row("complete-output-one-short", complete, 102, capacity=3560))
        rows.append(self.row("complete-output-exact", complete, 198,
                             action=5, copied=REPLY, capacity=3561))
        rows.append(self.row("error-output-exact", terminal(kind=2, phase=2, sent=3554),
                             2301, 1, capacity=80))
        self.observe(rows)

    def test_frozen_source_lineage_and_exact_generation(self):
        inputs = json.loads((HERE / "source-inputs.json").read_text())
        self.assertEqual(inputs["schema"], "trnm.generation-witness-physical-result.v23.inputs.v1")
        self.assertEqual(inputs["original_rust_tree"], "590c080d68b458b7cfc574ed368bb7bfc271a63c")
        for path, digest in inputs["sources"].items():
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest)
        spec = importlib.util.spec_from_file_location("v23_author", HERE / "authoring/generate.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name, text in module.derive().items():
            self.assertEqual((HERE / name).read_text(), text)


if __name__ == "__main__":
    unittest.main()
