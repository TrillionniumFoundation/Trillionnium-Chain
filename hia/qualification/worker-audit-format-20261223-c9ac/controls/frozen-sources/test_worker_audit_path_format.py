"""Parity for the active Worker's Unix export format decision."""
import os
from pathlib import Path
import random
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_worker_audit_active_scope import active_block
from hia.tests.worker_audit_original import read_original_audit

ROOT = Path(__file__).resolve().parents[2]
WORKER = ROOT / "trillionnium/crates/trnm-worker-agent/src"
SOURCE = ROOT / "hia/src/worker_agent/audit_path_format.hepta"
OUTPUT = b"\xa5" * 7
SCRATCH = b"\x7d" * 17


def rust_reference(directory):
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.run([rustc, "--version"], check=True, capture_output=True,
                             text=True, timeout=10).stdout.split()
    if version[:2] != ["rustc", pin]:
        raise ValueError("Original Worker oracle requires pinned rustc")
    active = read_original_audit(WORKER / "audit.rs")
    dispatch = (WORKER / "dispatch.rs").read_bytes()
    if (b"match detect_audit_export_format(&output_file)" not in active
            or b"handle_export_audit(ingress_file, output_file)" not in dispatch):
        raise ValueError("Original Worker export path changed")
    enum = active_block(active, b"pub(crate) enum AuditExportFormat {\n")
    function = active_block(active, b"pub(crate) fn detect_audit_export_format(")
    src = directory / "oracle.rs"
    src.write_bytes(b"use std::path::Path;\n" + enum + function + br"""
use std::{ffi::OsStr, io::{self, Read, Write}, os::unix::ffi::OsStrExt};
fn main() -> io::Result<()> {
    let mut packets = Vec::new();
    io::stdin().read_to_end(&mut packets)?;
    let mut stream = packets.as_slice();
    let mut result = Vec::new();
    while !stream.is_empty() {
        let (size, bytes) = stream.split_at(4);
        let n = u32::from_le_bytes(size.try_into().unwrap()) as usize;
        let (packet, remaining) = bytes.split_at(n);
        let path = Path::new(OsStr::from_bytes(packet));
        result.push(match detect_audit_export_format(path) {
            AuditExportFormat::Markdown => 1u8,
            AuditExportFormat::Jsonl => 0u8,
        });
        stream = remaining;
    }
    io::stdout().write_all(&result)
}
""")
    exe = directory / "oracle"
    subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(src), "-o", str(exe)],
                   check=True, capture_output=True, timeout=25)
    return exe


class WorkerAuditPathFormat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix="trnm-worker-format-")
        cls.addClassCleanup(tmp.cleanup)
        cls.original = rust_reference(Path(tmp.name))
        cls.native = {}
        for backend in ("selfhost", "direct"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.native[backend] = module

    def parity(self, packets, known=None):
        payload = b"".join(len(path).to_bytes(4, "little") + path for path in packets)
        expected = subprocess.run([str(self.original)], input=payload, check=True,
                                  capture_output=True, timeout=15).stdout
        self.assertEqual(len(expected), len(packets))
        if known is not None:
            self.assertEqual(expected, bytes(known))
        for backend, native in self.native.items():
            with self.subTest(backend=backend):
                self.assertEqual(native.exports, frozenset({"f0"}))
                results = native.call_many(
                    [("f0", (path, OUTPUT, SCRATCH)) for path in packets])
                for actual, path, want in zip(results, packets, expected, strict=True):
                    actual.require_returned()
                    self.assertEqual((actual.value, tuple(actual.arguments)),
                                     (want, (path, OUTPUT, SCRATCH)), repr(path[:100]))

    def test_original_extension_semantics(self):
        positive = [b"a.md", b"/report.Md", b"x.MarKDoWn", b".hidden.md",
                    b"..md", b"x.MD///././", b"parent//.//report.markdown/",
                    b"\xff.md", b"a\x00.md", b"folder.md/.",
                    b"dir.md/../keep.MD", b"foo\\bar.md"]
        negative = [b"", b".", b"..", b"///", b"///.///", b".md", b".markdown",
                    b"a.md/..", b"a.md/../.", b"a.md/.hidden", b"a.md.bak", b"a.",
                    b"a", b"a.JSONL", b"a.m\xffd", b"a.\xc5\xbfD", b"a.mD\x00",
                    b"a.md/child", b"a.md\\child", b"...",
                    b"./.markdown/./.", b"folder.md/.//..//."]
        self.parity(positive + negative, [1] * len(positive) + [0] * len(negative))

    def test_seeded_path_differential(self):
        rng = random.Random(2807417)
        tokens = [b"", b".", b"..", b"/", b"//", b".md", b".MD", b".markdown",
                  b".MARKDOWN", b"file", b"./", b"\xff", b"\x00", b"q",
                  b"n.a", b"\\", b".jsonl", b"\xe4\xb8\xad", b" ."]
        paths = [b"".join(rng.choices(tokens, k=rng.randrange(1, 14)))
                 for _ in range(512)]
        paths.extend((b"X" * 16384 + b".Md" + b"/." * 4096, b"a/" * 8192 + b".md",
                      b"r.Markdown" + b"/" * 16384))
        self.parity(paths)
