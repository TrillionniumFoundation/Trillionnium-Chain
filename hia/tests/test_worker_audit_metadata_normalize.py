"""Compare private typed audit metadata to genuine frozen worker normalization."""
import hashlib
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/audit_metadata_normalize.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/adapter_parse_normalization"
ORIGINAL_SHA256 = {
    "common.rs": "2ecea6665a3af304e3218cc679baa5fe308659842e08662bb5b185ef2ae04b47",
    "compliance.rs": "f2eef8b79296f2b17bf217d7978265445a3321f7e7b8e5729012da9a569a7de7",
}
PAD = b"\xa5" * 133
SCRATCH = b"\x7d" * 7
RUST = r'''
use std::io::{self, Read, Write};
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    let mut result = Vec::new();
    while !rest.is_empty() {
        let n = u32::from_le_bytes(rest[..4].try_into().unwrap()) as usize;
        let (frame, next) = rest[4..].split_at(n);
        let raw = match frame[1] {
            0 => None,
            1 => std::str::from_utf8(&frame[3..]).ok(),
            _ => unreachable!(),
        };
        let value = match frame[0] {
            0 => compliance::normalized_provenance_label(raw, usize::from(frame[2])),
            1 => compliance::normalized_compliance_profile(raw),
            _ => unreachable!(),
        };
        let value = value.unwrap_or_default();
        result.push(value.len() as u8);
        result.extend(value.as_bytes());
        rest = next;
    }
    io::stdout().write_all(&result)
}
'''


def frame(mode, cap, text):
    if isinstance(text, str):
        text = text.encode()
    return bytes([mode, int(text is not None), cap]) + (text or b"")


def compile_original(out):
    rust = os.environ.get("RUSTC", "rustc")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.run([rust, "--version"], capture_output=True, check=True,
                             text=True, timeout=10).stdout.split()
    if version[:2] != ["rustc", pin]:
        raise ValueError("Original Worker audit metadata oracle requires pinned rustc")
    paths = [ORIGINAL / name for name in ("common.rs", "compliance.rs")]
    for p in paths:
        raw = p.read_bytes()
        if hashlib.sha256(raw).hexdigest() != ORIGINAL_SHA256[p.name]:
            raise ValueError(f"Frozen Worker audit metadata source differs: {p.name}")
        (out / p.name).write_bytes(raw)
    (out / "oracle.rs").write_text(
        "#![allow(dead_code)]\nmod common;\nmod compliance;\n" + RUST, encoding="utf-8")
    exe = out / "oracle"
    subprocess.run([rust, "--edition=2021", "-Dwarnings", str(out / "oracle.rs"), "-o", str(exe)],
                   check=True, capture_output=True, timeout=25)
    return exe


class WorkerAuditMetadataNormalize(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="worker-audit-metadata-")
        cls.addClassCleanup(temp.cleanup)
        cls.oracle = compile_original(Path(temp.name))
        cls.modules = []
        for backend in ("selfhost", "direct"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.modules.append((backend, module))

    def test_exact_original_audit_value_projection(self):
        vector = [frame(0, 64, "\u0085OpenAI GPT:preview\u3000"),
                  frame(1, 64, "\u2001EU.AUDIT_1\u2029"),
                  frame(1, 64, "a  b"), frame(1, 64, "a\tb"),
                  frame(0, 64, "a\nq"), frame(0, 64, "a!q")]
        independently_expected = [b"OpenAI GPT:preview", b"eu-audit-1", b"", b"", b"", b"a!q"]
        edges = set(range(128)) | set(range(0x2000, 0x200b))
        for cp in (0x85, 0xa0, 0xad, 0x34f, 0x61c, 0x1680, 0x180e, 0x2000, 0x200a,
                   0x2028, 0x2029, 0x202f, 0x205f, 0x2060, 0x3000, 0xfe0e, 0xfeff, 0x10000):
            edges.update(range(cp - 3, cp + 4))
        for cp in sorted(edges):
            c = chr(cp)
            for text in (f"{c}A-b{c}", f"{c}A-b", f"A-b{c}", f"A{c}b", c):
                vector.extend((frame(0, 128, text), frame(1, 64, text)))
        cases = [None, "", b"\xff", b"A-b\xe2\x80", b"\xc0\xa0ABC", "I-X_3",
                 "Z-9", "9-z", "a-a!", "a-.", "a__b", "a- b", "a\\b",
                 "a\x7fb", "a" + "-z" * 31 + "q", "a" + "-z" * 32,
                 "a" * 127, "a" * 128, "a" * 129, "\u2003" * 1364 + "a-a",
                 " " * 4093 + "a-z", " " * 4096]
        for value in cases:
            for cap in (0, 1, 63, 64, 65, 127, 128):
                vector.append(frame(0, cap, value))
            vector.append(frame(1, 64, value))
        for a in "-_./\\ ":
            for b in "-_./\\ ":
                vector.extend((frame(1, 64, "A" + a + b + "x"),
                               frame(1, 64, "A" + a + "x" + b + "4")))
        rng = random.Random(0xA0D17)
        alphabet = "ZbBz12 ._-/\\$\t\u0085\u2028\u200b"
        for _ in range(192):
            value = "".join(rng.choices(alphabet, k=rng.randrange(75)))
            vector.extend((frame(0, rng.randrange(129), value), frame(1, 64, value)))
        request = b"".join(struct.pack("<I", len(f)) + f for f in vector)
        raw = subprocess.run([str(self.oracle)], input=request, check=True, capture_output=True,
                             timeout=15).stdout
        wants = []
        offset = 0
        for _ in vector:
            length = raw[offset]
            offset += 1
            wants.append(raw[offset:offset + length])
            offset += length
        self.assertEqual(offset, len(raw))
        self.assertEqual(wants[:len(independently_expected)], independently_expected)
        for backend, native in self.modules:
            self.assertEqual(native.exports, frozenset({"f0"}))
            for start in range(0, len(vector), 96):
                frames = vector[start:start + 96]
                calls = native.call_many([("f0", (f, PAD, SCRATCH)) for f in frames])
                for item, case, want in zip(calls, frames, wants[start:start + 96], strict=True):
                    item.require_returned()
                    self.assertEqual((item.value, tuple(item.arguments)),
                                     (len(want), (case, want + PAD[len(want):], SCRATCH)),
                                     (backend, case[:80]))
        print(f"audit metadata original cases={len(vector)}, native calls={2 * len(vector)}", flush=True)

    def test_atomic_shape_capacity_and_none(self):
        valid = frame(1, 64, "EU.Profile")
        controls = [(valid[:i], PAD, 256) for i in range(3)]
        controls.extend((valid, PAD[:i], 257) for i in range(len("eu-profile")))
        controls.extend((f, PAD, 256) for f in (b"\x02\x01\x40", b"\x00\x02\x00",
                          b"\x01\x01\x00", b"\x00\x01\x81", b"\x00\x00\x40x", valid + b" " * 4096))
        controls.extend((f, b"", 0) for f in (frame(1, 64, "a--b"), frame(0, 0, "a"),
                                              frame(0, 128, "\u2029"), frame(1, 64, None)))
        controls.extend(((valid, b"\xa5" * 10, b"eu-profile"),))
        for backend, native in self.modules:
            calls = native.call_many([("f0", (f, capacity, SCRATCH)) for f, capacity, _ in controls])
            for item, (case, capacity, result) in zip(calls, controls, strict=True):
                item.require_returned()
                expected = capacity
                if isinstance(result, bytes):
                    expected, result = result, len(result)
                self.assertEqual((item.value, tuple(item.arguments)),
                                 (result, (case, expected, SCRATCH)), (backend, case[:30]))
        print(f"audit metadata frame controls={len(controls)}, native calls={2 * len(controls)}", flush=True)
