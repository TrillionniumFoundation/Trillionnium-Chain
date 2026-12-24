"""Actual original complete checked receipt and incremental anchor append differential."""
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

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/"hia/src/consensus/work_schedule_anchor_append.hepta"
ADAPTER=ROOT/"hia/tests/rust_consensus_work_schedule_anchor_append_reference.rs"
ORIGINAL=ROOT/"trillionnium/crates/trnm-pon-node/src/research_work_schedule.rs"
CANARY=bytes([0xa5])*416
SCRATCH=b"\x19\x7e\x00\xff\x31\x55\xa6\xcc"


def get(frame,offset):
    return struct.unpack_from("<Q",frame,offset)[0]


def word(frame,offset,value):
    return frame[:offset]+struct.pack("<Q",value)+frame[offset+8:]


def flip(frame,offset):
    return frame[:offset]+bytes([frame[offset]^1])+frame[offset+1:]


def oracle(directory):
    rustc=os.environ.get("RUSTC","rustc");cargo=os.environ.get("CARGO","cargo")
    for tool,name in [(rustc,"rustc"),(cargo,"cargo")]:
        assert subprocess.check_output([tool,"--version"],text=True).split()[:2]==[name,"1.95.0"]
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
    runner=directory/"anchor-append-oracle"
    command=[rustc,"--edition=2021",str(ADAPTER),"-L","dependency="+str(target/"debug/deps"),"-o",str(runner)]
    for name,artifact in artifacts.items():command+=["--extern",name+"="+str(artifact)]
    subprocess.run(command,check=True,timeout=300)
    rows=[]
    for line in subprocess.check_output([str(runner),str(directory)],text=True,timeout=600).splitlines():
        kind,frame,value=line.split()
        rows.append((kind,bytes.fromhex(frame),bytes.fromhex(value)))
    kinds=collections.Counter(kind for kind,_,_ in rows)
    assert kinds=={"P":39,"G":39,"p":2,"g":2},kinds
    transitions=collections.Counter()
    for kind,frame,value in rows:
        assert len(frame)==496 and len(value)==400
        policy,activation,prior,height=get(frame,8),get(frame,16),get(frame,24),get(frame,136)
        if policy==0:transition="fixed"
        elif height<activation:transition="before"
        elif height==activation:transition="create"
        else:transition="retain"
        transitions[transition]+=1
        assert get(value,0)==int(transition in ("create","retain"))
        if transition=="retain":assert value[8:120]==frame[224:336]
    assert set(transitions)=={"fixed","before","create","retain"}
    print("Original Rust source",hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(),flush=True)
    print("Actual original packet receipts",sorted(kinds.items()),"transitions",sorted(transitions.items()),flush=True)
    return rows


class WorkScheduleAnchorAppend(unittest.TestCase):
    def test_original_both_backends(self):
        with tempfile.TemporaryDirectory(prefix="trnm-anchor-append-") as temp:
            rows=oracle(Path(temp))
            cases=[(frame,CANARY,SCRATCH,0,value) for _,frame,value in rows]
            fixed=next(frame for _,frame,_ in rows if get(frame,8)==0)
            before=next(frame for _,frame,_ in rows if get(frame,8)==1 and get(frame,136)<get(frame,16))
            created=next(frame for _,frame,_ in rows if get(frame,8)==1 and get(frame,136)==get(frame,16))
            retained=next(frame for _,frame,_ in rows if get(frame,24)==1)
            for frame in [b"",fixed[:-1],fixed+b"\x00",b"XX"+fixed[2:]]:
                cases.append((frame,CANARY,SCRATCH,1,b""))
            for length in [0,1,399]:
                cases.append((fixed,CANARY[:length],SCRATCH,2,b""))
            for frame in [word(fixed,8,2),word(fixed,16,1),word(created,16,0),
                          word(created,16,4096),word(fixed,24,2),word(fixed,32,0),
                          word(fixed,32,3),word(fixed,136,0),word(fixed,136,4097)]:
                cases.append((frame,CANARY,SCRATCH,3,b""))
            for frame in [flip(fixed,72),flip(fixed,184)]:
                cases.append((frame,CANARY,SCRATCH,4,b""))
            for frame in [word(fixed,24,1),word(before,24,1),word(created,24,1),
                          word(retained,24,0),flip(fixed,224),
                          flip(retained,224),word(retained,288,0)]:
                cases.append((frame,CANARY,SCRATCH,5,b""))
            cases.append((flip(word(fixed,8,2),72),CANARY,SCRATCH,3,b""))
            cases.append((flip(word(retained,24,0),72),CANARY,SCRATCH,4,b""))
            assert len(cases)==109
            for backend in ("direct","selfhost"):
                with self.subTest(backend=backend),NativeModule(SOURCE,byte_exports=("f0",),backend=backend) as native:
                    for i in range(0,len(cases),16):
                        batch=cases[i:i+16]
                        actual=native.call_many([("f0",[frame,output,scratch]) for frame,output,scratch,_,_ in batch],timeout=60)
                        self.assertEqual(len(actual),len(batch))
                        for got,(frame,output,scratch,status,value) in zip(actual,batch):
                            got.require_returned();self.assertEqual(got.value,status)
                            self.assertEqual(got.arguments,[frame,value+output[len(value):],scratch])
                    print(backend,len(cases),"cases PASS","artifact",native.artifact_sha256,flush=True)


if __name__=="__main__":
    unittest.main()
