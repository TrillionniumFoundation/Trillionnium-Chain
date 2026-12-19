"""The frozen Worker pull-task display versus two native HIA backends.

ABI: one LE u64 task identity; success returns the byte count of one complete
stdout line including LF. Malformed input and insufficient capacity return
u32::MAX and u32::MAX - 1 respectively, with no writes. No task state or I/O
authority crosses this boundary.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import struct
import subprocess
from tempfile import TemporaryDirectory
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_worker_audit_active_scope import active_block

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = "trillionnium/crates/trnm-worker-agent/src/workflow.rs"
SOURCE = ROOT / "hia/src/worker_agent/workflow_pull_task_line.hepta"
PIN = "44f9cd2c5ccbc3ba9fa55d1ae636dfb56bcacdd00e303ecd966e0523f639fb57"
RUST = "59807616e1fa2540724bfbac14d7976d7e4a3860"


def original_lines(ids):
    raw = (ROOT / WORKFLOW).read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("Unreviewed original Worker workflow source")
    # Stub only the task ID producer to cover every decimal width including
    # zero. The actual locked state path is exercised by the separate CLI run.
    handler = active_block(raw, b"pub(crate) fn handle_pull_task(")
    rustc = os.getenv("RUSTC", "rustc")
    if f"commit-hash: {RUST}\n" not in subprocess.check_output([rustc, "-Vv"], text=True, timeout=10):
        raise ValueError("Unreviewed Rust compiler")
    with TemporaryDirectory(prefix="trnm-original-pull-line-") as td:
        src, binary = Path(td) / "pull.rs", Path(td) / "pull"
        src.write_bytes(handler + br"""
use std::{io::{Read, Result}, path::PathBuf};
fn next_task_id(id: &PathBuf) -> Result<u64> {
    Ok(id.to_str().unwrap().parse().unwrap())
}
fn main() -> Result<()> {
    let mut bytes = Vec::new();
    std::io::stdin().read_to_end(&mut bytes)?;
    for id in bytes.chunks_exact(8) {
        let task_id = u64::from_le_bytes(id.try_into().unwrap());
        handle_pull_task(PathBuf::from(task_id.to_string()))?;
    }
    Ok(())
}
""")
        subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(src), "-o", str(binary)],
                       check=True, capture_output=True, timeout=25)
        run = subprocess.run([binary], input=b"".join(struct.pack("<Q", n) for n in ids),
                             check=True, capture_output=True, timeout=15)
        if run.stderr:
            raise ValueError("Unexpected original Worker stderr")
        return run.stdout


class WorkerPullTaskLine(unittest.TestCase):
    def test_frozen_original_line_and_atomic_refusals(self):
        maximum = 2**64 - 1
        ids = sorted({0, 1, 2**63 - 1, 2**63, maximum - 1, maximum}
                     | {10**d + shift for d in range(20) for shift in (-1, 0, 1)})
        rng = random.Random(594216)
        ids += [rng.getrandbits(64) for _ in range(128)]
        original = original_lines(ids)
        expected = original.splitlines(keepends=True)
        self.assertEqual(expected, [f"[agent] pulled task_id={i}\n".encode() for i in ids])
        exact = [(struct.pack("<Q", i), line, len(line), len(line))
                 for i, line in zip(ids, expected, strict=True)]
        padded = [(frame, line, cap + 11, result) for frame, line, cap, result in exact]
        short = [(frame, b"", cap - 1, 0xFFFFFFFE) for frame, _, cap, _ in exact[:64]]
        malformed = [(bytes(size), b"", cap, 0xFFFFFFFF)
                     for size in (*range(8), 9, 16, 128) for cap in (0, 44)]
        cases = exact + padded + short + malformed + [(bytes(8), b"", 0, 0xFFFFFFFE)]
        receipts = {}
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                self.assertEqual(native.exports, frozenset({"f0"}))
                for start in range(0, len(cases), 64):
                    batch = cases[start:start+64]
                    scratch = bytes(range(17))
                    calls = [("f0", [frame, b"\xa5" * cap, scratch])
                             for frame, _, cap, _ in batch]
                    for index, (got, case) in enumerate(zip(native.call_many(calls), batch, strict=True), start):
                        frame, line, cap, result = case
                        with self.subTest(backend=backend, index=index):
                            self.assertEqual(got.require_returned().value, result)
                            self.assertEqual(got.arguments, [frame, line + b"\xa5" * (cap - len(line)), scratch])
                receipts[backend] = native.artifact_sha256
        self.assertNotEqual(receipts["direct"], receipts["selfhost"])
        if path := os.getenv("HIA_WORKER_PULL_LINE_PROOF"):
            Path(path).write_text(json.dumps({
                "original_source_sha256": PIN, "original_stdout_sha256": sha256(original).hexdigest(),
                "original_cases": len(ids), "native_cases_per_backend": len(cases),
                "native_artifact_sha256": receipts,
            }, sort_keys=True) + "\n")


if __name__ == "__main__":
    unittest.main()
