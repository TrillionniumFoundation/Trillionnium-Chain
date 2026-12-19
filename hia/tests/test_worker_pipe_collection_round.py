"""Compare both emitters with a confined fixture compiling the exact retained Worker round."""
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
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs"
MAX = 8 * 1024 * 1024
S = ROOT / "hia/src/worker_agent/pipe_collection_round.hepta"
DRIVER = Path(__file__).with_name("rust_worker_pipe_collection_round.rs")


def build(root, original):
    drain, = re.findall(rb"^    fn drain<R: Read>\(\n.*?^    \}\n", original, re.M | re.S)
    budget, = re.findall(rb"^const MAX_OUTPUT_BYTES: usize = [^;]+;$", original, re.M)
    if budget != b"const MAX_OUTPUT_BYTES: usize = 8 * 1024 * 1024;":
        raise ValueError("Original Worker collection budget changed")
    pattern = rb"^                let progressed_out = drain\(.*?^                if !progressed_out && !progressed_err \{\n.*?^                \}\n"
    round_bytes, = re.findall(pattern, original, re.M | re.S)
    body = DRIVER.read_bytes().replace(b"include_round!();", round_bytes)
    (root / "round.rs").write_bytes(body + b"\n" + budget + b"\n" + drain)
    binary = root / "round"
    rustc = os.getenv("RUSTC", "rustc")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if subprocess.check_output([rustc, "--version"], text=True, timeout=10).split()[:2] != ["rustc", pin]:
        raise ValueError("Exact retained Rust toolchain is required")
    subprocess.run([rustc, "--edition=2021", "-Dwarnings",
                    str(root / "round.rs"), "-o", str(binary)], check=True, timeout=30)
    return binary


def make(budget, a=(), b=(), *, active=(1,1), wait=1):
    def records(elements):
        return b"".join(struct.pack("<BH", *item) for item in
                        list(elements)+[(0,0)]*(8-len(elements)))
    return struct.pack("<BBBI",*active,wait,budget)+records(a)+records(b)


class WorkerPipeCollectionRoundTests(unittest.TestCase):
    def test_native_order_shared_accounting_and_wait_followup(self):
        maximum = [(1,8192)] * 8
        blocked = [(2,0)]
        broken = [(4,0)]
        data = [(1,7)]
        frames = [
            make(14,data,data),
            make(13,data,data),
            make(6,data,[(255,65535)],wait=255),
            make(14,data,broken,wait=255),
            make(14,broken,data,wait=255),
            make(MAX,maximum,maximum),
            make(0,blocked,blocked,wait=0),
            make(0,blocked,blocked,wait=1),
            make(0,blocked,blocked,wait=2),
            make(0,blocked,blocked,wait=3),
            make(0,active=(0,0),wait=1),
            make(1,blocked,[],wait=1),
            make(1,[],blocked,wait=1),
            make(1,[(3,0)]*8,blocked,wait=0),
        ]
        rng = random.Random(0x221)
        for _ in range(240):
            def events():
                return [(kind, rng.randint(1,8192) if kind==1 else 0)
                        for kind in (rng.randrange(5) for _ in range(8))]
            frames.append(make(rng.choice([MAX,rng.randrange(19999)]),events(),events(),
                               active=(rng.randrange(2),rng.randrange(2)),wait=rng.randrange(4)))
        source = ORIGINAL.read_bytes()
        with tempfile.TemporaryDirectory(prefix="trnm-round-") as tmp:
            executable = build(Path(tmp), source)
            scripted = subprocess.check_output([executable], input=b"".join(frames),timeout=10)
            physical = subprocess.check_output([executable,"--pipes"],timeout=10)
        expected = [scripted[i:i+9] for i in range(0,len(scripted),9)]
        self.assertEqual(len(expected),len(frames))
        self.assertEqual(len(physical),64*4)
        for index in range(0,len(physical),64):
            frames.append(physical[index:index+55])
            expected.append(physical[index+55:index+64])
        self.assertEqual([x[0] for x in expected[:14]],[4,2,1,2,1,0,6,6,5,3,4,0,0,6])
        self.assertEqual([x[0] for x in expected[-4:]],[4,4,2,1])
        output, scratch = bytes([0xad])*13,bytes([0xeb])*23
        malformed = [(b"",output),(frames[0][:-1],output),(frames[0],output[:8]),
                     (make(MAX+1),output),(make(0,active=(2,0)),output),
                     (make(0,active=(0,2)),output),(make(1,wait=4),output),
                     (make(0,[(5,0)]),output),(make(0,[],[(1,0)]),output),
                     (make(MAX,[],[(1,8193)]),output),(make(0,[],[(2,1)]),output)]
        for backend in ("direct", "selfhost"):
            with NativeModule(S, byte_exports=("f0",), backend=backend) as module:
                cases = [(frame,output,scratch) for frame in frames]
                cases.extend((frame,out,scratch) for frame,out in malformed)
                actual = module.call_many([("f0",params) for params in cases])
                for index,(params,result) in enumerate(zip(cases,actual,strict=True)):
                    with self.subTest(backend=backend,index=index):
                        actual_result = result.require_returned()
                        good = index < len(expected)
                        self.assertEqual(actual_result.value,0 if good else 100)
                        want = expected[index]+output[9:] if good else params[1]
                        self.assertEqual(actual_result.arguments,[params[0],want,scratch])
                print(backend,module.artifact_sha256,"original",len(frames),
                      "including 4 physical child rounds; malformed",len(malformed),
                      "source",hashlib.sha256(source).hexdigest(),flush=True)
        self.assertEqual(ORIGINAL.read_bytes(),source)
