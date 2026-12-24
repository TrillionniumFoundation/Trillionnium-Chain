#!/usr/bin/env python3
"""Actual bounded original-call differential; both native backends, no owner activation."""
from pathlib import Path
import argparse,hashlib,itertools,json,random,struct,tempfile,sys,subprocess,os
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def run(original_root):
 original_root=Path(original_root).absolute()
 if original_root==ROOT or original_root.resolve()!=original_root:raise ValueError("separate immutable original root required")
 def git(*args):return subprocess.check_output(["git","-C",str(original_root),*args])
 if git("rev-parse","HEAD").decode().strip()!="37a69c71be77a5c253ab2247f7b4fa1f84b97aab" or git("rev-parse","HEAD^{tree}").decode().strip()!="0e3e58b771fbbe1d1f6df3d93277f738403b104e" or git("status","--porcelain","--untracked-files=all"):raise ValueError("exact untouched original Git parent required")
 original_ledger=original_root/"trillionnium/crates/trnm-sqlite-io-boundary/src/ledger.rs"
 if original_ledger.read_bytes()!=(ROOT/"trillionnium/crates/trnm-sqlite-io-boundary/src/ledger.rs").read_bytes():raise ValueError("original ledger bytes differ")
 sys.path.insert(0,str(ROOT))
 from hia.tests.native_support import NativeModule
 maximum=(1<<64)-1;cap=16*1024*1024
 water_values=(0,1,65535,65536,65537,maximum)
 endpoints=(0,1,65535,65536,65537,cap-1,cap,cap+1,maximum)
 rows=[]
 for i,(p,f,events,e,s) in enumerate(itertools.product((0,1),(0,1),(0,1016,1017,1024),endpoints,(0,1,2))):
  rows.append((p,f,events,(0,1,maximum-1,maximum)[i%4],(0,maximum-1,maximum)[i%3],e,s,water_values[i%len(water_values)] if s==1 else 0))
 rng=random.Random(372691)
 for i in range(2048):
  p,f,s=rng.randrange(2),rng.randrange(2),rng.randrange(3)
  rows.append((p,f,(0,1015,1016,1017,1024)[i%5],rng.getrandbits(64),rng.getrandbits(64),
   (rng.randrange(cap+1) if i%4 else rng.getrandbits(64)),s,rng.getrandbits(64) if s==1 else 0))
 raw=b"".join(struct.pack("<8Q",*x) for x in rows)
 # Separate Python import namespaces: the original locked Cargo helper must
 # use its untouched Git parent, while the actual new HIA compiler uses ROOT.
 code = '''
from pathlib import Path
import sys,tempfile
from hia.tests.test_sqlite_reservation_replay import original_adapter
from hia.tests.test_settlement_schema_read import execute
raw=sys.stdin.buffer.read()
with tempfile.TemporaryDirectory(prefix="trnm-reserve-growth-oracle-") as directory:
 original=original_adapter(Path(directory),adapter=Path(sys.argv[1]))
 sys.stdout.buffer.write(execute([original],input=raw,timeout=120).stdout)
'''
 env=dict(os.environ,PYTHONPATH=str(original_root),PYTHONDONTWRITEBYTECODE="1")
 result=subprocess.run([sys.executable,"-B","-c",code,str(HERE/"original_oracle.rs")],cwd=original_root,env=env,input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=300)
 expected=result.stdout
 assert len(expected)==len(rows)*56
 actions={str(k):0 for k in range(6)}
 for x in struct.iter_unpack("<7Q",expected):actions[str(x[2])]+=1
 assert all(actions.values()),actions
 malformed=[
 (bytes(63),56,100),(bytes(65),56,100),(bytes(64),55,102),
 (struct.pack("<8Q",2,0,0,0,0,0,0,0),56,100),
 (struct.pack("<8Q",0,2,0,0,0,0,0,0),56,100),
 (struct.pack("<8Q",0,0,0,0,0,0,3,0),56,100),
 (struct.pack("<8Q",0,0,0,0,0,0,0,1),56,100),
 (struct.pack("<8Q",2,0,0,0,0,0,0,0),55,102),
 ]
 receipts={}
 for backend in ("direct","selfhost"):
  with NativeModule(HERE/"step.hepta",byte_exports=("f0",),backend=backend) as native:
   observed=[]
   for start in range(0,len(rows),128):
    group=rows[start:start+128];args=[[struct.pack("<8Q",*x),b"\xa5"*72,b"\x4c"*16] for x in group]
    answers=native.call_many([("f0",a) for a in args],timeout=60)
    for i,(a,answer) in enumerate(zip(args,answers,strict=True)):
     want=expected[(start+i)*56:(start+i+1)*56];got=answer.require_returned()
     assert got.value==0 and got.arguments==[a[0],want+a[1][56:],a[2]],(backend,start+i,got.value)
     observed.append(got.arguments[1][:56])
   for inp,size,status in malformed:
    args=[inp,b"\x33"*size,b"\x91"*8]
    got=native.call("f0",args).require_returned()
    assert got.value==status and got.arguments==args,(backend,status)
   assert b"".join(observed)==expected
   receipts[backend]={"actual_original_cases":len(rows),"malformed_controls":len(malformed),"actual_output":identity(b"".join(observed))}
 result={"schema":"trnm.sqlite-reserve-growth-actual-original-differential.v1","status":"PASS_BOTH_NATIVE_BACKENDS_ORIGINAL_PLAN_ONLY","actual_original_input":identity(raw),"actual_original_output":identity(expected),"actual_action_counts":actions,"backends":receipts,"original_git_parent":"37a69c71be77a5c253ab2247f7b4fa1f84b97aab","actual_original_source":identity((ROOT/"trillionnium/crates/trnm-sqlite-io-boundary/src/ledger.rs").read_bytes()),"production_activation":False,"whole_node_qualified":False,"retirement_accepted":False}
 print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--original-root",required=True)
 run(parser.parse_args().original_root)
