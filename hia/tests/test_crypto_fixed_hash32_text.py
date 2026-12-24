"""Portable hash32 text decoding: actual native machine bytes and refusal canaries."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/crypto/fixed_hash32_text.hepta"
OK, MALFORMED, WRONG_WIDTH, UPPERCASE, SHORT_OUTPUT = range(5)
HEX = frozenset(b"0123456789abcdefABCDEF")


def expected(raw, capacity):
    # Independent test-side spelling of the original lower-case hex contract;
    # actual acceptance/rejection and decoding are performed by HIA machine code.
    if len(raw) % 2 or any(value not in HEX for value in raw):
        return MALFORMED, b""
    if len(raw) != 64:
        return WRONG_WIDTH, b""
    if any(65 <= value <= 70 for value in raw):
        return UPPERCASE, b""
    if capacity < 32:
        return SHORT_OUTPUT, b""
    return OK, bytes.fromhex(raw.decode("ascii"))


def corpus():
    values = []
    # All byte substitutions, including byte strings outside Rust's &str domain.
    for position in range(64):
        for value in range(256):
            raw = b"0" * position + bytes([value]) + b"0" * (63 - position)
            values.append((raw, 37, 9))
    for length in range(131):
        for value in [b"0", b"a", b"A", b"g", b"\x00"]:
            values.append((value * length, 37, 9))
    for value in range(256):
        values.append((bytes([value] * 32).hex().encode(), 37, 9))
    values.extend([
        ("é".encode() * 32, 37, 9), ("𐀀".encode() * 16, 37, 9),
        (b"A" + b"0" * 62 + b"g", 37, 9),
        (b"g" + b"0" * 62 + b"A", 37, 9),
        (b"01" * 32, 32, 0),
        (b"0123456789abcdef" * 4, 50, 31),
        (b"aa" * 2048, 37, 9),
        (b"aa" * 2047 + b"gA", 37, 9),
    ])
    for capacity in range(32):
        for raw in (b"ab" * 32, b"Aa" * 32, b"gA", b"Aa"):
            values.append((raw, capacity, 0))
    return values


class FixedHash32TextTests(unittest.TestCase):
    def test_native_direct_and_selfhost_full_corpus(self):
        cases = corpus()
        observations = {}
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as module:
                for start in range(0, len(cases), 512):
                    batch = cases[start:start + 512]
                    results = module.call_many([
                        ("f0", [raw, b"\xa5" * capacity, b"\x5a" * scratch])
                        for raw, capacity, scratch in batch
                    ], timeout=60)
                    self.assertEqual(len(results), len(batch))
                    for (raw, capacity, scratch), result in zip(batch, results):
                        status, decoded = expected(raw, capacity)
                        got = result.require_returned()
                        out = decoded + b"\xa5" * (capacity - len(decoded))
                        self.assertEqual(got.value, status, (backend, raw, capacity))
                        self.assertEqual(got.arguments,
                                         [raw, out, b"\x5a" * scratch])
                observations[backend] = {
                    "cases": len(cases),
                    "artifact_sha256": module.artifact_sha256,
                    "compiler_sha256": module.receipt.get("compiler_sha256"),
                }
        print(json.dumps({"schema": "trnm.hia.fixed-hash32-native-observation.v1",
                          "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                          "backends": observations}, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
