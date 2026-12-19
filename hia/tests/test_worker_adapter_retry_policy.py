"""Both HIA backends versus the unchanged active Worker retry arithmetic and loop."""
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule
from hia.tests import worker_adapter_tx_receipt_probe as receipt_probe
from hia.tests.test_worker_audit_active_scope import active_block

ROOT = Path(__file__).resolve().parents[2]
WORKER = ROOT / "trillionnium/crates/trnm-worker-agent/src"
SOURCE = ROOT / "hia/src/worker_agent/adapter_retry_policy.hepta"
MAX64 = (1 << 64) - 1
MAX32 = (1 << 32) - 1
OUTPUT = b"\xa5" * 13
SCRATCH = b"\x7d" * 17


def original_retry(directory):
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.run([rustc, "--version"], check=True, capture_output=True,
                             text=True, timeout=10).stdout.split()
    if version[:2] != ["rustc", pin]:
        raise ValueError("Original Worker oracle requires pinned rustc")
    policy = (WORKER / "adapter_retry_policy.rs").read_bytes()
    ops = (WORKER / "adapter_retry_ops.rs").read_bytes()
    names = (b"pub(crate) fn backoff_delay_ms(", b"pub(crate) fn exp_backoff_delay_ms(")
    functions = b"".join(active_block(policy, name) for name in names)
    function = active_block(ops, b"pub(crate) fn run_llm_adapter_with_retry_inner<F, S>(")
    if b"let delay_ms = backoff_delay_ms(backoff_ms, attempt);" not in ops:
        raise ValueError("Original Worker transaction retry call site changed")
    src = directory / "oracle.rs"
    src.write_bytes(br"""
use std::{io::{self, Read, Write}, time::Duration};
#[derive(PartialEq)]
pub(crate) enum AdapterErrorKind { Retriable, NonRetriable }
pub(crate) struct AdapterError { kind: AdapterErrorKind, context: String }
pub(crate) struct LlmAdapterResponse;
""" + functions + function + br"""
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    assert_eq!(input.len() % 17, 0);
    let mut outputs = Vec::new();
    for p in input.chunks_exact(17) {
        let base = u64::from_le_bytes(p[0..8].try_into().unwrap());
        let attempt = u32::from_le_bytes(p[8..12].try_into().unwrap());
        let limit = u32::from_le_bytes(p[12..16].try_into().unwrap());
        let retriable = p[16] == 1;
        assert!(p[16] <= 1);
        let delay = backoff_delay_ms(base, attempt);
        outputs.extend_from_slice(&delay.to_le_bytes());
        if attempt > limit || attempt > 80 {
            outputs.push(2); // Only the raw backoff oracle applies to this vector.
            continue;
        }
        let mut calls = 0;
        let mut sleeps = Vec::new();
        let r = run_llm_adapter_with_retry_inner(limit, base, || {
            let op = calls;
            calls += 1;
            if op > attempt { return Ok(LlmAdapterResponse); }
            let kind = if op < attempt || retriable {
                AdapterErrorKind::Retriable
            } else { AdapterErrorKind::NonRetriable };
            Err(AdapterError { kind, context: "fixture".to_string() })
        }, |d| sleeps.push(d));
        let retry = r.is_ok();
        assert_eq!(calls, attempt + 1 + u32::from(retry));
        assert_eq!(sleeps.len(), attempt as usize + usize::from(retry));
        if retry {
            assert_eq!(sleeps.last().unwrap().as_millis(), u128::from(delay));
        } else {
            assert_eq!(r.err().unwrap().context, "fixture");
        }
        outputs.push(u8::from(retry));
    }
    io::stdout().write_all(&outputs)
}
""")
    exe = directory / "oracle"
    subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(src), "-o", str(exe)],
                   check=True, capture_output=True, timeout=25)
    return exe


class WorkerAdapterRetryPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix="trnm-worker-retry-")
        cls.addClassCleanup(tmp.cleanup)
        cls.original = original_retry(Path(tmp.name))
        cls.modules = []
        for backend in ("selfhost", "direct"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.modules.append((backend, module))

    def test_original_delay_and_real_retry_loop(self):
        rng = random.Random(719305)
        vectors = [(0, MAX32, MAX32, 1), (1, 63, 64, 1), (2, 63, 64, 1),
                   (1, 64, 64, 1), (MAX64, 0, 1, 1), (MAX64, 1, 0, 0)]
        for attempt in range(65):
            edge = MAX64 >> attempt
            for base in {0, 1, max(0, edge - 1), edge, min(MAX64, edge + 1), MAX64}:
                for limit in (attempt, attempt + 1):
                    for retriable in (0, 1):
                        vectors.append((base, attempt, limit, retriable))
        vectors += [(rng.getrandbits(64), rng.getrandbits(32), rng.getrandbits(32),
                     rng.getrandbits(1)) for _ in range(512)]
        frames = [struct.pack("<QIIB", *v) for v in vectors]
        raw = subprocess.run([str(self.original)], input=b"".join(frames), check=True,
                             capture_output=True, timeout=15).stdout
        self.assertEqual(len(raw), 9 * len(frames))
        for backend, module in self.modules:
            with self.subTest(backend=backend):
                self.assertEqual(module.exports, frozenset({"f0"}))
                observed = module.call_many([("f0", (f, OUTPUT, SCRATCH)) for f in frames])
                for i, (call, frame, v) in enumerate(zip(observed, frames, vectors, strict=True)):
                    base, attempt, limit, retriable = v
                    want = raw[9 * i:9 * i + 9]
                    retry = int(bool(retriable) and attempt < limit)
                    if want[8] != 2:
                        self.assertEqual(want[8], retry)
                    wide = 0 if base == 0 else (MAX64 if attempt >= 64 else min(MAX64, base << attempt))
                    self.assertEqual(want[:8], struct.pack("<Q", wide))
                    call.require_returned()
                    self.assertEqual((call.value, tuple(call.arguments)),
                                     (0, (frame, want[:8] + bytes([retry]) + OUTPUT[9:], SCRATCH)), v)

        receipt_probe.verify(self)

    def test_no_partial_output_on_refusal(self):
        valid = struct.pack("<QIIB", 2, 2, 3, 1)
        cases = [(valid[:n], OUTPUT, 1) for n in range(17)]
        cases.extend((valid, OUTPUT[:n], 2) for n in range(9))
        cases.extend([(valid + b"\0", OUTPUT, 1), (valid[:-1] + b"\xff", b"", 1)])
        for backend, module in self.modules:
            with self.subTest(backend=backend):
                calls = [("f0", (f, out, SCRATCH)) for f, out, _ in cases]
                results = module.call_many(calls)
                for actual, (frame, out, status) in zip(results, cases, strict=True):
                    actual.require_returned()
                    self.assertEqual((actual.value, tuple(actual.arguments)),
                                     (status, (frame, out, SCRATCH)))
