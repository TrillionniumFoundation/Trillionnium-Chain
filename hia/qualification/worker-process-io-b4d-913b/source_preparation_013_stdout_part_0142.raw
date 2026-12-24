"""Actual checked chronological timestamp-window and ancestor maximum differential."""
import collections
import hashlib
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/"hia/src/consensus/work_schedule_window_append.hepta"
ADAPTER=ROOT/"hia/tests/rust_consensus_work_schedule_window_append_reference.rs"
ORIGINAL=ROOT/"trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs"
CANARY=bytes([0xa5])*128
SCRATCH=b"\x19\x7e\x00\xff\x31\x55\xa6\xcc"
MAX=2**64-1


def get(frame,offset):
    return struct.unpack_from("<Q",frame,offset)[0]


def word(frame,offset,value):
    return frame[:offset]+struct.pack("<Q",value)+frame[offset+8:]


def make(prior,maximum,accepted):
    return b"NWSW0001"+struct.pack("<14Q",len(prior),maximum,accepted,*prior,*([0]*(11-len(prior))))


def projection(prior,maximum,accepted):
    window=(prior+[accepted])[-11:]
    return struct.pack("<14Q",len(window),sorted(window)[len(window)//2],max(maximum,accepted),*window,*([0]*(11-len(window))))


def oracle(directory):
    rustc=os.environ.get("RUSTC","rustc");cargo=os.environ.get("CARGO","cargo")
    for tool,name in [(rustc,"rustc"),(cargo,"cargo")]:
        version=subprocess.check_output([tool,"--version"],text=True).split()
        assert version[:2]==[name,"1.95.0"],version
    target=Path(os.environ.get("CARGO_TARGET_DIR",str(directory/"target"))).resolve()
    result=subprocess.run([cargo,"build","--locked","--offline","--manifest-path",str(ROOT/"trillionnium/Cargo.toml"),
        "-p","trnm-pon-node","--lib","--target-dir",str(target),"--message-format=json"],
        check=True,stdout=subprocess.PIPE,timeout=2400,text=True)
    artifacts={}
    for line in result.stdout.splitlines():
        artifact=json.loads(line)
        if artifact.get("reason")!="compiler-artifact":continue
        name=artifact["target"]["name"]
        if name in ("trnm_pon_node","trnm_protocol","trnm_mvcc_fee"):
            matches=[Path(v) for v in artifact["filenames"] if v.endswith(".rlib")]
            assert len(matches)==1 and name not in artifacts
            if name=="trnm_pon_node":assert artifact["features"]==["default"],artifact["features"]
            if name=="trnm_protocol":assert artifact["features"]==[],artifact["features"]
            artifacts[name]=matches[0]
    assert set(artifacts)=={"trnm_pon_node","trnm_protocol","trnm_mvcc_fee"}
    runner=directory/"window-append-oracle"
    command=[rustc,"--edition=2021",str(ADAPTER),"-L","dependency="+str(target/"debug/deps"),"-o",str(runner)]
    for name,artifact in artifacts.items():command+=["--extern",name+"="+str(artifact)]
    subprocess.run(command,check=True,timeout=300)
    rows=[]
    for line in subprocess.check_output([str(runner),str(directory)],text=True,timeout=300).splitlines():
        kind,frame,value=line.split()
        rows.append((kind,bytes.fromhex(frame),bytes.fromhex(value)))
    kinds=collections.Counter(kind for kind,_,_ in rows)
    assert kinds=={"S":630,"P":13,"G":13},kinds
    assert {get(frame,8) for _,frame,_ in rows}==set(range(1,12))
    assert any(get(value,16)>max(get(value,24+8*i) for i in range(get(value,0))) for _,_,value in rows)
    assert any(get(frame,24)<get(frame,32+8*(get(frame,8)-1)) for _,frame,_ in rows)
    print("Original Rust source",hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(),flush=True)
    print("Original checked synthetic and real packet contexts",sorted(kinds.items()),flush=True)
    return rows


class WorkScheduleWindowAppend(unittest.TestCase):
    def test_original_both_backends(self):
        with tempfile.TemporaryDirectory(prefix="trnm-window-append-") as temp:
            rows=oracle(Path(temp))
            cases=[(frame,CANARY,SCRATCH,0,value) for _,frame,value in rows]
            raw=random.Random(0x57534d54)
            extremes=[0,1,2,2**32,2**63,MAX-1,MAX]
            for n in range(1,12):
                for i in range(20):
                    prior=[raw.choice(extremes) if i%2 else raw.getrandbits(64) for _ in range(n)]
                    maximum=max(max(prior),raw.choice(extremes))
                    accepted=raw.choice(extremes)
                    cases.append((make(prior,maximum,accepted),CANARY,SCRATCH,0,projection(prior,maximum,accepted)))
            valid=make([7],7,6)
            for frame in [b"",valid[:-1],valid+b"\x00",b"XX"+valid[2:]]:
                cases.append((frame,CANARY,SCRATCH,1,b""))
            for length in [0,1,111]:
                cases.append((valid,CANARY[:length],SCRATCH,2,b""))
            for count in [0,12,MAX]:
                cases.append((word(valid,8,count),CANARY,SCRATCH,3,b""))
            padded=word(valid,40,1)
            cases.append((padded,CANARY,SCRATCH,4,b""))
            cases.append((word(valid,16,6),CANARY,SCRATCH,5,b""))
            cases.append((word(padded,16,6),CANARY,SCRATCH,5,b""))
            assert len(cases)==889
            for backend in ("direct","selfhost"):
                with self.subTest(backend=backend),NativeModule(SOURCE,byte_exports=("f0",),backend=backend) as native:
                    for i in range(0,len(cases),32):
                        batch=cases[i:i+32]
                        results=native.call_many([("f0",[frame,output,scratch]) for frame,output,scratch,_,_ in batch],timeout=60)
                        self.assertEqual(len(results),len(batch))
                        for actual,(frame,output,scratch,status,value) in zip(results,batch):
                            actual.require_returned();self.assertEqual(actual.value,status)
                            self.assertEqual(actual.arguments,[frame,value+output[len(value):],scratch])
                    print(backend,len(cases),"cases PASS","artifact",native.artifact_sha256,flush=True)


if __name__=="__main__":
    unittest.main()
