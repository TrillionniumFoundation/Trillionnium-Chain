"""Independent private-buffer checks of the actual Bench diagnostic renderer."""

import json
from pathlib import Path
import struct
import unittest

from hia.platform.bench.main_build import diagnostics_catalog
from hia.tests.native_support import NativeModule


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/bench/main_diagnostics.hepta"
CATALOG = ROOT / "hia/src/bench/main_diagnostics.json"
NUMERIC_FIELDS = (0, 1, 2, 4, 5)
NUMERIC_CODES = tuple(base + field for base in (80, 96) for field in NUMERIC_FIELDS)
MARK = b"\xa5"
SCRATCH = b"scratch-must-remain-unchanged" * 8
REFUSED = 0xFFFFFFFE


class BenchUnicodeDiagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog_source = CATALOG.read_bytes()
        cls.catalog = diagnostics_catalog(cls.catalog_source)
        cls.entries = json.loads(cls.catalog_source)["entries"]
        cls.native = cls.enterClassContext(NativeModule(SOURCE, byte_exports=("f0",)))
        cls.addClassCleanup(cls.check_catalog_unchanged)

    @classmethod
    def check_catalog_unchanged(cls):
        if CATALOG.read_bytes() != cls.catalog_source:
            raise AssertionError("Bench literal catalog changed during native boundary checks")

    def framed(self, code, value, *, claimed_length=None):
        self.assertLessEqual(len(value), 127)
        header = bytearray(144)
        struct.pack_into("<H", header, 0, code)
        struct.pack_into("<H", header, 8, len(value) if claimed_length is None else claimed_length)
        header[16:16 + len(value)] = value
        return bytes(header) + self.catalog

    def expected(self, code, value):
        before, after = self.entries[str(code)]
        return before.encode("ascii") + value + after.encode("ascii")

    def check_cases(self, cases):
        for start in range(0, len(cases), 32):
            batch = cases[start:start + 32]
            inputs = [(wire, MARK * capacity, SCRATCH)
                      for _, wire, capacity, _ in batch]
            actual = self.native.call_many([("f0", list(arguments)) for arguments in inputs])
            for (label, wire, _, expected), before, got in zip(batch, inputs, actual, strict=True):
                with self.subTest(case=label):
                    got.require_returned()
                    self.assertEqual(got.value, len(expected) if expected else REFUSED)
                    self.assertEqual(got.arguments, [
                        wire, expected + before[1][len(expected):], SCRATCH])

    def test_complete_unicode_numeric_diagnostic_bytes(self):
        values = [text.encode("utf-8") for text in (
            "é", "\ufffd", "中文", "🙂", "e\u0301", "\u00a0", "1\u2028",
            "\u07ff", "\u0800", "\uffff", "\U00010000", "\U0010ffff",
            "ascii-é-中文-🙂-tail", "18446744073709551616é",
        )]
        values.append(b"x" * 123 + "🙂".encode("utf-8"))
        cases = []
        for code in NUMERIC_CODES:
            for index, value in enumerate(values):
                expected = self.expected(code, value)
                cases.append((f"numeric-{code}-{index}", self.framed(code, value),
                              len(expected) + index % 3 * 11, expected))
        self.check_cases(cases)

    def test_invalid_tail_refuses_without_output_or_scratch_writes(self):
        bad = (
            b"\0", b"\x01", b"\t", b"\n", b"\r", b"\x1b", b"\x1f", b"\x7f",
            b"\xc2\x80", b"\xc2\x9f", b"\x80", b"\xc0\xaf", b"\xc1\xbf",
            b"\xc2", b"\xc3x", b"\xe2\x82", b"\xe0\x80\x80", b"\xed\xa0\x80",
            b"\xf0\x80\x80\x80", b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"\xff",
        )
        prefix = "valid-é-🙂-".encode("utf-8")
        self.check_cases([(f"invalid-{code}-{index}", self.framed(code, prefix + tail),
                           2048, b"")
                          for code in NUMERIC_CODES for index, tail in enumerate(bad)])

    def test_positionals_use_complete_bounded_text(self):
        valid = (b"", "é".encode(), "--🙂é中文".encode(), b"x" * 123 + "🙂".encode())
        bad = (b"valid\x1b", b"valid\xff", "é\u0080".encode(), b"ab\xe2\x82")
        cases = []
        for i, value in enumerate(valid):
            expected = self.expected(90, value)
            cases.extend(((f"exact-{i}", self.framed(90, value), len(expected), expected),
                          (f"short-{i}", self.framed(90, value), len(expected) - 1, b"")))
        cases.extend((f"bad-{i}", self.framed(90, value), 2048, b"")
                     for i, value in enumerate(bad))
        self.check_cases(cases)

    def test_attached_value_invalid_text_refuses_atomically(self):
        bad = (b"safe\x1b", "é\u0080".encode(), b"ok\xf0\x9f\x99", b"ok\xff")
        self.check_cases([(f"attached-{code}-{i}", self.framed(code, value), 2048, b"")
                          for code in (86, 87, 88, 92, 93, 94)
                          for i, value in enumerate(bad)])

    def test_unicode_numeric_policy_does_not_expand_enum_echo(self):
        values = [text.encode("utf-8") for text in ("é", "mixedé", "中文", "🙂", "\ufffd")]
        cases = []
        for code in (102, 103):
            for index, value in enumerate(values):
                cases.append((f"enum-{code}-{index}", self.framed(code, value), 2048, b""))
        self.check_cases(cases)

    def test_utf8_byte_capacity_and_original_token_limit(self):
        value = b"x" * 123 + "🙂".encode("utf-8")
        self.assertEqual(len(value), 127)
        cases = []
        for code in NUMERIC_CODES:
            expected = self.expected(code, value)
            for capacity in (0, len(expected) - 1):
                cases.append((f"short-{code}-{capacity}", self.framed(code, value),
                              capacity, b""))
            cases.append((f"exact-{code}", self.framed(code, value), len(expected), expected))
            cases.append((f"over-token-{code}", self.framed(code, value, claimed_length=128),
                          2048, b""))
        self.check_cases(cases)


if __name__ == "__main__":
    unittest.main()
