"""Complete ordinary profile backing-image differential, exact combined BLOG helper closure."""
from pathlib import Path
import hashlib,json,os,struct
from hia.tests.native_support import NativeModule
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ["TRNM_M17_CO_EVIDENCE"])
PRIOR=Path(os.environ["TRNM_M17_PROFILE_PRIOR"])
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def main():
    roles={"original":ROOT/"hia/src/bench/profile.hepta","ln3":ROOT/"hia/src/experimental/bench_profile_ln3_replay_v1.hepta","combined":ROOT/"hia/src/experimental/bench_profile_ln3_combined_blog_v1.hepta"}
    point=(PRIOR/"public-profile-inputs.txt").read_bytes();oracle=(PRIOR/"profile-stage-results.txt").read_bytes()
    assert ident(point)["sha256"]=="04ea5c7bf5a558101f6a989f85ce2867f63e4d82f03dd89761737334ea864974"
    assert ident(oracle)["sha256"]=="9f5746e0ce2faab78c93ab2449e502837446e04f5127b1ce63d2c303fc3f9bc6"
    source=[[int(x,16) for x in line.split()] for line in point.decode().splitlines()];assert len(source)==233
    expected=[[] for _ in source]
    for line in oracle.decode().splitlines():
        row,i,ref,native,reftext,nativetext=line.split("|");row,i=int(row),int(i)
        assert ref==native and reftext==nativetext and i==len(expected[row]);expected[row].append(int(ref,16))
    assert all(len(r)==51 for r in expected)
    def hits(row):
        a,b,c=(row[i] for i in (12,14,16));return int(a==b!=0)+int(b==c!=0)
    hist={i:sum(hits(r)==i for r in source) for i in range(3)};assert hist=={0:189,1:18,2:26}
    U=(1<<64)-1
    weights=set()
    for w in (1,2,3,(1<<53)-1,1<<53,(1<<53)+1,U//3,U//2):
        for c in (0,1,U-2*w):
            if 2*w+c<=U:
                weights.add((w,w,c));weights.add((c,w,w));weights.add((w,c,w))
    weights.update(((0,0,0),(0,0,1),(1,0,0),(1,0,1),(U,0,0),(0,U,0),(0,0,U)))
    extra=[]
    for w in sorted(weights):
        row=[0]*17
        for i,value in zip((12,14,16),w):row[i]=value
        extra.append(row)
    rows=source+extra;patterns=[b"\0"*2065,b"\xff"*2065,b"\xa5"*2065,bytes((i*37+19)&255 for i in range(2065))]
    initial=b"\xc3"*433
    inputs=[b"BPRO0001"+struct.pack("<17Q",*r) for r in rows]
    calls=[("f0",[inp,initial,scratch]) for inp in inputs for scratch in patterns]
    frame=b"BPRO0001"+struct.pack("<17Q",*([0]*17));output,work=416,2048
    variants=[(frame[:n],output,work,1) for n in range(len(frame))]
    variants += [(frame+b"x",output,work,1),(b"X"+frame[1:],output,work,2)]
    variants += [(frame,n,work,100) for n in (0,1,7,output-1)]
    variants += [(frame,output,n,100) for n in (0,1,127,work-1)]
    refusals=[("f0",[raw,b"\xa5"*a,b"\xc3"*b]) for raw,a,b,_ in variants];assert len(refusals)==154
    records={}
    for backend in ("direct","selfhost"):
        with NativeModule(roles["original"],backend=backend,byte_exports=("f0",)) as a,NativeModule(roles["ln3"],backend=backend,byte_exports=("f0",)) as b,NativeModule(roles["combined"],backend=backend,byte_exports=("f0",)) as c:
            digest=hashlib.sha256();count=0
            for start in range(0,len(calls),16):
                batch=calls[start:start+16];left=a.call_many(batch,timeout=60);middle=b.call_many(batch,timeout=60);right=c.call_many(batch,timeout=60)
                assert len(left)==len(middle)==len(right)==len(batch)
                for j,(x,y,z) in enumerate(zip(left,middle,right)):
                    for r in (x,y,z):r.require_returned()
                    index=start+j;row=index//4
                    assert x.value==y.value==z.value==0 and x.arguments==y.arguments==z.arguments,(backend,index)
                    i,o,s=z.arguments
                    assert i==batch[j][1][0] and o[:8]==b"BPROOUT1" and o[416:]==initial[416:] and s[1160:]==batch[j][1][2][1160:]
                    if row<len(source):assert o[8:416]==struct.pack("<51Q",*expected[row])
                    digest.update(i);digest.update(o);digest.update(s);count+=1
            for start in range(0,len(refusals),32):
                batch=refusals[start:start+32];left=a.call_many(batch,timeout=60);middle=b.call_many(batch,timeout=60);right=c.call_many(batch,timeout=60)
                for j,(x,y,z) in enumerate(zip(left,middle,right)):
                    for r in (x,y,z):r.require_returned()
                    assert x.value==y.value==z.value==variants[start+j][3] and x.arguments==y.arguments==z.arguments==batch[j][1]
            records[backend]={"complete_three_role_rows":count,"refusals":154,"original_artifact_sha256":a.artifact_sha256,"prior_ln3_artifact_sha256":b.artifact_sha256,"candidate_artifact_sha256":c.artifact_sha256,"all_full_buffers_sha256":digest.hexdigest()}
            print(backend,json.dumps(records[backend],sort_keys=True),flush=True)
    assert records["direct"]["all_full_buffers_sha256"]==records["selfhost"]["all_full_buffers_sha256"]
    d={"schema":"trnm.m17.bprof-combined-blog-complete-parity.v1","status":"PASS_THREE_ROLE_COMPLETE_OUTPUT_SCRATCH_AND_REFUSALS","original_public_rows":233,"additional_generic_boundary_rows":len(extra),"scratch_patterns":4,"full_input_bytes":144,"full_output_bytes":433,"full_scratch_bytes":2065,"same_count_positive_adjacent_histogram":hist,"expected_raw_and_formatted_reference":ident(oracle),"roles":records,"source":{k:ident(p.read_bytes()) for k,p in roles.items()},"production_activation":False}
    p=OUT/"complete-parity.json";p.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n");print(ident(p.read_bytes()))
if __name__=="__main__":main()
