"""Exact fixed tile ABI, compared with the pinned Rust dot8 body and scalar arithmetic."""
from hashlib import sha256
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/work/transcript_tile.hepta"
LIMB = ROOT / "trillionnium/crates/trnm-crypto-primitives/src/pon_work/maintenance_limb.rs"
LIMB_SHA = "4dcb3b9280005cd022cb99c30752525406463d963419608b1532a7092198891d"
Q = 4_294_967_291
TILE = struct.Struct("<64I")
INPUT = struct.Struct("<192I")
SCRATCH = bytes(range(19))
CANARY = bytes([0xa5]) * TILE.size


def scalar(frame):
    words = INPUT.unpack(frame)
    return TILE.pack(*((
        words[128 + i * 8 + j]
        + sum(words[i * 8 + k] * words[64 + j * 8 + k] for k in range(8))
    ) % Q for i in range(8) for j in range(8)))


def rust_dot8(frames):
    source = LIMB.read_bytes()
    if sha256(source).hexdigest() != LIMB_SHA:
        raise ValueError("Rust maintenance limb source identity differs")
    body, = re.findall(rb"(?ms)^pub\(super\) fn dot8\([^\n]*\n.*?^}\n", source)
    harness = b"""use std::io::{Read, Write};
const R:usize=8;
const Q:u128=4_294_967_291;
""" + body.removeprefix(b"pub(super) ") + b"""
fn main() {
    let mut raw=Vec::new();
    std::io::stdin().read_to_end(&mut raw).unwrap();
    assert_eq!(raw.len()%768,0);
    let mut out=std::io::stdout().lock();
    for row in raw.chunks_exact(768) {
        let words:Vec<_>=row.chunks_exact(4)
            .map(|w|u32::from_le_bytes(w.try_into().unwrap())).collect();
        assert!(words.iter().all(|&w|u128::from(w)<Q));
        for i in 0..8 { for j in 0..8 {
            let a=i*8; let b=64+j*8;
            let v=dot8(&words[a..a+8],&words[b..b+8],words[128+i*8+j]);
            out.write_all(&v.to_le_bytes()).unwrap();
        }}
    }
}
"""
    rustc = shutil.which("rustc")
    if rustc is None or not subprocess.check_output(
            [rustc, "--version"], timeout=15).startswith(b"rustc 1.95.0 "):
        raise ValueError("Pinned Rust 1.95.0 is required")
    with tempfile.TemporaryDirectory(prefix="w1-tile-rust-") as d:
        src, executable = Path(d) / "main.rs", Path(d) / "reference"
        src.write_bytes(harness)
        subprocess.run([rustc, "--edition=2021", src, "-o", executable], check=True, timeout=30)
        out = subprocess.run([executable], input=b"".join(frames), capture_output=True,
                             check=True, timeout=30).stdout
    if len(out) != len(frames) * TILE.size:
        raise ValueError("Rust oracle output extent differs")
    return [out[i:i + TILE.size] for i in range(0, len(out), TILE.size)]


def compare_native(native, rows):
    for start in range(0, len(rows), 64):
        batch = rows[start:start + 64]
        calls = [("f0", [frame, output, SCRATCH]) for frame, output, _, _ in batch]
        for got, (frame, output, status, expected) in zip(
                native.call_many(calls), batch, strict=True):
            if got.require_returned().value != status or got.arguments != [frame, expected, SCRATCH]:
                raise AssertionError(f"W1 tile result/refusal boundary differs at offset {start}")


class W1TranscriptTile(unittest.TestCase):
    def test_original_rust_and_bounded_refusals(self):
        rng = random.Random(0x57315431)
        frames = [INPUT.pack(*([word] * 192)) for word in (0, 1, 65535, 65536, Q - 2, Q - 1)]
        frames.append(INPUT.pack(*(i if i < 128 else (Q - 1 - i) for i in range(192))))
        frames += [INPUT.pack(*(rng.randrange(Q) for _ in range(192))) for _ in range(96)]
        expected = rust_dot8(frames)
        self.assertEqual(expected, list(map(scalar, frames)))
        rows = [(f, CANARY, 0, o) for f, o in zip(frames, expected, strict=True)]
        for n in (0, 1, 767, 769, 1024):
            rows += [(bytes(n), output, 100, output) for output in (CANARY, b"")]
        for n in (0, 1, 255, 257, 1024):
            output = bytes([0xa5]) * n
            rows.append((frames[-1], output, 102, output))
        for i in (0, 63, 64, 127, 128, 191):
            for word in range(Q, 1 << 32):
                words = list(INPUT.unpack(frames[-1]))
                words[i] = word
                f = INPUT.pack(*words)
                rows += [(f, CANARY, 103, CANARY), (f, b"", 102, b"")]
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                compare_native(native, rows)


if __name__ == "__main__":
    unittest.main()
