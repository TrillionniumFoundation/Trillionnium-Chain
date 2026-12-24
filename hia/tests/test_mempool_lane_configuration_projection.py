"""Pure M05 constructor-configuration projection; no queues or authority in HIA.

The full-width oracle compiles scalar expressions extracted verbatim from the
published Rust constructors. A separate bounded oracle executes the complete
unchanged constructor bodies, observing only their initialized scalar fields.
No allocation of artificial full-width queue capacities is attempted.
"""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/mempool/lane_configuration_projection.hepta"
RUST = ROOT / "trillionnium/crates/trnm-mempool/src/lib.rs"
ORIGINAL_SHA256 = "5f345690dbb4d4bd0c3cb62e4aa87ba6433b5f92e0a834fe5c03b589b049bd55"
MAX = (1 << 64) - 1
FILL = b"\xa5"
SCRATCH = b"\x5a" * 13


def exact_matches(source, pattern):
    matches = re.findall(pattern, source, re.M | re.S)
    if len(matches) != 1:
        raise AssertionError("Original constructor declaration boundary is ambiguous")
    return matches[0]


def original_projection():
    raw = RUST.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ORIGINAL_SHA256:
        raise AssertionError("Complete original M05 source identity differs")
    admission = exact_matches(raw, rb"^#\[derive\(Debug\)\]\npub struct AdmissionGate \{.*?^\}\n")
    lane = exact_matches(raw, rb"^#\[derive\(Debug\)\]\npub struct LaneAdmissionGate \{.*?^\}\n")
    new_admission = exact_matches(raw, rb"^    pub fn new\(capacity: usize\) -> Self \{.*?^    \}\n")
    new_lane = exact_matches(raw, rb"^    pub fn new\(total_capacity: usize, critical_reserve: usize\) -> Self \{.*?^    \}\n")
    locals_ = exact_matches(new_lane, rb"^        let total = total_capacity;\n        let reserve = critical_reserve\.min\(total\);\n        let normal_cap = total\.saturating_sub\(reserve\);\n")
    burst = exact_matches(new_lane, rb"^            critical_burst_limit: ([^\n,]+),\n")
    dedicated = exact_matches(new_lane, rb"^            normal_has_dedicated_capacity: ([^\n,]+),\n")
    if burst != b"reserve.saturating_mul(2).max(1)" or dedicated != b"normal_cap > 0":
        raise AssertionError("Original scalar constructor terms differ")
    # The original type declarations and both original constructor methods are
    # compiled byte-for-byte. The observer cannot alter the original fields.
    source = (b"use std::collections::{HashSet, VecDeque};\nuse std::io::{self, BufRead};\n"
              + admission + b"impl AdmissionGate {\n" + new_admission + b"}\n"
              + lane + b"impl LaneAdmissionGate {\n" + new_lane + b"}\n"
              + b"fn project(total_capacity: usize, critical_reserve: usize) -> (usize,usize,usize,usize,bool) {\n"
              + locals_ + b"    (total, reserve, normal_cap, " + burst + b", " + dedicated + b")\n}\n")
    source += br'''
fn main() {
    assert_eq!(usize::BITS, 64);
    for line in io::stdin().lock().lines() {
        let words: Vec<usize> = line.unwrap().split_ascii_whitespace().map(|x| x.parse().unwrap()).collect();
        assert_eq!(words.len(), 3);
        let (mode,total,requested)=(words[0],words[1],words[2]);
        let (t,r,n,b,d)=project(total,requested);
        if mode == 1 {
            assert!(total <= 32 && requested <= 40);
            let g=LaneAdmissionGate::new(total,requested);
            assert_eq!((g.total_capacity,g.critical.capacity,g.normal.capacity,g.critical_burst_limit,g.normal_has_dedicated_capacity),(t,r,n,b,d));
            assert_eq!(g.critical_served_streak,0);
            assert!(g.critical.queue.is_empty() && g.normal.queue.is_empty());
            assert!(g.critical.seen.is_empty() && g.normal.seen.is_empty() && g.seen_global.is_empty());
        } else { assert_eq!(mode,0); }
        println!("{t} {r} {n} {b} {}",u8::from(d));
    }
}
'''
    return source


def wire(total, requested):
    return struct.pack("<4s4xQQ", b"LCV1", total, requested)


def reference(rows):
    source = original_projection()
    with tempfile.TemporaryDirectory(prefix="trnm-m05-lane-config-original-") as temporary:
        temporary = Path(temporary)
        path = temporary / "original.rs"
        exe = temporary / "original"
        path.write_bytes(source)
        rustc = os.environ.get("RUSTC", "rustc")
        version = subprocess.check_output([rustc, "--version", "--verbose"], text=True, timeout=15)
        if not version.startswith("rustc 1.95.0 ") or "host: x86_64-unknown-linux-gnu" not in version:
            raise AssertionError("Exact original Rust 1.95 x86_64 required")
        subprocess.run([rustc, "--edition=2021", "-O", "-Dwarnings", str(path), "-o", str(exe)],
                       capture_output=True, check=True, timeout=120)
        query = "".join(" ".join(map(str, row)) + "\n" for row in rows)
        result = subprocess.run([str(exe)], input=query, text=True, capture_output=True, check=True, timeout=30)
        values = [tuple(map(int, row.split())) for row in result.stdout.splitlines()]
    if len(values) != len(rows) or any(len(row) != 5 for row in values):
        raise AssertionError("Original constructor observation incomplete")
    if original_projection() != source:
        raise AssertionError("Original constructor source changed")
    return values


class NativeMempoolLaneConfigurationTests(unittest.TestCase):
    def test_actual_original_full_width_and_bounded_constructor(self):
        edges = (0, 1, 2, 3, 31, 32, 33, MAX//2-1, MAX//2, MAX//2+1,
                 MAX//2+2, MAX-2, MAX-1, MAX)
        bounded = [(1, total, requested) for total in range(33) for requested in range(41)]
        wide = [(0,total,requested) for total in edges for requested in edges]
        rng = random.Random(0x4d303543)
        wide.extend((0,rng.getrandbits(64),rng.getrandbits(64)) for _ in range(1024))
        rows = bounded + wide
        expected = reference(rows)
        self.assertEqual(expected[0], (0,0,0,1,0))
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                for start in range(0,len(rows),128):
                    cases = [("f0",[wire(total,requested),FILL*49,SCRATCH])
                             for _,total,requested in rows[start:start+128]]
                    actual = native.call_many(cases)
                    self.assertEqual(len(actual),len(cases))
                    for row,call,want in zip(cases,actual,expected[start:start+128],strict=True):
                        call.require_returned()
                        self.assertEqual(call.value,0)
                        self.assertEqual(call.arguments[0],row[1][0])
                        self.assertEqual(call.arguments[1][:40],struct.pack("<5Q",*want))
                        self.assertEqual(call.arguments[1][40:],FILL*9)
                        self.assertEqual(call.arguments[2],SCRATCH)

    def test_fixed_wire_refuses_incomplete_or_wrong_format_without_output(self):
        valid = wire(12,5)
        cases = [
            (valid[:-1],49,1),(valid+b"\0",49,1),(valid,39,2),
            (b"LCV2"+valid[4:],49,3),(valid[:4]+b"\1"+valid[5:],49,3),
            (valid[:-1],39,1),(b"LCV2"+valid[4:],39,2),
        ]
        for backend in ("direct","selfhost"):
            with self.subTest(backend=backend), NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native:
                requests=[("f0",[data,FILL*size,SCRATCH]) for data,size,_ in cases]
                results=native.call_many(requests)
                self.assertEqual(len(results),len(cases))
                for (_,_,status), request, result in zip(cases,requests,results,strict=True):
                    result.require_returned()
                    self.assertEqual(result.value,status)
                    self.assertEqual(result.arguments,request[1])


if __name__ == "__main__":
    unittest.main()
