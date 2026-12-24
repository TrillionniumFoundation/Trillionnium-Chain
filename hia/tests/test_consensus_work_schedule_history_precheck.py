"""Differential historical precheck against the locked original Rust crate."""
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
SOURCE = ROOT / "hia/src/consensus/work_schedule_history_precheck.hepta"
ADAPTER = ROOT / "hia/tests/rust_consensus_work_schedule_history_precheck_reference.rs"
ORIGINAL = ROOT / "trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs"
CANARY = bytes([0xA5]) * 24
SCRATCH = b"\x19\x7e\x00\xff"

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
        stdout=subprocess.PIPE, timeout=1800, text=True)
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
    runner = directory / "historical-oracle"
    command = [rustc, "--edition=2021", str(ADAPTER), "-L",
        "dependency=" + str(target / "debug/deps"), "-o", str(runner)]
    for name, artifact in artifacts.items():
        command += ["--extern", name + "=" + str(artifact)]
    subprocess.run(command, check=True, timeout=120)
    rows = []
    for line in subprocess.check_output([str(runner)], text=True, timeout=120).splitlines():
        frame, code, value = line.split()
        rows.append((bytes.fromhex(frame), int(code), b"" if value == "-" else bytes.fromhex(value)))
    print("Original Rust source", hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(), flush=True)
    print("Original Rust differential statuses", sorted(collections.Counter(code for _,code,_ in rows).items()), flush=True)
    assert set(code for _, code, _ in rows) == {0,32,33,34,35,36,37}
    assert any(code == 0 and struct.unpack("<QQ",value)[0] < struct.unpack("<QQ",value)[1]
               for _, code, value in rows)
    return rows


class WorkScheduleHistoryPrecheck(unittest.TestCase):
    def test_original_both_backends(self):
        with tempfile.TemporaryDirectory(prefix="trnm-history-precheck-") as temp:
            rows = oracle(Path(temp))
            valid = next(frame for frame,code,_ in rows if code == 0)
            invalid = next(frame for frame,code,_ in rows if code == 32)
            cases = [(frame,CANARY,SCRATCH,code,value) for frame,code,value in rows]
            for frame in [b"", valid[:-1], valid+b"\x00", b"XX"+valid[2:],
                          valid[:176]+struct.pack("<Q",2)+valid[184:],
                          valid[:184]+struct.pack("<Q",4096)+valid[192:]]:
                cases.append((frame,CANARY,SCRATCH,1,b""))
            for length in range(16):
                cases.append((valid,CANARY[:length],b"",2,b""))
                cases.append((invalid,CANARY[:length],b"",32,b""))
            # A malformed projected context is not a Rust-constructed checked
            # context, but still must be safely refused without overflowing.
            cases.append((valid[:136]+struct.pack("<Q",2**64-1)+valid[144:],CANARY,b"",34,b""))
            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                    for i in range(0,len(cases),64):
                        batch = cases[i:i+64]
                        got = native.call_many([("f0",[frame,output,scratch]) for frame,output,scratch,_,_ in batch], timeout=60)
                        self.assertEqual(len(got),len(batch))
                        for actual,(frame,output,scratch,status,value) in zip(got,batch):
                            actual.require_returned()
                            self.assertEqual(actual.value,status)
                            self.assertEqual(actual.arguments,[frame,value+output[len(value):],scratch])
                    print(backend, len(cases), "cases PASS", flush=True)

if __name__ == "__main__":
    unittest.main()
