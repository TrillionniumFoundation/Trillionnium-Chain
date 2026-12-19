"""Compare a private Worker audit index key against its frozen Rust operation."""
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
SOURCE = ROOT / "hia/src/worker_agent/audit_fingerprint_key.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src"
ORIGINAL_SHA256 = {
    "audit_query.rs": "e0f8b2222e7f71d6a6dbd080a4e91b18bbc00f148b6bbf31ed93523f3bb2b41d",
    "adapter_parse_normalization/common.rs": "2ecea6665a3af304e3218cc679baa5fe308659842e08662bb5b185ef2ae04b47",
    "adapter_parse_normalization/compliance.rs": "f2eef8b79296f2b17bf217d7978265445a3321f7e7b8e5729012da9a569a7de7",
}
PAD = b"\xa5" * 133
SCRATCH = b"\x7d" * 11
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
        let value = std::str::from_utf8(frame).ok()
            .and_then(normalize_provenance_fingerprint_lookup).unwrap_or_default();
        result.push(value.len() as u8);
        result.extend(value.as_bytes());
        rest = next;
    }
    io::stdout().write_all(&result)
}
'''


def compile_original(out):
    def invoke(argv, cwd):
        return subprocess.run(argv, cwd=cwd, capture_output=True, check=True,
                              text=True, timeout=25).stdout

    requested = os.environ.get("RUSTC", "rustc")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = invoke([requested, "--version"], ROOT)
    if version.split()[:2] != ["rustc", pin]:
        raise ValueError("Original Worker fingerprint oracle requires pinned rustc")
    sysroot = Path(invoke([requested, "--print", "sysroot"], ROOT).strip())
    rustc = sysroot / "bin/rustc"
    if not sysroot.is_absolute() or invoke([rustc, "--version"], out) != version:
        raise ValueError("Original Worker fingerprint oracle compiler path differs")

    for name, want in ORIGINAL_SHA256.items():
        raw = (ORIGINAL / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != want:
            raise ValueError(f"Frozen Worker fingerprint source differs: {name}")
        if name == "audit_query.rs":
            # The hashed full module also contains its filesystem/serde CLI.
            # Retain the complete original function byte-for-byte, without
            # introducing unrelated dependencies into this pure-value oracle.
            begin = raw.index(b"pub(crate) fn normalize_provenance_fingerprint_lookup(")
            end = raw.index(b"\npub(crate) fn query_audit_export_by_provenance_fingerprint", begin)
            operation = raw[begin:end]
        else:
            (out / Path(name).name).write_bytes(raw)
    support = b"""#![allow(dead_code)]
mod common;
mod compliance;
use common::{normalized_optional_field, trim_boundary_audit_fillers};
use compliance::normalized_provenance_label;
"""
    (out / "oracle.rs").write_bytes(support + operation + RUST.encode())
    exe = out / "oracle"
    invoke([rustc, "--edition=2021", "-Dwarnings", out / "oracle.rs", "-o", exe], out)
    return exe


class WorkerAuditFingerprintKey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="worker-audit-fingerprint-")
        cls.addClassCleanup(temp.cleanup)
        cls.oracle = compile_original(Path(temp.name))
        cls.modules = []
        for backend in ("selfhost", "direct"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.modules.append((backend, module))

    def test_original_normalization_and_atomic_byte_extent(self):
        cases = [
            b"", b"ABC:123", b'"\tABC.DEF\0 "', b"\\'ABC-D\\'",
            "\u200b\ufeff\x00\u2029\x7f A:B \u061c\u3000".encode(),
            b"'\x00'", b"' A\x00B '", b"A B", b"\x9fABC", b"\xc2ABC",
            b"'" * 16 + b"A" + b"'" * 16, b"'" * 17 + b"A" + b"'" * 17,
            b"A " * 63 + b"AZ", b"A" * 129,
            b" " * 4095 + b"Z", b" " * 4096,
        ]
        known = [
            b"", b"abc:123", b"abc.def", b"abc-d", b"a:b", b"", b"", b"a b",
            b"", b"", b"a", b"'a'", b"a " * 63 + b"az", b"", b"z", b"",
        ]

        # Scan inclusive and exclusive edges of every Rust-recognized
        # whitespace, C0/C1 control and invisible filler sequence.
        points = set(range(256))
        for cp in (0x34f, 0x61c, 0x1680, 0x180e, *range(0x2000, 0x2010),
                   0x2028, 0x2029, 0x202f, 0x205f, *range(0x2060, 0x206a),
                   0x3000, 0xfe0e, 0xfe0f, 0xfeff):
            points.update(range(cp - 2, cp + 3))
        escaped_quote = bytes((92, 34))
        for cp in sorted(points):
            c = chr(cp)
            cases.extend(v.encode() for v in (f"{c}X-A", f"X-A{c}", f"{c}X-A{c}", f"Y{c}Z", c))
            cases.append(escaped_quote + f"{c}X-A{c}".encode() + escaped_quote)
        for q1 in (b"'", b'"', b"`", b"\\'", b'\\"', b"\\`"):
            for q2 in (b"'", b'"', b"`", b"\\'", b'\\"', b"\\`"):
                for depth in (1, 15, 16, 17, 18):
                    cases.append(q1 * depth + b"AZ.[9]" + q2 * depth)
        for n in (0, 1, 2, 127, 128, 129, 4093, 4094, 4095, 4096):
            cases.append(b"Q" * n)
            cases.append(b'"' + b"Q" * n + b'"' if n <= 4094 else b" " * n)

        rng = random.Random(0xF171)
        alphabet = "AZav3 ._-/\\:\"'`\t\u0085\u2028\u200b\ufeff"
        for index in range(160):
            cases.append("".join(rng.choices(alphabet, k=rng.randrange(129))).encode())
            if index < 80:
                cases.append(rng.randbytes(rng.randrange(64)))

        request = b"".join(struct.pack("<I", len(case)) + case for case in cases)
        raw = subprocess.run([self.oracle], input=request, check=True, capture_output=True,
                             timeout=15).stdout
        want = []
        offset = 0
        for _ in cases:
            size = raw[offset]
            offset += 1
            want.append(raw[offset:offset + size])
            offset += size
        self.assertEqual(offset, len(raw))
        self.assertEqual(want[:len(known)], known)

        valid = b" '\x1f A:B\t' "
        long_key = b"A" * 128
        controls = [(valid, PAD[:i], 257, PAD[:i]) for i in range(3)]
        controls += [
            (valid, PAD[:3], 3, b"a:b"),
            (long_key, PAD[:127], 257, PAD[:127]),
            (long_key, PAD[:128], 128, b"a" * 128),
            (b" " * 4097, PAD, 256, PAD),
            (b" " * 8192, b"", 256, b""),
            (b"\xc2", b"", 0, b""),
            (b"\xc2\x80", b"", 0, b""),
            (b'\\"\\"', b"", 0, b""),
        ]
        for backend, native in self.modules:
            self.assertEqual(native.exports, frozenset({"f0"}))
            for start in range(0, len(cases), 96):
                frames = cases[start:start + 96]
                calls = native.call_many([("f0", (case, PAD, SCRATCH)) for case in frames])
                for item, case, expected in zip(calls, frames, want[start:start + 96], strict=True):
                    item.require_returned()
                    self.assertEqual((item.value, tuple(item.arguments)),
                                     (len(expected), (case, expected + PAD[len(expected):], SCRATCH)),
                                     (backend, case[:80]))
            calls = native.call_many([("f0", (case, cap, SCRATCH)) for case, cap, _, _ in controls])
            for item, (case, cap, code, expected) in zip(calls, controls, strict=True):
                item.require_returned()
                self.assertEqual((item.value, tuple(item.arguments)),
                                 (code, (case, expected, SCRATCH)), (backend, case[:80]))
        print(f"Worker fingerprint original cases={len(cases)}, controls={len(controls)} per backend, "
              f"native calls={2 * (len(cases) + len(controls))}", flush=True)
