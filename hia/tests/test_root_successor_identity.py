"""Private native RootStatementV3 identity parity for all five original actions."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_root_recovery_checkpoint import ROOT, original

SOURCE = ROOT / "hia/src/release_bundle/root_successor_identity_v3.hepta"
REFERENCE = ROOT / "hia/tests/rust_root_successor_identity_reference.rs"


class RootSuccessorIdentityTests(unittest.TestCase):
    def test_original_statement_operation_identity_for_all_actions(self):
        with tempfile.TemporaryDirectory(prefix="m15-root-successor-id-") as tmp:
            oracle = original(Path(tmp), reference=REFERENCE)
        rows = []
        while oracle:
            status, n = struct.unpack_from("<II", oracle)
            size = 64 if status == 0 else 0
            self.assertLessEqual(8 + n + size, len(oracle))
            rows.append((oracle[8:8 + n], status, oracle[8 + n:8 + n + size]))
            oracle = oracle[8 + n + size:]
        # Retain every predecessor successor-policy observation and its order.
        self.assertEqual([status for _, status, _ in rows[:13]], [0]*6 + [9, 9, 2, 3, 1, 1, 5])
        self.assertEqual(len(rows), 98)
        successes = [(data, value) for data, status, value in rows if status == 0]
        self.assertEqual(len(successes), 18)
        self.assertEqual({data[235] for data, _ in successes}, {1, 2, 3, 4, 5})
        self.assertEqual(len({value for _, value in successes}), len(successes))
        self.assertIn(10, {status for _, status, _ in rows})  # original Intent
        for data, value in successes:
            self.assertEqual(value, hashlib.sha512(
                b"TRNM/RootV3/Operation/v3\0" + len(data).to_bytes(8, "big") + data
            ).digest())
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend,
            ) as native:
                sentinel = b"O" * 72
                scratch = b"W" * 132264
                calls = [("f0", [data, sentinel, scratch]) for data, _, _ in rows]
                for begin in range(0, len(calls), 16):
                    group = rows[begin:begin + 16]
                    for case, (call, (data, status, value)) in enumerate(zip(
                        native.call_many(calls[begin:begin + 16]), group, strict=True
                    ), begin):
                        with self.subTest(backend=backend, case=case):
                            got = call.require_returned()
                            self.assertEqual(got.value, status)
                            self.assertEqual(got.arguments[:2], [data, value + sentinel[len(value):]])
                            self.assertEqual(got.arguments[2][132256:], scratch[132256:])
                for output, work in ((sentinel[:63], scratch), (sentinel, scratch[:132255])):
                    for data in (rows[0][0], rows[13][0], successes[-1][0]):
                        args = [data, output, work]
                        got = native.call("f0", args).require_returned()
                        self.assertEqual((got.value, got.arguments), (102, args))
                for data in (b"", b"X" * 235, b"X" * 32769):
                    args = [data, sentinel, scratch]
                    got = native.call("f0", args).require_returned()
                    self.assertEqual((got.value, got.arguments), (1, args))
