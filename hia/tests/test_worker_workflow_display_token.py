"""Original Worker display-only token bytes vs both pinned HIA backends."""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import struct
import subprocess
from tempfile import TemporaryDirectory
import tomllib
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.worker_workflow_original import read_original_workflow
from hia.tests.test_worker_audit_active_scope import active_block

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs"
SOURCE = ROOT / "hia/src/worker_agent/workflow_display_token.hepta"
CURRENT_WORKFLOW_OPS_SHA = "4f77f09be956af006e3d240297b34dabdf2a0a5131f22c72bc0e2bfb47cda2e5"
TAG = b"WDT00001"


def original_tokens(vectors):
    raw = read_original_workflow(ORIGINAL)
    if sha256(raw).hexdigest() != CURRENT_WORKFLOW_OPS_SHA:
        raise ValueError("Current Worker workflow source differs")
    signatures = (b"fn command_shell_token(", b"pub(crate) fn commit_template(",
                  b"pub(crate) fn reveal_template(")
    source = b"\n".join(active_block(raw, sig) for sig in signatures)
    rustc = os.getenv("RUSTC", "rustc")
    version = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if subprocess.check_output([rustc, "--version"], timeout=10).decode().split()[:2] != ["rustc", version]:
        raise ValueError("Pinned original Rust required")
    with TemporaryDirectory(prefix="trnm-original-display-") as td:
        src, binary = Path(td) / "worker_display.rs", Path(td) / "worker_display"
        src.write_bytes(source + br"""
use std::io::{self, Read, Write};
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    let mut out = io::BufWriter::new(io::stdout().lock());
    while !rest.is_empty() {
        let width = usize::try_from(u64::from_le_bytes(rest[..8].try_into().unwrap())).unwrap();
        let text = std::str::from_utf8(&rest[8..8 + width]).unwrap();
        let token = command_shell_token(text);
        assert_eq!(commit_template(9, text, text, 10),
                   format!("trnm-node tx commit-result 9 {token} {token} 10"));
        assert_eq!(reveal_template(9, text, text),
                   format!("trnm-node tx reveal-result 9 {token} {token}"));
        out.write_all(&(token.len() as u64).to_le_bytes())?;
        out.write_all(token.as_bytes())?;
        rest = &rest[8 + width..];
    }
    out.flush()
}
""")
        subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(src), "-o", str(binary)],
                       check=True, capture_output=True, timeout=25)
        call = subprocess.run([str(binary)], check=True, capture_output=True, timeout=15,
                              input=b"".join(struct.pack("<Q", len(v)) + v for v in vectors))
    if call.stderr:
        raise ValueError("Unexpected original formatter stderr")
    return call.stdout


class WorkerWorkflowDisplayToken(unittest.TestCase):
    def test_original_templates_and_bounded_native_token(self):
        vectors = [b"", b"abc-_.:/@+=", b"two values", "中文👋".encode()]
        vectors += [bytes([c]) for c in range(128)]
        rng = random.Random(348953)
        alphabet = "Aaz019-_'\" \0©🧮中\t;()$\\\n"
        for _ in range(64):
            vectors.append("".join(rng.choice(alphabet) for _ in range(rng.randrange(64))).encode())
        vectors += [b"a" * 65536, b"'" * 65536, "🥚".encode() * 16384]
        observed = original_tokens(vectors)
        pos, outputs = 0, []
        for _ in vectors:
            width, = struct.unpack_from("<Q", observed, pos)
            out_end = pos + 8 + width
            outputs.append(observed[pos:out_end])
            pos = out_end
        self.assertEqual(pos, len(observed))
        self.assertEqual(outputs[0][8:], b"''")
        self.assertEqual(outputs[1][8:], vectors[1])
        self.assertEqual(outputs[2][8:], b"'two values'")
        self.assertEqual(len(outputs[-2]), 262154)
        cases = [(TAG + v, 0, out, len(out) + (i % 4))
                 for i, (v, out) in enumerate(zip(vectors, outputs, strict=True))]
        cases += [(r, 100, b"", 31) for r in (
            b"", TAG[:-1], b"wrongtag", TAG + b"\xed\xa0\x80", TAG + b"\xff",
            TAG + b"\xf0\x9f", TAG + b"x" * 65537)]
        cases += [(TAG + v, 102, b"", len(out) - 1)
                  for v, out in zip(vectors[:4] + vectors[-3:], outputs[:4] + outputs[-3:], strict=True)]
        cases += [(TAG, 102, b"", 0), (TAG + b"\xff", 100, b"", 0)]
        proof = {}
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                for offset in range(0, len(cases), 64):
                    batch = cases[offset:offset + 64]
                    calls = [("f0", [frame, b"\xa7" * cap, b"\x81" * 17])
                             for frame, _, _, cap in batch]
                    for i, (result, case) in enumerate(zip(native.call_many(calls), batch, strict=True)):
                        frame, status, output, cap = case
                        with self.subTest(vector=offset + i):
                            self.assertEqual(result.require_returned().value, status)
                            self.assertEqual(result.arguments, [
                                frame, output + b"\xa7" * (cap - len(output)), b"\x81" * 17])
                proof[backend] = native.artifact_sha256
        self.assertNotEqual(proof["direct"], proof["selfhost"])
        if destination := os.getenv("HIA_WORKER_DISPLAY_PROOF"):
            Path(destination).write_text(json.dumps({
                "current_source": sha256(ORIGINAL.read_bytes()).hexdigest(),
                "retained_original_source": CURRENT_WORKFLOW_OPS_SHA,
                "original_reader": sha256((ROOT / "hia/tests/worker_workflow_original.py").read_bytes()).hexdigest(),
                "original_output": sha256(observed).hexdigest(),
                "original_cases": len(vectors), "native_cases_per_backend": len(cases),
                "artifacts": proof}, sort_keys=True) + "\n")


if __name__ == "__main__":
    unittest.main()
