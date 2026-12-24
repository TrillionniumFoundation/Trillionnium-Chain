"""Complete model-output classification against unchanged real Worker Rust."""
import hashlib
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import MAX_EXTENT, NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/model_output_verify.hepta"
WORKER = ROOT / "trillionnium/crates/trnm-worker-agent/src"
ADAPTER = ROOT / "hia/tests/rust_worker_model_output_reference.rs"
WIDE = (1 << 64) - 1
OUTPUT = bytes([0xA5]) * 17
TAIL = bytes([0x7D]) * 19
ORIGINALS = (
    ("main.rs", b"fn is_invisible_filler(",
     "1064a78befdcc1194eb7ee6bedb593f46329f120fee1b91e96e8c9d1a4bf799c"),
    ("main.rs", b"fn verify_model_output(",
     "1d3802a754b91db24d6d654b16680730b30c3fcef1edc4e7e5d9378c7c3bc8fa"),
    ("tests.rs", b"fn verify_model_output_enforces_trimmed_empty_and_char_limit_boundaries(",
     "aa3c0e3426d35c539112da5cb1f74a2968f8ae4b322be32796d666b1611dab34"),
)


def original_block(filename, signature, wanted):
    source = (WORKER / filename).read_bytes()
    blocks = re.findall(rb"^" + re.escape(signature) + rb".*?^\}\n",
                        source, re.MULTILINE | re.DOTALL)
    if len(blocks) != 1 or hashlib.sha256(blocks[0]).hexdigest() != wanted:
        raise ValueError("Original Worker declaration identity changed: " + signature.decode())
    return blocks[0]


def compile_original(directory):
    rustc = os.environ.get("RUSTC", "rustc")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.run([rustc, "--version"], check=True, capture_output=True,
                             text=True, timeout=15).stdout.split()
    if version[:2] != ["rustc", pin]:
        raise ValueError("Original model-output oracle requires the pinned Rust compiler")
    blocks = [original_block(*row) for row in ORIGINALS]
    source = directory / "oracle.rs"
    source.write_bytes(blocks[0] + blocks[1] + ADAPTER.read_bytes()
                       + b"\n#[test]\n" + blocks[2])
    flags = [rustc, "--edition=2021", "-Dwarnings", "-C", "opt-level=0",
             "-C", "debuginfo=2", "-C", "debug-assertions=yes", "-C", "overflow-checks=yes"]
    binary = directory / "oracle"
    original_tests = directory / "original-tests"
    for args in ([*flags, str(source), "-o", str(binary)],
                 [*flags, "--test", str(source), "-o", str(original_tests)]):
        subprocess.run(args, check=True, capture_output=True, timeout=30)
    return binary, original_tests


def config(maximum):
    return struct.pack("<Q", maximum) + TAIL


def reference(binary, cases):
    wire = b"".join(struct.pack("<QQ", len(raw), maximum) + raw for raw, maximum in cases)
    result = subprocess.run([str(binary)], input=wire, check=True, capture_output=True, timeout=30)
    if result.stderr or len(result.stdout) != len(cases):
        raise AssertionError("Original oracle returned an incomplete observation")
    return result.stdout


class WorkerModelOutputVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="trnm-worker-model-output-")
        cls.addClassCleanup(temporary.cleanup)
        cls.oracle, cls.original_tests = compile_original(Path(temporary.name))
        cls.modules = []
        for backend in ("selfhost", "direct"):
            native = NativeModule(SOURCE, backend=backend, byte_exports=("f0",),
                                  max_input_extent=2 * MAX_EXTENT if backend == "selfhost" else MAX_EXTENT)
            cls.addClassCleanup(native.close)
            cls.modules.append((backend, native))

    def compare(self, cases):
        expected = reference(self.oracle, cases)
        for backend, native in self.modules:
            # The stock Direct emitter additionally exports scalar-signature
            # helpers. Only the selected Selfhost product entry is f0-only.
            exports = {"f0"} if backend == "selfhost" else {"f0", "mo_ignored", "or_space"}
            self.assertEqual(native.exports, frozenset(exports))
            for begin in range(0, len(cases), 96):
                selected = cases[begin:begin + 96]
                calls = native.call_many([("f0", (raw, OUTPUT, config(maximum)))
                                          for raw, maximum in selected], timeout=60)
                for offset, (call, (raw, maximum)) in enumerate(zip(calls, selected, strict=True), begin):
                    call.require_returned()
                    original = expected[offset]
                    code = 1 if original == 255 else 0
                    out = OUTPUT if original == 255 else bytes([original]) + OUTPUT[1:]
                    self.assertEqual((call.value, tuple(call.arguments)),
                                     (code, (raw, out, config(maximum))),
                                     (backend, offset, raw[:80], maximum))
        return expected

    def test_complete_unchanged_original_regression(self):
        name = "verify_model_output_enforces_trimmed_empty_and_char_limit_boundaries"
        ran = subprocess.run([str(self.original_tests), "--exact", name, "--nocapture"],
                             check=True, capture_output=True, text=True, timeout=30)
        self.assertIn("1 passed; 0 failed; 0 ignored", ran.stdout)
        self.assertEqual(ran.stderr, "")

    def test_exact_original_unicode_trim_and_full_width_limits(self):
        named = [("", 0, 1), (" \n\t", WIDE, 1), ("ok", 2, 0), ("ok", 1, 2),
                 ("\u200b", 0, 1), ("\x00", 0, 1), ("\x00 ok\x00", 2, 2),
                 ("\x00 ok\x00", 3, 0), (" \u200b ok ", 2, 2),
                 (" \u200b ok ", 3, 0), ("ok \u200b ", 2, 2),
                 ("ok \u200b ", 3, 0), ("\t\u0085a\u3000\n", 1, 0),
                 ("👩\u200d💻", 2, 0), ("👩\u200d💻", 1, 2),
                 ("\u2065", 0, 2), ("\u2065", 1, 0), ("\u202e", 1, 0),
                 ("a b", 2, 2), ("a\tb", 2, 0), ("a\u00a0b", 2, 2),
                 ("\U0010ffff", 1, 0), ("a", WIDE, 0), ("a", 1 << 63, 0)]
        cases = [(value.encode(), maximum) for value, maximum, _ in named]
        centers = (0x85, 0xA0, 0xAD, 0x34F, 0x61C, 0x1680, 0x180E, 0x2000,
                   0x200A, 0x200B, 0x200F, 0x2028, 0x2029, 0x202F, 0x205F,
                   0x2060, 0x2064, 0x2066, 0x2069, 0x3000, 0xFE0E, 0xFE0F, 0xFEFF,
                   0x7FF, 0x800, 0xD7FF, 0xE000, 0xFFFF, 0x10000, 0x10FFFF)
        points = set(range(256))
        for center in centers:
            points.update(point for point in range(center - 2, center + 3)
                          if 0 <= point <= 0x10FFFF and not 0xD800 <= point <= 0xDFFF)
        for point in sorted(points):
            ch = chr(point)
            cases.extend((text.encode(), maximum) for text, maximum in
                         ((ch, 0), (ch, 1), (ch + "a" + ch, 1),
                          ("a" + ch + "b", 2), (" " + ch + " a " + ch + " ", 3)))
        rng = random.Random(0x4D4F5631)
        alphabet = [chr(point) for point in sorted(points)]
        alphabet.extend(("x", "y", "链", "😀"))
        for _ in range(384):
            raw = "".join(rng.choices(alphabet, k=rng.randrange(40))).encode()
            maximum = rng.choice((0, 1, 2, 3, 5, 39, (1 << 32) - 1, 1 << 32, 1 << 63, WIDE))
            cases.append((raw, maximum))
        observed = self.compare(cases)
        self.assertEqual(observed[:len(named)], bytes(row[2] for row in named))
        print(f"model output original cases={len(cases)}, native calls={2 * len(cases)}", flush=True)

    def test_invalid_utf8_is_private_refusal_after_complete_validation(self):
        invalid = [bytes([byte]) for byte in range(0x80, 0x100)]
        invalid += [b"\xc0\x80", b"\xc1\xbf", b"\xe0\x80\x80", b"\xe0\x9f\xbf",
                    b"\xed\xa0\x80", b"\xed\xbf\xbf", b"\xf0\x80\x80\x80",
                    b"\xf0\x8f\xbf\xbf", b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80",
                    b"\xfe", b"\xff", b"\xc2\x7f", b"\xe1\x80A", b"\xf1\x80\x80A"]
        for raw in ("é", "链", "😀", "\U0010ffff"):
            encoded = raw.encode()
            invalid.extend(encoded[:length] for length in range(1, len(encoded)))
        cases = [(prefix + raw + suffix, maximum)
                 for raw in invalid
                 for prefix, suffix, maximum in ((b"", b"", WIDE), (b"visible", b"", 0),
                                                 (b" \t", b"visible", 1), (b"a", b"z", WIDE))]
        self.assertEqual(self.compare(cases), bytes([255]) * len(cases))
        print(f"model output UTF-8 refusal cases={len(cases)}, native calls={2 * len(cases)}", flush=True)

    def test_atomic_result_capacity_config_and_error_precedence(self):
        cases = [(raw, OUTPUT, config(2)[:length], 1, OUTPUT)
                 for raw in (b"ok", b"", b"\xff") for length in range(8)]
        cases += [(raw, b"", config(0), code, b"")
                  for raw, code in ((b"ok", 2), (b"", 2), (b"\xff", 1), (b"ok\xe2", 1))]
        cases += [(b"ok", b"\xa5", config(2), 0, b"\0"),
                  (b"", b"\xa5", config(0), 0, b"\1"),
                  (b"ok", b"\xa5", config(0), 0, b"\2"),
                  (b"ok", OUTPUT, struct.pack("<Q", WIDE), 0, b"\0" + OUTPUT[1:])]
        for backend, native in self.modules:
            calls = native.call_many([("f0", (raw, out, scratch))
                                      for raw, out, scratch, _, _ in cases])
            for call, (raw, _, scratch, code, wanted) in zip(calls, cases, strict=True):
                call.require_returned()
                self.assertEqual((call.value, tuple(call.arguments)),
                                 (code, (raw, wanted, scratch)), backend)

    def test_selfhost_input_above_direct_wrapper_extent(self):
        # Only this stock Selfhost entry admits a wider read-only fixture span.
        # Neither the Direct wrapper nor any mutable span limit is changed.
        backend, native = next(row for row in self.modules if row[0] == "selfhost")
        long_ascii = b"a" * (MAX_EXTENT + 257)
        multibyte = "链".encode() * (MAX_EXTENT // 3 + 19)
        cases = [(long_ascii, len(long_ascii)), (long_ascii, len(long_ascii) - 1),
                 (multibyte, len(multibyte) // 3), (long_ascii + b"\xf0\x9f", 0)]
        expected = reference(self.oracle, cases)
        self.assertEqual(expected, bytes((0, 2, 0, 255)))
        for (raw, maximum), verdict in zip(cases, expected, strict=True):
            call = native.call("f0", (raw, OUTPUT, config(maximum)), timeout=60).require_returned()
            code = 1 if verdict == 255 else 0
            out = OUTPUT if verdict == 255 else bytes([verdict]) + OUTPUT[1:]
            self.assertEqual((call.value, tuple(call.arguments)),
                             (code, (raw, out, config(maximum))), (backend, len(raw), maximum))
        print(f"model output Selfhost large-input bytes={[len(raw) for raw, _ in cases]}", flush=True)


if __name__ == "__main__":
    unittest.main()
