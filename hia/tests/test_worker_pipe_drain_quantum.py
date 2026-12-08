"""Real HIA versus the unchanged original Worker finite pipe drain helper."""
import hashlib
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "hia/src/worker_agent/pipe_drain_quantum.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs"
DRIVER = Path(__file__).with_name("rust_worker_pipe_drain_quantum.rs")
OUT = bytes([0x75]) * 13
SCRATCH = bytes([0xab]) * 11
MAX = 8388608


def frame(active, remaining, events):
    e = list(events) + [(0, 0)] * (8-len(events))
    return struct.pack("<BI", active, remaining) + b"".join(struct.pack("<BH", *x) for x in e)


def oracle(root, original):
    source = re.findall(rb"^    fn drain<R: Read>\(\n.*?^    \}\n", original, re.M | re.S)
    budget = re.findall(rb"^const MAX_OUTPUT_BYTES: usize = [^;]+;$", original, re.M)
    if len(source) != 1 or budget != [b"const MAX_OUTPUT_BYTES: usize = 8 * 1024 * 1024;"]:
        raise ValueError("Original collector scope changed")
    if (b"let progressed_out = drain(&mut stdout, &mut out, &mut budget)?;" not in original
        or b"let progressed_err = drain(&mut stderr, &mut err, &mut budget)?;" not in original):
        raise ValueError("Original shared Worker pipe budget binding changed")
    fixture = root / "oracle.rs"
    fixture.write_bytes(DRIVER.read_bytes() + b"\n" + budget[0] + b"\n" + source[0])
    program = root / "oracle"
    rustc = os.environ.get("RUSTC", "rustc")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.check_output([rustc, "--version"], text=True, timeout=10).split()
    if version[:2] != ["rustc", pin]:
        raise ValueError("Exact original Rust toolchain is required")
    built = subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(fixture), "-o", str(program)],
                   capture_output=True, timeout=30)
    if built.returncode:
        raise ValueError(built.stderr.decode())
    return program


class WorkerPipeDrainQuantumTests(unittest.TestCase):
    def test_matches_original_drain_on_real_pipes_and_bounded_read_outcomes(self):
        raw = ORIGINAL.read_bytes()
        frames = [
            frame(0, MAX, [(4, 0)]*8), frame(1, 0, []),
            frame(1, 0, [(1, 1)]), frame(1, 8192, [(1, 8192), (0, 0)]),
            frame(1, 8192, [(1, 4096), (1, 4097), (0, 0)]),
            frame(1, MAX, [(3, 0)]*8),
            frame(1, MAX, [(1, 8192)]*8),
            frame(1, MAX, [(2, 0), (1, 8192)]),
            frame(1, MAX, [(1, 1), (4, 0)]),
        ]
        gen = random.Random(0x841)
        for ii in range(100):
            outcomes = [(k, gen.randint(1,8192) if k == 1 else 0)
                        for k in (gen.randrange(5) for _ in range(8))]
            frames.append(frame(1, gen.choice((MAX,gen.randrange(16000),ii)), outcomes))
        with tempfile.TemporaryDirectory(prefix="trnm-original-worker-pipes-") as tmp:
            executable = oracle(Path(tmp), raw)
            ordinary = subprocess.run([executable], input=b"".join(frames), check=True,
                                      capture_output=True, timeout=20)
            actual = subprocess.run([executable,"--pipes"], check=True,
                                    capture_output=True, timeout=20)
            self.assertFalse(ordinary.stderr or actual.stderr)
            self.assertEqual(len(ordinary.stdout), 8*len(frames))
            self.assertEqual(len(actual.stdout), 37*4)
            outputs = [ordinary.stdout[i:i+8] for i in range(0,len(ordinary.stdout),8)]
            for i in range(0,len(actual.stdout),37):
                frames.append(actual.stdout[i:i+29])
                outputs.append(actual.stdout[i+29:i+37])
            self.assertEqual([o[0] for o in outputs[-4:]], [0,0,0,1])
        invalid = [(b"",OUT),(frames[0][:-1],OUT),(frames[0],OUT[:7]),
                   (frame(2,1,[]),OUT),(frame(1,MAX+1,[]),OUT),
                   (frame(1,1,[(1,0)]),OUT),(frame(1,MAX,[(1,8193)]),OUT),
                   (frame(1,1,[(2,1)]),OUT),(frame(1,1,[(5,0)]),OUT)]
        for backend in ("direct", "selfhost"):
            with NativeModule(S, byte_exports=("f0",), backend=backend) as module:
                pairs = [(f,OUT,SCRATCH) for f in frames]+[(f,o,SCRATCH) for f,o in invalid]
                cases = [x.require_returned() for x in module.call_many([("f0",p) for p in pairs])]
                self.assertEqual(len(cases),len(pairs))
                for index,(p,result) in enumerate(zip(pairs,cases,strict=True)):
                    with self.subTest(backend=backend,index=index):
                        expected = outputs[index]+OUT[8:] if index<len(outputs) else p[1]
                        self.assertEqual(result.value,0 if index<len(outputs) else 100)
                        self.assertEqual(result.arguments,[p[0],expected,SCRATCH])
                print(backend, module.artifact_sha256, "original", len(frames),
                      "including 4 actual child-pipe observations; malformed", len(invalid),
                      "source", hashlib.sha256(raw).hexdigest(), flush=True)
        self.assertEqual(hashlib.sha256(ORIGINAL.read_bytes()).digest(),hashlib.sha256(raw).digest())
