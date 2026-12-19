"""Native retry-option resolution against both original Worker integer resolvers."""
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_worker_audit_active_scope import active_block

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "trillionnium/crates/trnm-worker-agent/src/adapter_retry_policy.rs"
SOURCE = ROOT / "hia/src/worker_agent/adapter_retry_config.hepta"
OUTPUT = bytes.fromhex("a5" * 13)
SCRATCH = bytes.fromhex("7d" * 11)
NARROW = (1 << 32) - 1
WIDE = (1 << 64) - 1


def frame(width, cli, default, minimum, raw):
    return struct.pack("<BBQQQ", width, int(cli is not None), cli or 0, default, minimum) + raw


def original(directory):
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.run([rustc, "--version"], check=True, capture_output=True,
                             text=True, timeout=10).stdout.split()
    if version[:2] != ["rustc", pin]:
        raise ValueError("Original Worker oracle requires pinned rustc")
    policy = POLICY.read_bytes()
    names = (b"fn is_invisible_filler(", b"fn trim_config_numeric_value(",
             b"fn parse_u32_with_min(", b"fn parse_u64_with_min(",
             b"pub(crate) fn resolve_u32(", b"pub(crate) fn resolve_u64(")
    src = directory / "oracle.rs"
    src.write_bytes(b"".join(active_block(policy, name) for name in names) + br"""
use std::io::{self, Read, Write};
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut left = input.as_slice();
    let mut outputs = Vec::new();
    while !left.is_empty() {
        let length = u32::from_le_bytes(left[..4].try_into().unwrap()) as usize;
        let (p, next) = left[4..].split_at(length);
        let cv = u64::from_le_bytes(p[2..10].try_into().unwrap());
        let d = u64::from_le_bytes(p[10..18].try_into().unwrap());
        let m = u64::from_le_bytes(p[18..26].try_into().unwrap());
        let cli = (p[1] == 1).then_some(cv);
        let raw = std::str::from_utf8(&p[26..]).ok();
        let value = if p[0] == 4 {
            u64::from(resolve_u32(cli.map(|x| x.try_into().unwrap()), raw,
                                  d.try_into().unwrap(), m.try_into().unwrap()))
        } else {
            assert_eq!(p[0], 8);
            resolve_u64(cli, raw, d, m)
        };
        outputs.extend_from_slice(&value.to_le_bytes());
        left = next;
    }
    io::stdout().write_all(&outputs)
}
""")
    exe = directory / "oracle"
    subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(src), "-o", str(exe)],
                   check=True, capture_output=True, timeout=25)
    return exe


class WorkerAdapterRetryConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="trnm-worker-retry-config-")
        cls.addClassCleanup(temp.cleanup)
        cls.original = original(Path(temp.name))
        cls.modules = []
        for backend in ("selfhost", "direct"):
            native = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(native.close)
            cls.modules.append((backend, native))

    def test_original_resolvers_cli_env_and_default(self):
        vector = [frame(4, None, 11, 0, b"+4294967295"), frame(4, None, 11, 0, b"4294967296"),
                  frame(8, None, 11, 0, b"+18446744073709551615"),
                  frame(8, None, 11, 0, b"18446744073709551616"),
                  frame(8, 4, 11, 4, b"150"), frame(8, 3, 11, 4, b"150"),
                  frame(8, None, 2, 5, b"4"), frame(8, 0, 2, 0, b"4")]
        known = [NARROW, 11, WIDE, 11, 4, 150, 2, 0]
        edges = set(range(128)) | set(range(0x7e, 0xb0)) | set(range(0x1ffb, 0x2012))
        edges |= set(range(0x2025, 0x2031)) | set(range(0x205a, 0x206b))
        for center in (0x34f, 0x61c, 0x1680, 0x180e, 0x3000, 0xfe0e, 0xfe0f, 0xfeff):
            edges.update(range(center - 2, center + 3))
        for cp in sorted(edges):
            ch = chr(cp).encode()
            for raw in (ch + b"+42" + ch, b"4" + ch + b"2", ch + b"42", b"42" + ch):
                vector.append(frame(8, None, 11, 0, raw))
        tricky = (b"", b"+", b"-0", b"-1", b"++1", b"+ 1", b"1 +", b"+\0", b" 0x10 ",
                  b"1e3", b"1_00", b"2.5", b"--1", b"  +0000 ", " ２ ".encode(),
                  b"42\xe2", b"42\xe2\x80", b"42\xe2\x80A", b"\xc0\xa0" + b"42",
                  b"\xe0\x82\xa0" + b"42", b"42\xed\xa0\x80", b"42\xff",
                  b" " * 2048 + b"+" + b"0" * 2048 + b"15" + "　".encode(),
                  "⁠".encode() * 2048 + b"1")
        for width, limit in ((4, NARROW), (8, WIDE)):
            for raw in tricky:
                vector.extend((frame(width, None, 3, 0, raw), frame(width, 0, 3, 1, raw),
                               frame(width, limit, 3, 0, raw)))
        rng = random.Random(77198)
        pieces = [b"  ", b"\0", b"+", b"-", b"x", b"9", b"0", b"1", " ⁠".encode(), b"\xff"]
        for i in range(512):
            size, cap = (4, NARROW) if i % 2 else (8, WIDE)
            choice = rng.choice([None, 0, 1, cap, rng.randint(0, cap)])
            low = rng.choice([0, 1, cap, rng.randint(0, cap)])
            default = rng.randint(0, cap)
            raw = b"".join(rng.choices(pieces, k=rng.randrange(7))) if i % 3 else str(rng.randint(0, cap)).encode()
            vector.append(frame(size, choice, default, low, raw))
        payload = b"".join(struct.pack("<I", len(packet)) + packet for packet in vector)
        want = subprocess.run([str(self.original)], input=payload, check=True, capture_output=True,
                              timeout=15).stdout
        self.assertEqual(len(want), 8 * len(vector))
        self.assertEqual(list(struct.unpack("<8Q", want[:64])), known)
        for backend, native in self.modules:
            with self.subTest(backend=backend):
                self.assertEqual(native.exports, frozenset({"f0"}))
                for start in range(0, len(vector), 100):
                    subset = vector[start:start + 100]
                    actual = native.call_many([("f0", (f, OUTPUT, SCRATCH)) for f in subset])
                    for index, (call, f) in enumerate(zip(actual, subset, strict=True), start):
                        call.require_returned()
                        expected = want[index * 8:(index + 1) * 8]
                        self.assertEqual((call.value, tuple(call.arguments)),
                                         (0, (f, expected + OUTPUT[8:], SCRATCH)), f[:90])

    def test_atomic_invalid_frame_or_output_capacity(self):
        valid = frame(4, 2, 0, 1, b"15")
        cases = [(valid[:i], OUTPUT, 1) for i in range(26)]
        cases += [(valid, OUTPUT[:i], 2) for i in range(8)]
        cases += [(b"\x03" + valid[1:], OUTPUT, 1), (valid[:1] + b"\x02" + valid[2:], OUTPUT, 1),
                  (valid[:1] + b"\x00" + valid[2:], OUTPUT, 1),
                  (frame(4, None, NARROW + 1, 0, b"42"), b"", 1),
                  (frame(4, None, 3, NARROW + 1, b"42"), OUTPUT, 1),
                  (frame(4, NARROW + 1, 3, 0, b"42"), OUTPUT, 1)]
        for backend, native in self.modules:
            with self.subTest(backend=backend):
                actual = native.call_many([("f0", (f, out, SCRATCH)) for f, out, _ in cases])
                for call, (f, out, status) in zip(actual, cases, strict=True):
                    call.require_returned()
                    self.assertEqual((call.value, tuple(call.arguments)), (status, (f, out, SCRATCH)))
