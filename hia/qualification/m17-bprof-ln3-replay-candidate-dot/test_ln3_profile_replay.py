"""Exact ordinary BPRO profile output and complete scratch differential."""
from pathlib import Path
import hashlib,json,os,struct
from hia.tests.native_support import NativeModule
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ["TRNM_M17_LN3_EVIDENCE"])
PRIOR=Path(os.environ["TRNM_M17_PROFILE_PRIOR"])
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def run():
    old=ROOT/"hia/src/bench/profile.hepta"
    new=ROOT/"hia/src/experimental/bench_profile_ln3_replay_v1.hepta"
    point=(PRIOR/"public-profile-inputs.txt").read_bytes()
    oracle=(PRIOR/"profile-stage-results.txt").read_bytes()
    assert ident(point)["sha256"]=="04ea5c7bf5a558101f6a989f85ce2867f63e4d82f03dd89761737334ea864974"
    assert ident(oracle)["sha256"]=="9f5746e0ce2faab78c93ab2449e502837446e04f5127b1ce63d2c303fc3f9bc6"
    inputs=[b"BPRO0001"+struct.pack("<17Q",*(int(x,16) for x in line.split())) for line in point.decode().splitlines()]
    wants=[[] for _ in inputs]
    for line in oracle.decode().splitlines():
        row,field,ref,native,reftext,nativetext=line.split("|")
        row,field=int(row),int(field)
        assert ref==native and reftext==nativetext and field==len(wants[row])
        wants[row].append(int(ref,16))
    assert len(inputs)==233 and all(len(row)==51 for row in wants)
    expected=[b"BPROOUT1"+struct.pack("<51Q",*row) for row in wants]
    patterns=[b"\0"*2065,b"\xff"*2065,b"\xa5"*2065,bytes((i*37+19)&255 for i in range(2065))]
    out=b"\xc3"*433
    calls=[("f0",[inp,out,scratch]) for inp in inputs for scratch in patterns]
    frame=inputs[1]
    refusals=[("f0",[inp,o,s],status) for inp,o,s,status in ((frame[:-1],out,patterns[0],1),(frame+b"\0",out,patterns[1],1),(b"XXXX0001"+frame[8:],out,patterns[2],2),(frame,out[:415],patterns[3],100),(frame,out,patterns[0][:2047],100),(frame,out[:415],patterns[1][:2047],100))]
    roles={}
    for backend in ("direct","selfhost"):
        with NativeModule(old,backend=backend,byte_exports=("f0",)) as a,NativeModule(new,backend=backend,byte_exports=("f0",)) as b:
            digest=hashlib.sha256();count=0
            for start in range(0,len(calls),16):
                batch=calls[start:start+16]
                left=a.call_many(batch,timeout=60);right=b.call_many(batch,timeout=60)
                assert len(left)==len(right)==len(batch)
                for j,(x,y) in enumerate(zip(left,right)):
                    x.require_returned();y.require_returned()
                    index=start+j
                    assert x.value==y.value==0,(backend,index)
                    assert x.arguments==y.arguments,(backend,index,"complete output/scratch mismatch")
                    i,o,s=x.arguments
                    assert i==batch[j][1][0] and o[:416]==expected[index//4] and o[416:]==out[416:]
                    assert s[1160:]==batch[j][1][2][1160:]
                    digest.update(i);digest.update(o);digest.update(s);count+=1
            for f,args,status in refusals:
                x=a.call(f,args).require_returned();y=b.call(f,args).require_returned()
                assert x.value==y.value==status and x.arguments==y.arguments==args
            roles[backend]={"original_artifact_sha256":a.artifact_sha256,"candidate_artifact_sha256":b.artifact_sha256,"complete_profile_calls":count,"refusals":len(refusals),"full_input_output_scratch_concatenation_sha256":digest.hexdigest()}
            print(backend,count,len(refusals),digest.hexdigest(),flush=True)
    assert roles["direct"]["full_input_output_scratch_concatenation_sha256"]==roles["selfhost"]["full_input_output_scratch_concatenation_sha256"]
    document={"schema":"trnm.m17.bprof-ln3-replay-ordinary-parity.v1","status":"PASS_COMPLETE_ORIGINAL_AND_CANDIDATE_NATIVE_AND_PRIOR_RUST_OUTPUT","original":ident(old.read_bytes()),"candidate":ident(new.read_bytes()),"approved_prior_input":ident(point),"approved_prior_rust_native_formatted_parity":ident(oracle),"profile_rows":233,"raw_fields":51,"scratch_patterns":4,"complete_scratch_bytes_per_call":2065,"complete_output_bytes_per_call":433,"roles":roles,"production_activation":False,"stock_compiler_changed":False}
    p=OUT/"profile-ln3-replay-parity.json";p.write_text(json.dumps(document,sort_keys=True,indent=2)+"\n");print(ident(p.read_bytes()))
if __name__=="__main__":run()
