"""Exact terminal cleanup against the genuine complete current Worker."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import random
import struct
import tempfile
import unittest

from hia.tests.native_support import MAX_EXTENT, NativeModule
from hia.tests.worker_terminal_control_original import observe_current_worker

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/adapter_terminal_strip.hepta"
SCRATCH = b"\x7d" * 19


def scalar_chunks():
    text = []
    count = 0
    for point in range(0x110000):
        if 0xd800 <= point <= 0xdfff:
            continue
        text.append(chr(point))
        count += 1
        if len(text) == 32768:
            yield "".join(text)
            text = []
    if text:
        yield "".join(text)
    if count != 0x110000 - 0x800:
        raise AssertionError("The complete Unicode scalar fixture differs")


def common_cases():
    cases = [{"text": text} for text in (
        "", "plain\n\r\t", "\0\x07\x1f\x7f\u0080\u009f", "中é😀e\u0301\u200d\ufeff",
        "\x1b", "\x1b[", "\x1b]unfinished", "\x1bPunfinished\x07",
    )]
    prefixes = ("", "\x1b", "\x1b[", "\x1b]title", "\x1b]title\x1b",
                "\x1bPtitle", "\x1bPtitle\x1b", "\x1b^title", "\x1b_title")
    points = [*range(256), 0x61c, 0x200b, 0x4e2d, 0x1f600, 0x10ffff]
    cases += [{"text": "head" + prefix + chr(point) + "tail"}
              for prefix in prefixes for point in points]
    cases += [{"text": chunk} for chunk in scalar_chunks()]
    rng = random.Random(0x41545331)
    tokens = ["plain", "链", "😀", "\x1b", "[", "]", "P", "^", "_", "\\",
              "\x07", "\0", "\r", "\n", "\t", "@", "~", "\x7f", "\u0080", "\u009f"]
    cases += [{"text": "".join(rng.choices(tokens, k=rng.randrange(160)))} for _ in range(320)]
    for width in (65535, 65536, 65537, 100000, 999999, 1000000):
        cases.append({"text": "x" * width})
        cases.append({"text": "\x1b]" + "x" * width})
    return cases


def large_cases():
    return [{"text": text} for text in (
        "é中😀" * 200000,
        "prefix\x1b]" + "title" * 220000,
        "before\x1b[31m" + "A" * (MAX_EXTENT + 257) + "\x1b[0m",
        "".join(scalar_chunks()),
    )]


class WorkerActiveTerminalControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        choice = os.environ.get("TRNM_HIA_TERMINAL_BACKEND", "both")
        if choice not in ("direct", "selfhost", "both"):
            raise AssertionError("Unknown terminal-cleanup backend selection")
        target = os.environ.get("TRNM_HIA_TERMINAL_EVIDENCE")
        if target:
            cls.evidence = Path(target).absolute()
            cls.evidence.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="trnm-active-terminal-evidence-")
            cls.addClassCleanup(temporary.cleanup)
            cls.evidence = Path(temporary.name)
        cls.common = common_cases()
        cls.modules, cls.observed = {}, {}
        for backend in (("direct", "selfhost") if choice == "both" else (choice,)):
            native = NativeModule(SOURCE, backend=backend, byte_exports=("f0",),
                                  max_input_extent=8 * MAX_EXTENT if backend == "selfhost" else MAX_EXTENT)
            cls.addClassCleanup(native.close)
            cls.modules[backend] = native
            cases = cls.common + (large_cases() if backend == "selfhost" else [])
            cls.observed[backend] = observe_current_worker(cases, native, cls.evidence / backend)

    def test_actual_worker_unicode_and_control_states_match_exactly(self):
        for backend, result in self.observed.items():
            with self.subTest(backend=backend):
                observation = result["observation"]
                count = len(self.common) + (len(large_cases()) if backend == "selfhost" else 0)
                self.assertEqual(result["status"], "PASS")
                self.assertTrue(result["source_unchanged"])
                self.assertTrue(result["complete_original_workspace"])
                self.assertFalse(result["native_fallback_used"])
                self.assertEqual(len(result["retained_regressions"]), 7)
                self.assertTrue(observation["all_exact_bytes_equal"])
                self.assertEqual(observation["native_calls"], count)
                self.assertEqual(observation["original_calls"], count)
                self.assertEqual(len(observation["cases"]), count)
                self.assertEqual(result["native_artifact_sha256"], self.modules[backend].artifact_sha256)
                self.assertEqual(self.modules[backend].receipt["claims"]["self_hosted"], backend == "selfhost")
                print(f"active terminal backend={backend} exact_current_worker_cases={count}", flush=True)
        if set(self.observed) == {"direct", "selfhost"}:
            direct = self.observed["direct"]["observation"]["cases"]
            selfhost = self.observed["selfhost"]["observation"]["cases"]
            self.assertEqual(direct, selfhost[:len(self.common)])

    def test_selfhost_large_complete_borrowed_spans(self):
        if "selfhost" not in self.observed:
            self.skipTest("The stock Direct test wrapper retains its separate one-MiB fixture extent")
        rows = self.observed["selfhost"]["observation"]["cases"][len(self.common):]
        self.assertEqual(len(rows), 4)
        for row, case in zip(rows, large_cases(), strict=True):
            self.assertGreater(row["input_bytes"], MAX_EXTENT)
            self.assertEqual(row["input_sha256"], hashlib.sha256(case["text"].encode()).hexdigest())
        self.assertGreater(rows[0]["output_bytes"], MAX_EXTENT)
        self.assertGreater(rows[2]["output_bytes"], MAX_EXTENT)
        self.assertGreater(rows[3]["output_bytes"], 4 * MAX_EXTENT)

    def check_calls(self, native, cases):
        for start in range(0, len(cases), 64):
            batch = cases[start:start + 64]
            observations = native.call_many([("f0", (request, output, SCRATCH))
                                             for request, output, _, _ in batch], timeout=60)
            for actual, (request, output, status, prefix) in zip(observations, batch, strict=True):
                actual.require_returned()
                self.assertEqual((actual.value, tuple(actual.arguments)),
                                 (status, (request, prefix + output[len(prefix):], SCRATCH)))

    def test_complete_utf8_refusal_precedes_capacity_and_ignored_sequences(self):
        invalid = [bytes([byte]) for byte in range(0x80, 0x100)]
        invalid += [b"\xc0\x80", b"\xc1\xbf", b"\xe0\x80\x80", b"\xed\xa0\x80",
                    b"\xed\xbf\xbf", b"\xf0\x80\x80\x80", b"\xf4\x90\x80\x80",
                    b"\xf5\x80\x80\x80", b"\xc2x", b"\xe1\x80x", b"\xf1\x80\x80x"]
        for text in ("é", "链", "😀", "\U0010ffff"):
            raw = text.encode()
            invalid.extend(raw[:size] for size in range(1, len(raw)))
        requests = [prefix + bad for bad in invalid
                    for prefix in (b"", b"ordinary", b"\x1b]ignored", b"\x1bPignored")]
        cases = [(request, b"\xa5" * width, 100, b"") for request in requests for width in (0, 64)]
        for backend, native in self.modules.items():
            with self.subTest(backend=backend):
                self.check_calls(native, cases)
                print(f"active terminal backend={backend} complete_UTF8_refusals={len(cases)}", flush=True)

    def test_exact_capacity_and_all_untouched_bytes(self):
        fixtures = [
            (b"", b""),
            ("A\x1b[31mB\x1b[0m\u0085C\t".encode(), b"ABC\t"),
            ("\x1béZ".encode(), b"Z"),
            (b"before\x1b]title\x1b\\after", b"beforeafter"),
            (b"before\x1bPtitle\x07still\x1b\\after", b"beforeafter"),
            (b"before\x1b]unfinished", b"before"),
        ]
        cases = []
        for request, text in fixtures:
            expected = struct.pack("<Q", len(text)) + text
            cases += [(request, b"\xa5" * width, 102, b"") for width in range(len(expected))]
            cases += [(request, b"\xa5" * width, 0, expected)
                      for width in (len(expected), len(expected) + 17)]
        for backend, native in self.modules.items():
            with self.subTest(backend=backend):
                self.check_calls(native, cases)
        if "selfhost" in self.modules:
            large = b"x" * (MAX_EXTENT + 257)
            self.check_calls(self.modules["selfhost"], [
                (large, b"\xa5" * 8, 102, b""),
                (b"\x1b]" + large + b"\xff", b"", 100, b""),
            ])


if __name__ == "__main__":
    unittest.main()
