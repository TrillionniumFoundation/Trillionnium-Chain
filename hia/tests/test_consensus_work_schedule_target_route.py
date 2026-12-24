"""Actual original checked schedule route differential; no history/PoW authority."""
import collections
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/consensus/work_schedule_target_route.hepta"
ADAPTER = ROOT / "hia/tests/rust_consensus_work_schedule_target_route_reference.rs"
ORIGINAL = ROOT / "trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs"
CANARY = bytes([0xA5]) * 208
SCRATCH = b"\x19\x7e\x00\xff\x31\x55\xa6\xcc"


def word(frame, offset, value):
    return frame[:offset] + struct.pack("<Q", value) + frame[offset+8:]


def get(frame, offset):
    return struct.unpack_from("<Q", frame, offset)[0]


def oracle(directory):
    rustc = os.environ.get("RUSTC", "rustc")
    cargo = os.environ.get("CARGO", "cargo")
    for tool, name in [(rustc, "rustc"), (cargo, "cargo")]:
        version = subprocess.check_output([tool, "--version"], text=True).split()
        assert version[:2] == [name, "1.95.0"], version
    target = Path(os.environ.get("CARGO_TARGET_DIR", str(directory / "target"))).resolve()
    result = subprocess.run([cargo, "build", "--locked", "--offline", "--manifest-path",
        str(ROOT / "trillionnium/Cargo.toml"), "-p", "trnm-pon-node", "--lib",
        "--target-dir", str(target), "--message-format=json"], check=True,
        stdout=subprocess.PIPE, timeout=2400, text=True)
    artifacts = {}
    for line in result.stdout.splitlines():
        row = json.loads(line)
        if row.get("reason") != "compiler-artifact":
            continue
        name = row["target"]["name"]
        if name in ("trnm_pon_node", "trnm_protocol"):
            matches = [Path(v) for v in row["filenames"] if v.endswith(".rlib")]
            assert len(matches) == 1
            assert row["features"] == (["default"] if name == "trnm_pon_node" else []), row["features"]
            assert name not in artifacts
            artifacts[name] = matches[0]
    assert set(artifacts) == {"trnm_pon_node", "trnm_protocol"}
    runner = directory / "target-route-oracle"
    command = [rustc, "--edition=2021", str(ADAPTER), "-L",
        "dependency=" + str(target / "debug/deps"), "-o", str(runner)]
    for name, artifact in artifacts.items():
        command += ["--extern", name + "=" + str(artifact)]
    subprocess.run(command, check=True, timeout=120)
    rows = []
    for line in subprocess.check_output([str(runner)], text=True, timeout=300).splitlines():
        frame, value = line.split()
        rows.append((bytes.fromhex(frame), bytes.fromhex(value)))
    counts = collections.Counter(get(value, 0) for _,value in rows)
    print("Original Rust source", hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(), flush=True)
    print("Original checked schedule tags", sorted(counts.items()), flush=True)
    assert set(counts) == {0,1,2,3,4,5}
    assert len(rows) == 1424
    assert max(get(frame,40) for frame,_ in rows) == 4096
    assert any(get(value,0)==4 and get(value,184)>0 for _,value in rows)
    assert any(get(value,0)==5 and get(value,144)>get(value,152) for _,value in rows)
    return rows


class WorkScheduleTargetRoute(unittest.TestCase):
    def test_original_both_backends(self):
        with tempfile.TemporaryDirectory(prefix="trnm-target-route-") as temp:
            rows = oracle(Path(temp))
            fixed = next(frame for frame,value in rows if get(value,0)==2 and get(frame,40)==1)
            anchored = next(frame for frame,value in rows if get(value,0)==5)
            cases = [(frame,CANARY,SCRATCH,0,value) for frame,value in rows]
            for frame in [b"", fixed[:-1], fixed+b"\x00", b"XX"+fixed[2:], word(fixed,40,4097)]:
                cases.append((frame,CANARY,SCRATCH,1,b""))
            for frame in [word(fixed,8,2),word(fixed,16,2),word(fixed,24,1),
                          word(fixed,32,0),word(fixed,48,0),word(anchored,24,0),word(anchored,56,0)]:
                cases.append((frame,CANARY,SCRATCH,3,b""))
            for length in [0,1,8,191]:
                cases.append((fixed,CANARY[:length],SCRATCH,2,b""))
            empty = word(fixed[:160],40,0)
            cases.append((empty,CANARY,SCRATCH,32,b""))
            cases.append((word(empty,8,0),CANARY,SCRATCH,0,bytes(192)))
            cases.append((word(fixed,192,2**64-1),CANARY,SCRATCH,33,b""))
            cases.append((word(fixed,192,4096),CANARY,SCRATCH,34,b""))
            absent = word(anchored[:240],40,1)
            absent = word(absent,192,get(absent,24)+1)
            cases.append((absent,CANARY,SCRATCH,35,b""))
            # Legacy boundary but its index is missing, or an impossible anchor height.
            legacy = word(word(word(absent,24,32),32,16),192,31)
            cases.append((legacy,CANARY,SCRATCH,32,b""))
            # At the first post-activation candidate the anchor is also the
            # parent. Mutating its height therefore hits the earlier horizon
            # check, not anchor-subtraction. Keep that compound refusal.
            compound_anchor = word(anchored,160+80*get(anchored,24)+32,4096)
            cases.append((compound_anchor,CANARY,SCRATCH,34,b""))
            later_anchor = next(frame for frame,value in rows
                                if get(value,0)==5 and get(frame,40)>get(frame,24)+1)
            malformed_anchor = word(later_anchor,160+80*get(later_anchor,24)+32,4096)
            cases.append((malformed_anchor,CANARY,SCRATCH,36,b""))
            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(SOURCE,byte_exports=("f0",),backend=backend) as native:
                    for i in range(0,len(cases),16):
                        batch=cases[i:i+16]
                        got=native.call_many([("f0",[frame,output,scratch]) for frame,output,scratch,_,_ in batch],timeout=60)
                        self.assertEqual(len(got),len(batch))
                        for actual,(frame,output,scratch,status,value) in zip(got,batch):
                            actual.require_returned()
                            self.assertEqual(actual.value,status)
                            self.assertEqual(actual.arguments,[frame,value+output[len(value):],scratch])
                    print(backend,len(cases),"cases PASS", "artifact",native.artifact_sha256,flush=True)


if __name__ == "__main__":
    unittest.main()
