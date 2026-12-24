"""Execute the bounded QRR1 arithmetic through both pinned native backends."""

import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.qualify_q24_ridge_residual import (
    L_BOUND, S_BOUND, SOURCE, W_BOUND, frame, python_reference, vectors,
)


ROOT = Path(__file__).resolve().parents[2]
ADAPTER = Path(__file__).with_name("q24_ridge_residual_reference.rs")
MARK = b"\xa5"


class Q24RidgeResidual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = {
            backend: cls.enterClassContext(NativeModule(
                SOURCE, backend=backend, byte_exports=("f0",)))
            for backend in ("direct", "selfhost")
        }
        cls.cases = vectors()
        if len({module.artifact_sha256 for module in cls.modules.values()}) != 2:
            raise ValueError("Expected independent direct and selfhost artifacts")

    def check_rows(self, rows):
        for backend, module in self.modules.items():
            for start in range(0, len(rows), 64):
                chunk = rows[start:start + 64]
                inputs = [(wire, MARK * capacity, b"s" * scratch)
                          for _, wire, capacity, scratch in chunk]
                actual = module.call_many([("f0", list(args)) for args in inputs])
                for (name, wire, capacity, _), before, observed in zip(
                        chunk, inputs, actual, strict=True):
                    status, output = python_reference(wire, capacity)
                    with self.subTest(backend=backend, case=name):
                        observed.require_returned()
                        self.assertEqual(observed.value, status)
                        self.assertEqual(observed.arguments, [
                            wire, output + before[1][len(output):], before[2]])

    def test_signed_formula_edges_and_seeded_numeric_vectors(self):
        valid = [case for case in self.cases if case["valid"]]
        self.assertEqual(len(valid), 971)
        self.check_rows([(case["name"], bytes.fromhex(case["wire_hex"]),
                          case["capacity"], case["scratch"]) for case in valid])

    def test_malformed_numeric_claim_and_short_output_atomicity(self):
        # The common NativeModule profile admits private spans up to 1 MiB.
        # QRR1 itself fixes only the input length and the 16-byte output prefix;
        # the historical standalone direct wrapper's 96-byte extent cap is
        # deliberately not imposed on this different caller profile.
        rejected = [case for case in self.cases if not case["valid"]
                    and case["expected_status"] < (1 << 32)]
        self.assertEqual(len(rejected), 215)
        self.check_rows([(case["name"], bytes.fromhex(case["wire_hex"]),
                          case["capacity"], case["scratch"]) for case in rejected])
        good = frame(0, [0] * 4, [0] * 4, 1, 0, 0)
        self.check_rows([("overlong-core-frame", good + b"\0", 32, 32)])

    def test_error_precedence_and_no_partial_publication(self):
        good = bytearray(frame(1, [W_BOUND] * 4, [S_BOUND] * 4,
                               L_BOUND, -W_BOUND, -S_BOUND))
        bad_header = bytearray(good)
        bad_header[68] = 1
        bad_header[8:12] = struct.pack("<i", W_BOUND + 1)
        bad_header[80] ^= 1
        bad_numeric = bytearray(good)
        bad_numeric[8:12] = struct.pack("<i", W_BOUND + 1)
        bad_numeric[80] ^= 1
        bad_claim = bytearray(good)
        bad_claim[80] ^= 1
        for wire, expected in ((bad_header, 100), (bad_numeric, 101),
                               (bad_claim, 103), (good, 102)):
            self.assertEqual(python_reference(wire, 0)[0], expected)
        self.check_rows([(f"ordered-{status}", bytes(wire), 0, 31)
                         for wire, status in ((bad_header, 100), (bad_numeric, 101),
                                              (bad_claim, 103), (good, 102))])

    def test_output_and_scratch_private_span_boundaries(self):
        positive = frame(0, [W_BOUND] * 4, [S_BOUND] * 4,
                         L_BOUND, -W_BOUND, -S_BOUND)
        negative = frame(0, [-W_BOUND] * 4, [S_BOUND] * 4,
                         L_BOUND, W_BOUND, S_BOUND)
        limit = 1_033_792 * (1 << 76)
        self.assertEqual(int.from_bytes(positive[80:], "little", signed=True), limit)
        self.assertEqual(int.from_bytes(negative[80:], "little", signed=True), -limit)
        self.assertLess(limit, 1 << 96)
        self.check_rows([(f"private-spans-{capacity}-{scratch}-{sign}", wire,
                          capacity, scratch)
                         for capacity, scratch in ((0, 0), (15, 0), (16, 0),
                                                   (17, 97), (97, 97), (4096, 4096))
                         for sign, wire in ((1, positive), (-1, negative))])

    def test_independent_pinned_rust_arithmetic_excerpt(self):
        expected_pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
        version = subprocess.run(["rustc", "--version"], capture_output=True,
                                 text=True, check=True, timeout=10).stdout.split()
        self.assertEqual(version[:2], ["rustc", expected_pin])
        manifest = json.loads((ROOT / "hia/qualification/q24_residual_48de/RUST_ORACLE_SOURCE.json").read_text())
        source = ADAPTER.read_bytes()
        # Bind the original checked-arithmetic block separately from its local
        # input adapter. The source provenance is retained with the integration.
        block = source[source.index(b"    let coefficient = "):source.index(b"    Ok(residuals)")]
        self.assertEqual(hashlib.sha256(block).hexdigest(),
                         "300c4054e4c7070c1e192b39c43135e9d0df398498b0345af5753b812a559544")
        self.assertEqual(hashlib.sha256(block).hexdigest(), manifest["exact_block_sha256"])
        self.assertEqual(hashlib.sha256(source).hexdigest(), manifest["oracle_source_sha256"])
        valid = [case for case in self.cases if case["valid"]]
        wires = [bytes.fromhex(case["wire_hex"]) for case in valid]
        expected = b"".join(abs(int.from_bytes(wire[80:], "little", signed=True))
                            .to_bytes(16, "little") for wire in wires)
        with tempfile.TemporaryDirectory(prefix="trnm-qrr1-original-") as temporary:
            binary = Path(temporary) / "original"
            subprocess.run(["rustc", "--edition=2024", "-Dwarnings", "-C", "opt-level=0",
                            str(ADAPTER), "-o", str(binary)], check=True,
                           capture_output=True, timeout=30)
            result = subprocess.run([str(binary)], input=b"".join(wires),
                                    capture_output=True, check=True, timeout=15)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(result.stdout, expected)
        self.check_rows([(case["name"], wire, 16, 0)
                         for case, wire in zip(valid, wires, strict=True)])


if __name__ == "__main__":
    unittest.main()
