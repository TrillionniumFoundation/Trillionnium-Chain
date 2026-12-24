"""Execute the private native consumer and the original private Rust method."""
import hashlib
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.platform.build import sealed_executable
from hia.platform.integer_linear_checked.build import build
from hia.tests.test_integer_linear_verify import adapter, frame

ROOT = Path(__file__).resolve().parents[2]


def pair(left, right):
    return b"ILPAIR1\0" + struct.pack("<II", len(left), len(right)) + left + right


class IntegerLinearChecked(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-ilc-")))
        path, cls.proof = build(cls.work / "native")
        cls.image = path.read_bytes()
        cls.elf = sealed_executable(cls.image, "trnm-integer-linear-checked")
        cls.addClassCleanup(os.close, cls.elf)
        pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
        version = subprocess.run(["rustc", "--version"], check=True, capture_output=True,
                                 text=True, timeout=10).stdout.split()
        if version[:2] != ["rustc", pin]:
            raise ValueError("Use the pinned original Rust toolchain")
        target = cls.work / "cargo-target"
        subprocess.run(["cargo", "build", "--locked", "--manifest-path", str(ROOT / "trillionnium/Cargo.toml"),
                        "-p", "trnm-verification-profiles", "--target-dir", str(target)],
                       check=True, timeout=180)
        cls.original = cls.work / "original-checked"
        subprocess.run(["rustc", "--edition=2024", "-Dwarnings", "-Cstrip=symbols",
                        str(Path(__file__).with_name("rust_integer_linear_checked_reference.rs")),
                        "--extern", f"trnm_verification_profiles={target / 'debug/libtrnm_verification_profiles.rlib'}",
                        "-L", f"dependency={target / 'debug/deps'}", "-o", str(cls.original)],
                       check=True, timeout=30)

    def invoke(self, raw):
        return subprocess.run([f"/proc/self/fd/{self.elf}"], input=raw,
                              capture_output=True, env={"PATH": ""}, pass_fds=(self.elf,), timeout=4)

    def check(self, raw, expected=None):
        native = self.invoke(raw)
        original = subprocess.run([self.original], input=raw, capture_output=True, timeout=4)
        self.assertEqual((native.returncode, native.stdout, native.stderr),
                         (original.returncode, original.stdout, original.stderr))
        if expected is not None:
            self.assertEqual(native.returncode, 0)
            self.assertEqual(native.stdout[:8], b"ILPC1\0\0\0")
            self.assertEqual(struct.unpack("<IIQQ", native.stdout[8:]), expected)
        return native

    def test_same_declared_update_uses_complete_coordinates_and_context(self):
        rng = random.Random(0x494c50414952)
        for rank in range(1, 9):
            a = [[rng.randrange(-24, 25) for _ in range(257)] for _ in range(rank)]
            b = [[rng.randrange(-12, 13) for _ in range(rank)] for _ in range(3)]
            parent = rng.randbytes(32)
            for slot in range(3):
                left = frame(adapter(a, b, parent, slot), parent=parent, slot=slot)
                self.check(pair(left, left), (0, 0, 1, 2))
        a = [[0]*257]
        b = [[1], [0], [1]]
        left = frame(adapter(a, b))
        changed = [[0]*256+[1]]
        right = frame(adapter(changed, b))
        self.check(pair(left, right), (0, 0, 0, 2))
        other = bytes([1])*32
        self.check(pair(left, frame(adapter(a, b, other), parent=other)), (0, 0, 0, 2))
        self.check(pair(left, frame(adapter(a, b, slot=1), slot=1)), (0, 0, 0, 2))

    def test_different_factors_and_rank_are_compared_by_actual_ba(self):
        a = [[n-128 for n in range(257)]]
        b = [[2], [0], [-2]]
        left = frame(adapter(a, b))
        right = frame(adapter([a[0], a[0]], [[1, 1], [0, 0], [-1, -1]]))
        self.check(pair(left, right), (0, 0, 1, 2))
        canceled = frame(adapter([[32767]*257 for _ in range(8)], [[32767]*4+[-32767]*4]*3))
        zero = frame(adapter([[0]*257], [[1], [1], [1]]))
        self.check(pair(canceled, zero), (0, 0, 1, 2))

    def test_failed_raw_verification_never_becomes_a_checked_value(self):
        raw = adapter([[1]*257], [[1], [0], [-1]])
        valid = frame(raw)
        invalid = [frame(raw, budget=0), frame(raw, family=bytes(32)),
                   frame(raw.replace(b"[[1,", b"[[32768,", 1)), frame(raw+b" "),
                   frame(raw, parent=bytes([5])*32), b"ILV1OUT\0"+bytes(9000)]
        expected_codes = [12, 4, 8, 2, 3, 100]
        for bad, status in zip(invalid, expected_codes, strict=True):
            self.check(pair(bad, valid), (status, 0xffffffff, 2, 0))
            self.check(pair(valid, bad), (0, status, 2, 1))
            self.check(pair(bad, bad), (status, 0xffffffff, 2, 0))

    def test_restarts_and_raw_edits_cannot_reuse_previous_success(self):
        raw = adapter([[0]*257], [[1], [1], [1]])
        valid = frame(raw)
        bad = frame(raw.replace(b'"schema":', b'"schema" :', 1))
        for _ in range(4):
            self.check(pair(valid, valid), (0, 0, 1, 2))
            self.check(pair(valid, bad), (0, 2, 2, 1))
        self.assertFalse(self.proof["runtime_host_language"])
        self.assertFalse(self.proof["caller_checked_values_accepted"])
        self.assertEqual(self.proof["backend"], "selfhost-only")
        self.assertEqual(self.proof["elf"]["load_flags"], "RX")
        self.assertIsNone(self.proof["elf"]["interpreter"])
        for relative in ("platform/integer_linear_checked/build.py", "platform/build.py",
                         "tests/native_support.py", "tools/toolchain.py", "toolchain.lock.json",
                         "qualification/compiler-binding.json"):
            self.assertEqual(self.proof["source_inputs"][relative],
                             hashlib.sha256((ROOT / "hia" / relative).read_bytes()).hexdigest())

    def test_transport_refusals_are_not_semantic_success(self):
        valid = frame(adapter([[0]*257], [[1], [0], [1]]))
        raw = pair(valid, valid)
        for cut in (0, 1, 7, 8, 15, 16, len(raw)-1):
            result = self.check(raw[:cut])
            self.assertEqual((result.returncode, result.stdout), (64, b""))
        for corrupted in (raw+b"x", b"J"+raw[1:], b"ILPAIR1\0"+struct.pack("<II",32857,0),
                          raw[:8]+struct.pack("<II",0xffffffff,0xffffffff)):
            result = self.check(corrupted)
            self.assertEqual((result.returncode, result.stdout), (64, b""))
        result = self.invoke(b"x" * 65729)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (64, b"", b""))
        # Maximum admitted transport size still goes through actual semantic validation.
        self.check(pair(b"x"*32856, b"x"*32856), (100, 0xffffffff, 2, 0))

    def test_fragmented_stream_and_argument_refusal(self):
        valid = frame(adapter([[0]*257], [[1], [0], [1]]))
        raw = pair(valid, valid)
        process = subprocess.Popen([f"/proc/self/fd/{self.elf}"], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={"PATH": ""},
                                   pass_fds=(self.elf,))
        try:
            for at in range(0, len(raw), 17):
                process.stdin.write(raw[at:at+17])
                process.stdin.flush()
            process.stdin.close()
            process.stdin = None
            stdout, stderr = process.communicate(timeout=4)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=3)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(stderr, b"")
        self.assertEqual(stdout, b"ILPC1\0\0\0"+struct.pack("<IIQQ",0,0,1,2))
        refused = subprocess.run([f"/proc/self/fd/{self.elf}", "--accept-claimed-values"], input=raw,
                                 capture_output=True, env={"PATH": ""}, pass_fds=(self.elf,), timeout=4)
        self.assertEqual((refused.returncode, refused.stdout, refused.stderr), (64, b"", b""))


if __name__ == "__main__":
    unittest.main()
