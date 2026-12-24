"""Borrowed UTF-8 numeric configuration against eight genuine Worker declarations."""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import random
import struct
import tempfile
import unittest
from hia.tests.native_support import MAX_EXTENT, NativeModule
from hia.tests.worker_numeric_config_original import OriginalNumericReference, identity, save

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/adapter_retry_config_v2.hepta"
QUOTES = '"\'`“”‘’«»‹›〈〉《》⟨⟩「」『』'
FILLERS = [0xfeff, *range(0x200b, 0x2010), 0x61c, *range(0x2060, 0x2065),
           *range(0x2066, 0x206a), 0xad, 0x34f, 0x180e, 0xfe0e, 0xfe0f]
SPACES = [9, 10, 11, 12, 13, 32, 0x85, 0xa0, 0x1680, *range(0x2000, 0x200b),
          0x2028, 0x2029, 0x202f, 0x205f, 0x3000]


def case(text, width=64, cli=None, default=73, minimum=0):
    return dict(text=text, width=width, cli=cli, default=default, minimum=minimum)


def metadata(row):
    return struct.pack("<8sBBBBQQQ", b"WNC00002", row["width"], row["cli"] is not None,
                       row["text"] is not None, 0, 0 if row["cli"] is None else row["cli"],
                       row["default"], row["minimum"])


def borrowed_input(row):
    return b"" if row["text"] is None else row["text"].encode("utf-8")


def fullwidth(text):
    return "".join(chr(ord(ch) - ord('0') + ord('０')) if '0' <= ch <= '9' else ch for ch in text)


def common_cases():
    rows = []
    anchors = [None, "", "0", "1", "+1", "-0", "-1", "＋１", "－０", "−0",
               "+", "＋", "++1", "+＋1", "1_000", "1e3", "1.0", "١٢", "²", "１２３",
               "  '１'  ", "\"＋\0１\u200b２\"", "1 2", "1\u30002", "1\x852", "+\"1", "+'",
               "\u20651", "\u206a1", "\u00a01\u3000", "\U0010ffff", "１２３　"]
    points = sorted(set([*range(257), *FILLERS, *SPACES, *map(ord, QUOTES),
                         0x180d, 0x180f, 0x205f, 0x2065, 0x206a, 0xfe0d, 0xfe10,
                         0xff0a, 0xff0b, 0xff0c, 0xff0d, 0xff0e, 0xff0f, 0xff10, 0xff19, 0xff1a,
                         0x2212, 0x1f600, 0x10ffff]))
    for width in (32, 64):
        cap = (1 << width) - 1
        for text in anchors:
            for cli, default, minimum in ((None, 73, 0), (None, 0, 5), (0, 73, 0),
                                          (0, 73, 1), (cap, 0, cap)):
                rows.append(case(text, width, cli, default, minimum))
        for point in points:
            ch = chr(point)
            rows += [case(ch + "12", width), case("1" + ch + "2", width), case("12" + ch, width)]
        rows += [case(a + "＋１２" + b, width) for a in QUOTES for b in QUOTES]
        numbers = sorted({0, 1, 2, 9, 10, 255, 256, (1 << 31)-1, 1 << 31,
                          min(cap, 1 << 32), cap // 2, cap - 1, cap, cap + 1})
        for value in numbers:
            for text in (str(value), "+" + str(value), fullwidth(str(value)),
                         "'＋" + fullwidth(str(value)) + "'", "0" * 28 + str(value)):
                for minimum in (0, 1, cap // 2, cap):
                    rows.append(case(text, width, None, 0, minimum))
                    rows.append(case(text, width, 0, cap, minimum))
        tokens = ["0", "1", "9", "０", "９", "+", "＋", "-", "－", "−", "'", "“", "»",
                  " ", "\n", "\0", "\x7f", "\u200b", "\u2060", "\u2065", "\ufe0f", "中", "😀"]
        rng = random.Random(0x574e4332 + width)
        for _ in range(256):
            text = "".join(rng.choices(tokens, k=rng.randrange(48)))
            rows.append(case(text, width, rng.choice([None, 0, 1, cap]),
                             rng.choice([0, 7, cap]), rng.choice([0, 1, 7, cap])))
        for count in (65535, 65536, 65537, 999999):
            rows.append(case("0" * count + "1", width))
        rows.append(case("\u200b" * 40000 + "＋１２", width))
    seen, result = set(), []
    for row in rows:
        key = tuple(row[name] for name in ("width", "cli", "text", "default", "minimum"))
        if key not in seen:
            seen.add(key)
            result.append(row)
    return result


def large_cases():
    scalars = "".join(chr(n) for n in range(0x110000) if not 0xd800 <= n <= 0xdfff)
    return [
        case("\u200b" * (MAX_EXTENT // 3 + 12) + "＋１８４４６７４４０７３７０９５５１６１５"),
        case("0" * (MAX_EXTENT + 37) + "１", 32),
        case(scalars),
        case("😀" * 400000, cli=(1 << 64) - 1, minimum=(1 << 64) - 1),
    ]


class WorkerNumericConfigV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("TRNM_HIA_NUMERIC_CONFIG_BACKEND", "both")
        if selected not in ("direct", "selfhost", "both"):
            raise AssertionError("Unknown numeric configuration backend")
        root = os.environ.get("TRNM_HIA_NUMERIC_CONFIG_EVIDENCE")
        if root:
            cls.evidence = Path(root).absolute()
            cls.evidence.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="trnm-numeric-v2-")
            cls.addClassCleanup(temporary.cleanup)
            cls.evidence = Path(temporary.name)
        cls.reference = OriginalNumericReference(cls.evidence / "actual-original")
        cls.common = common_cases()
        cls.common_expected = cls.reference.observe(cls.common, "common")
        cls.large = large_cases() if selected != "direct" else []
        cls.large_expected = cls.reference.observe(cls.large, "large") if cls.large else []
        cls.modules = {}
        for backend in (("direct", "selfhost") if selected == "both" else (selected,)):
            native = NativeModule(SOURCE, backend=backend, byte_exports=("f0",),
                                  max_input_extent=8 * MAX_EXTENT if backend == "selfhost" else MAX_EXTENT)
            cls.addClassCleanup(native.close)
            cls.modules[backend] = native
            out = cls.evidence / backend
            out.mkdir()
            save(out / "native-core.json", native.document)
            save(out / "native-receipt.json", native.receipt)
            library = native.library.read_bytes()
            if hashlib.sha256(library).hexdigest() != native.artifact_sha256:
                raise AssertionError("The actual native library differs from its receipt")
            (out / "native-library.so").write_bytes(library)
            if (native.receipt["claims"]["fallback_used"] is not False
                    or native.receipt["claims"]["self_hosted"] is not (backend == "selfhost")):
                raise AssertionError("The selected native backend identity or fallback claim differs")

    def calls(self, native, rows):
        for start in range(0, len(rows), 64):
            group = rows[start:start + 64]
            observations = native.call_many([("f0", (request, output, meta))
                                             for request, output, meta, _, _ in group], timeout=60)
            for observed, (request, output, meta, status, prefix) in zip(observations, group, strict=True):
                observed.require_returned()
                self.assertEqual((observed.value, tuple(observed.arguments)),
                                 (status, (request, prefix + output[len(prefix):], meta)))

    def test_exact_actual_worker_declarations_and_native_backends(self):
        for backend, native in self.modules.items():
            cases = self.common + (self.large if backend == "selfhost" else [])
            expected = self.common_expected + (self.large_expected if backend == "selfhost" else [])
            rows = [(borrowed_input(row), b"\xa5" * 25, metadata(row), 0, struct.pack("<Q", value))
                    for row, value in zip(cases, expected, strict=True)]
            self.calls(native, rows)
            observed = [{"width": row["width"], "cli": row["cli"], "env_present": row["text"] is not None,
                         "default": row["default"], "minimum": row["minimum"],
                         "input": identity(borrowed_input(row)), "metadata": identity(metadata(row)),
                         "actual_original_value": value, "exact_native_value": value}
                        for row, value in zip(cases, expected, strict=True)]
            save(self.evidence / backend / "parity.json", {
                "status": "PASS", "actual_original_cases": len(cases), "native_calls": len(cases),
                "all_exact_values_equal": True, "metadata_and_output_tail_unchanged": True,
                "native_artifact_sha256": native.artifact_sha256,
                "native_fallback_used": False, "complete_worker_execution_claimed": False,
                "cases": observed})
            print(f"numeric-v2 backend={backend} actual-original-pairs={len(cases)}", flush=True)
        self.reference.unchanged()

    def test_original_priority_boundaries_and_default_is_not_clamped(self):
        fixtures = [
            (case(None, cli=9, default=1, minimum=7), 9),
            (case("＋１０", cli=6, default=0, minimum=7), 10),
            (case("5", default=0, minimum=7), 0),
            (case(None, default=0, minimum=5), 0),
            (case("−0"), 73), (case("1\0\u200b2"), 12), (case("1 2"), 73),
            (case("18446744073709551615", default=0), (1 << 64)-1),
            (case("18446744073709551616", default=11), 11),
            (case("4294967295", 32, default=0, minimum=(1 << 32)-1), (1 << 32)-1),
            (case("+'1"), 73), (case("'＋１２'"), 12), (case(" \u3000 "), 73),
        ]
        values = self.reference.observe([row for row, _ in fixtures], "semantic-anchors")
        self.assertEqual(values, [expected for _, expected in fixtures])
        calls = [(borrowed_input(row), b"\xa5" * 25, metadata(row), 0, struct.pack("<Q", value))
                 for (row, _), value in zip(fixtures, values, strict=True)]
        for native in self.modules.values():
            self.calls(native, calls)

    def test_cli_short_circuit_and_complete_consumed_utf8(self):
        bad = [bytes([byte]) for byte in range(0x80, 0x100)]
        bad += [b"\xc0\x80", b"\xe0\x80\x80", b"\xed\xa0\x80", b"\xf0\x80\x80\x80",
                b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"\xc2x", b"\xe1\x80x", b"\xf1\x80\x80x"]
        for text in ("é", "链", "😀", "\U0010ffff"):
            encoded = text.encode()
            bad += [encoded[:width] for width in range(1, len(encoded))]
        ordinary = metadata(case("", default=17, minimum=1))
        winning = metadata(case("", cli=(1 << 64)-1, default=17, minimum=(1 << 64)-1))
        rows = []
        for invalid in bad:
            for prefix in (b"", b"0", b"not-a-number", b"'0\0"):
                raw = prefix + invalid
                rows += [(raw, b"\xa5" * n, ordinary, 100, b"") for n in (0, 25)]
                rows += [(raw, b"\xa5" * 25, winning, 0, struct.pack("<Q", (1 << 64)-1)),
                         (raw, b"", winning, 102, b"")]
        for backend, native in self.modules.items():
            with self.subTest(backend=backend):
                self.calls(native, rows)
        if "selfhost" in self.modules:
            self.calls(self.modules["selfhost"], [
                (b"0" * (MAX_EXTENT + 37) + b"\xff", b"", ordinary, 100, b""),
                (b"\xff" * (MAX_EXTENT + 37), b"\xa5" * 25, winning, 0, struct.pack("<Q", (1 << 64)-1)),
            ])

    def test_metadata_capacity_and_unchanged_tails(self):
        canonical = metadata(case("１２", default=3, minimum=1))
        invalid = [canonical[:n] for n in range(36)] + [canonical + b"\0"]
        for at, values in ((0, (0, 86)), (8, (0, 4, 8, 31, 33, 255)),
                           (9, (2, 255)), (10, (2, 255)), (11, (1, 255))):
            for value in values:
                changed = bytearray(canonical)
                changed[at] = value
                invalid.append(bytes(changed))
        changed = bytearray(canonical)
        struct.pack_into("<Q", changed, 12, 1)
        invalid.append(bytes(changed))
        for at in (12, 20, 28):
            changed = bytearray(metadata(case("１２", 32, cli=0)))
            struct.pack_into("<Q", changed, at, 1 << 32)
            invalid.append(bytes(changed))
        rows = [("１２".encode(), b"\xa5" * 25, meta, 100, b"") for meta in invalid]
        rows += [(b"12", b"\xa5" * 25, metadata(case(None)), 100, b"")]
        rows += [("１２".encode(), b"\xa5" * n, canonical, 102, b"") for n in range(8)]
        rows += [("１２".encode(), b"\xa5" * n, canonical, 0, struct.pack("<Q", 12)) for n in (8, 25)]
        for backend, native in self.modules.items():
            with self.subTest(backend=backend):
                self.calls(native, rows)

    def test_selfhost_borrows_inputs_beyond_one_mebibyte(self):
        if "selfhost" not in self.modules:
            self.skipTest("Direct retains its separate one-MiB test wrapper extent")
        self.assertEqual(len(self.large), 4)
        self.assertTrue(all(len(borrowed_input(row)) > MAX_EXTENT for row in self.large))
        self.assertGreater(len(borrowed_input(self.large[2])), 4 * MAX_EXTENT)
        self.assertEqual(self.large_expected, [(1 << 64)-1, 1, 73, (1 << 64)-1])


if __name__ == "__main__":
    unittest.main()
