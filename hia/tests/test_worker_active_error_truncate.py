"""Uncapped diagnostic formatting against the genuine current ordinary Worker."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import random
import struct
import tempfile
import unittest

from hia.tests.native_support import MAX_EXTENT, NativeModule
from hia.tests.worker_active_error_truncate_original import (
    MAIN, declaration, observe_current_worker, original_functions,
)

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/adapter_error_truncate_v2.hepta"
MAX64 = (1 << 64) - 1
SCRATCH = b"\x7d" * 19


def frame(text, maximum):
    return b"WET00002" + struct.pack("<Q", maximum) + text


def common_cases():
    cases = []
    mixed = "A\0🇨🇳e\u0301\u200d你好🙂Z"
    for text in ("", mixed, " \t\n", "\u200b\ufeff", "a" * 512, "🙂" * 513):
        for maximum in (0, 1, 2, 3, 9, 511, 512, 513, 1 << 32, 1 << 63, MAX64):
            cases.append({"text": text, "maximum": maximum})
    points = set(range(256))
    for center in (0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff,
                   0x300, 0x61c, 0x200b, 0x2060, 0xfeff):
        points.update(point for point in range(center - 2, center + 3)
                      if 0 <= point <= 0x10ffff and not 0xd800 <= point <= 0xdfff)
    for point in sorted(points):
        for maximum in (0, 1, 2, 3):
            cases.append({"text": "A" + chr(point) + "Z", "maximum": maximum})
    rng = random.Random(0x57455432)
    alphabet = [chr(point) for point in sorted(points)] + ["链", "🙂", "\u200d"]
    for _ in range(192):
        cases.append({"text": "".join(rng.choices(alphabet, k=rng.randrange(120))),
                      "maximum": rng.choice((0, 1, 2, 3, 31, 32, 119, MAX64))})
    for count in (9, 10, 99, 100, 999, 1000, 9999, 10000,
                  65535, 65536, 65537, 99999, 100000, 100001, 999999, 1000000):
        cases.append({"text": "x" * count, "maximum": 0})
    for count in (65535, 65536, 65537, 100000):
        for maximum in (count - 1, count, MAX64):
            cases.append({"text": "中" * (count // 3) + "x" * (count % 3),
                          "maximum": maximum})
    cases.extend((
        {"text": "x" * 1000000, "maximum": MAX64},
        {"text": "🙂" * 250000, "maximum": 249999},
        {"text": "\0" * 65537, "maximum": 512},
    ))
    return cases


def large_cases():
    ascii_text = "a" * (MAX_EXTENT + 257)
    multibyte = "🙂\0链e\u0301" * 180000
    return [{"text": text, "maximum": maximum}
            for text in (ascii_text, multibyte)
            for maximum in (0, 512, MAX64)]


class WorkerTruncationOriginalIntegrity(unittest.TestCase):
    def setUp(self):
        self.source = (ROOT / MAIN).read_bytes()
        self.name, self.pins = original_functions(self.source)

    def test_current_actual_formatter_and_both_callsites_are_pinned(self):
        self.assertEqual(set(self.pins), {"truncate_for_error", "run_llm_adapter_once"})
        self.assertIn(self.name, ("truncate_for_error", "truncate_for_error_original"))

    def test_only_explicit_original_declaration_rename_is_accepted(self):
        marker = ("fn " + self.name + "(").encode()
        changed = self.source.replace(marker, b"fn truncate_for_error_original(", 1)
        self.assertEqual(original_functions(changed)[0], "truncate_for_error_original")

    def test_formatter_body_and_actual_caller_changes_are_refused(self):
        block = declaration(self.source, self.name)
        self.assertEqual(block.count(b"raw.chars().count()"), 1)
        changed = self.source.replace(block, block.replace(b"raw.chars().count()", b"raw.len()"), 1)
        with self.assertRaises(AssertionError):
            original_functions(changed)
        changed = self.source.replace(b"truncate_for_error(&stderr, 512)",
                                      b"truncate_for_error(&stderr, 511)", 1)
        self.assertNotEqual(changed, self.source)
        with self.assertRaises(AssertionError):
            original_functions(changed)

    def test_duplicated_original_formatter_is_refused(self):
        with self.assertRaises(AssertionError):
            original_functions(self.source + b"\n" + declaration(self.source, self.name))


class WorkerActiveErrorTruncate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        choice = os.environ.get("TRNM_HIA_TRUNCATE_BACKEND", "both")
        if choice not in ("direct", "selfhost", "both"):
            raise AssertionError("Unknown truncation backend selection")
        backends = ("direct", "selfhost") if choice == "both" else (choice,)
        target = os.environ.get("TRNM_HIA_TRUNCATE_EVIDENCE")
        if target:
            cls.evidence = Path(target).absolute()
            cls.evidence.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="trnm-active-truncate-evidence-")
            cls.addClassCleanup(temporary.cleanup)
            cls.evidence = Path(temporary.name)
        cls.common = common_cases()
        cls.modules, cls.observed = {}, {}
        for backend in backends:
            native = NativeModule(SOURCE, backend=backend, byte_exports=("f0",),
                                  max_input_extent=4 * MAX_EXTENT if backend == "selfhost" else MAX_EXTENT)
            cls.addClassCleanup(native.close)
            cls.modules[backend] = native
            cases = cls.common + (large_cases() if backend == "selfhost" else [])
            cls.observed[backend] = observe_current_worker(cases, native, cls.evidence / backend)

    def test_genuine_current_worker_unicode_and_full_width_limits(self):
        for backend, result in self.observed.items():
            with self.subTest(backend=backend):
                observation = result["observation"]
                count = len(self.common) + (len(large_cases()) if backend == "selfhost" else 0)
                self.assertEqual(result["status"], "PASS")
                self.assertTrue(result["source_unchanged"])
                self.assertTrue(result["complete_original_workspace"])
                self.assertFalse(result["native_fallback_used"])
                self.assertTrue(observation["all_exact_bytes_equal"])
                self.assertEqual(observation["native_calls"], count)
                self.assertEqual(observation["original_calls"], count)
                self.assertEqual(len(observation["cases"]), count)
                self.assertEqual(result["native_artifact_sha256"], self.modules[backend].artifact_sha256)
                print(f"active truncation backend={backend} exact_current_worker_cases={count}", flush=True)
        if set(self.observed) == {"direct", "selfhost"}:
            direct = self.observed["direct"]["observation"]["cases"]
            selfhost = self.observed["selfhost"]["observation"]["cases"]
            self.assertEqual(direct, selfhost[:len(self.common)])

    def test_selfhost_large_input_and_output_are_not_policy_capped(self):
        if "selfhost" not in self.observed:
            self.skipTest("Stock Direct byte wrapper retains its separate one-MiB fixture extent")
        rows = self.observed["selfhost"]["observation"]["cases"][len(self.common):]
        self.assertEqual(len(rows), 6)
        for row, case in zip(rows, large_cases(), strict=True):
            self.assertGreater(row["input_bytes"], MAX_EXTENT)
            self.assertEqual(row["input_sha256"], hashlib.sha256(case["text"].encode()).hexdigest())
            if case["maximum"] == MAX64:
                self.assertGreater(row["output_bytes"], MAX_EXTENT)
                self.assertEqual(row["output_sha256"], row["input_sha256"])

    def check_calls(self, native, cases):
        for start in range(0, len(cases), 64):
            batch = cases[start:start + 64]
            observations = native.call_many([("f0", (request, output, SCRATCH))
                                             for request, output, _, _ in batch], timeout=60)
            for actual, (request, output, status, prefix) in zip(observations, batch, strict=True):
                actual.require_returned()
                self.assertEqual((actual.value, tuple(actual.arguments)),
                                 (status, (request, prefix + output[len(prefix):], SCRATCH)))

    def test_complete_utf8_validation_and_new_frame_namespace(self):
        invalid = [bytes([byte]) for byte in range(0x80, 0x100)]
        invalid += [b"\xc0\x80", b"\xc1\xbf", b"\xe0\x80\x80", b"\xed\xa0\x80",
                    b"\xed\xbf\xbf", b"\xf0\x80\x80\x80", b"\xf4\x90\x80\x80",
                    b"\xf5\x80\x80\x80", b"\xc2x", b"\xe1\x80x", b"\xf1\x80\x80x"]
        for text in ("é", "链", "🙂", "\U0010ffff"):
            raw = text.encode()
            invalid.extend(raw[:size] for size in range(1, len(raw)))
        ordinary = frame(b"ordinary", 0)
        requests = [ordinary[:size] for size in range(16)]
        requests += [b"WET00001" + ordinary[8:], b"INVALID!" + ordinary[8:]]
        requests += [frame(prefix + bad + suffix, maximum)
                     for bad in invalid
                     for prefix, suffix, maximum in ((b"", b"", MAX64), (b"head", b"tail", 0))]
        cases = [(request, b"\xa5" * capacity, 100, b"")
                 for request in requests for capacity in (0, 64)]
        for backend, native in self.modules.items():
            with self.subTest(backend=backend):
                self.check_calls(native, cases)
                print(f"active truncation backend={backend} UTF8/frame refusals={len(cases)}", flush=True)

    def test_result_capacity_refusal_preserves_every_buffer(self):
        raw = "A\0中".encode()
        expected = "A\0…(truncated, 3 chars total)".encode()
        rendered = struct.pack("<Q", len(expected)) + expected
        request = frame(raw, 2)
        cases = [(request, b"\xa5" * capacity, 102, b"") for capacity in range(len(rendered))]
        cases += [(request, b"\xa5" * capacity, 0, rendered)
                  for capacity in (len(rendered), len(rendered) + 17)]
        cases += [(frame(b"", 0), b"\xa5" * capacity, 102, b"") for capacity in range(8)]
        cases.append((frame(b"", MAX64), b"\xa5" * 25, 0, bytes(8)))
        for backend, native in self.modules.items():
            with self.subTest(backend=backend):
                self.check_calls(native, cases)
        if "selfhost" in self.modules:
            long_text = b"x" * (MAX_EXTENT + 257)
            self.check_calls(self.modules["selfhost"], [
                (frame(long_text, MAX64), b"\xa5" * 8, 102, b""),
                (frame(long_text + b"\xf0\x9f", 0), b"", 100, b""),
                (frame(long_text + b"\xff", MAX64), b"\xa5" * 64, 100, b""),
            ])


if __name__ == "__main__":
    unittest.main()
