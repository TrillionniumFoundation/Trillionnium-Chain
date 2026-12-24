"""Bounded current exact fixed-four scalar fast-path differential; both native backends."""
from pathlib import Path
import hashlib
import os
import random
import struct
import subprocess
import tempfile
import unittest
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/bench/format_fixed.hepta"
SOURCE_SHA = "e02f1ec0b328c6c9f38154f405d51e524f8312df3fc66bcd0f26904daa3dbd99"
RUST_REFERENCE = 'use std::io::{self,BufRead};\nfn main(){for line in io::stdin().lock().lines(){let bits:u64=line.unwrap().parse().unwrap();println!("{:.4}",f64::from_bits(bits));}}\n'
MAGIC = 3544385890603779650

def cases():
    rng = random.Random(20261224)
    bits = set()
    for exponent in range(1012, 1071):
        for fraction in [0, 1, (1 << 52) - 1, 1 << 51, *[rng.randrange(1 << 52) for _ in range(12)]]:
            for sign in (0, 1):
                bits.add((sign << 63) | (exponent << 52) | fraction)
    for exponent in (0, 1, 1006, 1007, 1008, 1009, 1010, 1011, 1071, 1072, 1074, 1075, 2046):
        for fraction in (0, 1, (1 << 52) - 1, 1 << 51):
            for sign in (0, 1):
                bits.add((sign << 63) | (exponent << 52) | fraction)
    for value in (0.0625, 0.1875, 0.3125, 0.4375, 0.5625, 0.6875, 0.8125, 0.9375,
                  1.0625, 1.1875, 65536.0625, -0.0625, -0.1875, -1.0625):
        word = struct.unpack("<Q", struct.pack("<d", value))[0]
        bits.update((word - 1, word, word + 1))
    return sorted(bits)

def args(data, output=336, work=4621):
    return "f0", [data, bytes([0xA5]) * output, bytes([0xD3]) * work]

class FixedFourScalarCurrent(unittest.TestCase):
    def test_actual_rust_formatter_both_native_backends_and_refusals(self):
        self.assertEqual(hashlib.sha256(SOURCE.read_bytes()).hexdigest(), SOURCE_SHA)
        bits = cases()
        self.assertEqual(len(bits), 2026)
        with tempfile.TemporaryDirectory(prefix="bench-fixed4-scalar-current-") as path:
            directory = Path(path)
            source = directory / "reference.rs"
            source.write_text(RUST_REFERENCE)
            binary = directory / "reference"
            subprocess.run([os.environ.get("RUSTC", "rustc"), "--edition=2021", "-D", "warnings",
                            str(source), "-o", str(binary)], check=True, capture_output=True)
            actual = subprocess.run([str(binary)], input=("\n".join(map(str, bits)) + "\n").encode(),
                                    check=True, capture_output=True).stdout.splitlines()
        self.assertEqual(len(actual), len(bits))
        requests = [args(struct.pack("<QQ", MAGIC, word)) for word in bits]
        controls = [args(b""), args(struct.pack("<QQ", 0, 0)),
                    args(struct.pack("<QQ", MAGIC, 0x7ff0000000000000)),
                    args(struct.pack("<QQ", MAGIC, 0), output=322),
                    args(struct.pack("<QQ", MAGIC, 0), work=4607)]
        digests = {}
        for backend in ("direct", "selfhost"):
            module = NativeModule(SOURCE, byte_exports=("f0",), backend=backend)
            self.addCleanup(module.close)
            digest = hashlib.sha256()
            for start in range(0, len(requests), 16):
                chunk = requests[start:start + 16]
                for i, (sent, answer) in enumerate(zip(chunk, module.call_many(chunk, timeout=60))):
                    answer.require_returned()
                    self.assertEqual(answer.value, 0)
                    self.assertEqual(answer.arguments[0], sent[1][0])
                    output = answer.arguments[1]
                    length = struct.unpack("<Q", output[:8])[0]
                    self.assertEqual(output[8:8 + length], actual[start + i])
                    self.assertEqual(output[8 + length:], sent[1][1][8 + length:])
                    self.assertEqual(answer.arguments[2][-13:], sent[1][2][-13:])
                    digest.update(struct.pack("<Q", bits[start + i]) + output[8:8 + length] + b"\n")
            for sent, answer, status in zip(controls, module.call_many(controls, timeout=60), (1, 2, 3, 100, 100)):
                answer.require_returned()
                self.assertEqual(answer.value, status)
                self.assertEqual(answer.arguments[1:], sent[1][1:])
            digests[backend] = digest.hexdigest()
        self.assertEqual(digests["direct"], digests["selfhost"])
        self.assertEqual(digests["direct"], "98d675498391f0bbe051a34b135ad53744d3b0497bd8b5e6a4d97838807ea929")

if __name__ == "__main__":
    unittest.main()
