"""Original RootEnvelopeV3 codec and native HIA canonical serialization parity."""
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_root_recovery_checkpoint import ROOT, original

SOURCE = ROOT / "hia/src/release_bundle/root_envelope_v3.hepta"
REFERENCE = ROOT / "hia/tests/rust_root_envelope_reference.rs"
WORK_BYTES = 132560


def observations(raw):
    result = []
    while raw:
        if len(raw) < 14:
            raise ValueError("Truncated original envelope observation")
        status, size, out_size, name_size = struct.unpack_from("<IIIH", raw)
        end = 14 + name_size + size + out_size
        if end > len(raw):
            raise ValueError("Truncated original envelope body")
        name = raw[14:14 + name_size].decode("ascii")
        start = 14 + name_size
        payload = raw[start:start + size]
        output = raw[start + size:end]
        if (status != 0 and output) or (status == 0 and len(output) != size + 63):
            raise ValueError("Original envelope result extent differs")
        result.append((name, payload, status, output))
        raw = raw[end:]
    return result


class RootEnvelopeTests(unittest.TestCase):
    def test_original_decode_and_typed_canonical_encode_for_every_action(self):
        with tempfile.TemporaryDirectory(prefix="m15-root-envelope-") as directory:
            rows = observations(original(Path(directory), reference=REFERENCE))
        self.assertEqual(len(rows), 117)
        self.assertEqual(len({name for name, *_ in rows}), len(rows))
        self.assertEqual(sum(status == 0 for _, _, status, _ in rows), 52)
        cases = {name: (payload, status, output) for name, payload, status, output in rows}
        self.assertEqual({status for _, _, status, _ in rows}, {0, 1, 3, 9})
        for name in ("normal-install", "normal-launch", "normal-final-use", "rotate",
                     "recover", "policy-change", "revoke"):
            canonical = cases[name + "-canonical"]
            encoded = cases[name + "-sorted-encode"]
            self.assertEqual((canonical[1], encoded[1]), (0, 0))
            self.assertEqual(canonical[2], encoded[2])
            self.assertEqual(cases[name + "-unsorted-decode"][1], 1)
        for name in ("zero-approval-before-later-cap", "short-approval-before-later-cap"):
            self.assertEqual(cases[name + "-decode"][1], 3)
            self.assertEqual(cases[name + "-encode"][1], 1)
        self.assertEqual(cases["parse-all-before-approval-order"][1], 3)
        self.assertEqual(cases["approval-order-before-possessions"][1], 1)
        initial = cases["normal-install-canonical"][2]
        changed_signature = cases["signature-byte-is-data"][2]
        changed_statement = cases["statement-byte-changes-identity"][2]
        self.assertEqual(initial[:64], changed_signature[:64])
        self.assertNotEqual(initial[64:], changed_signature[64:])
        self.assertNotEqual(changed_signature[:64], changed_statement[:64])
        self.assertGreater(len(cases["all-ten-long-signatures"][0]), 300000)

        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                work = b"W" * (WORK_BYTES + 16)
                for start in range(0, len(rows), 8):
                    group = rows[start:start + 8]
                    calls = [("f0", [payload, b"O" * (len(payload) + 79), work])
                             for _, payload, _, _ in group]
                    for (name, payload, status, expected), call, (_, args) in zip(
                        group, native.call_many(calls), calls, strict=True
                    ):
                        with self.subTest(backend=backend, case=name):
                            result = call.require_returned()
                            self.assertEqual(result.value, status)
                            self.assertEqual(result.arguments[0], payload)
                            self.assertEqual(result.arguments[1], expected + args[1][len(expected):])
                            self.assertEqual(result.arguments[2][WORK_BYTES:], work[WORK_BYTES:])

                for name in ("normal-install-canonical", "rotate-sorted-encode",
                             "all-ten-long-signatures"):
                    payload = cases[name][0]
                    for output, scratch in (
                        (b"O" * (len(payload) + 62), work),
                        (b"O" * (len(payload) + 63), work[:WORK_BYTES - 1]),
                    ):
                        args = [payload, output, scratch]
                        result = native.call("f0", args).require_returned()
                        self.assertEqual((result.value, result.arguments), (102, args))
                for payload in (b"", b"\x02" + cases["normal-install-canonical"][0][1:],
                                b"\x00" + bytes(524289)):
                    args = [payload, b"O" * 64, work]
                    result = native.call("f0", args).require_returned()
                    self.assertEqual((result.value, result.arguments), (100, args))


if __name__ == "__main__":
    unittest.main()
