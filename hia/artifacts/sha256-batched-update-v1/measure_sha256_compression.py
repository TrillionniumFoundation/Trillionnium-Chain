"""Isolate same original SHA compression+bulk block-copy cost, no digest authority."""
from sha256_batched_differential import Native, Guarded, variants, sample, w, sha, BACKENDS, ROOT
import os,time,json,statistics,math
data=sample(67*65536)
raw_frames=[Guarded(b"\0"+w(len(data)))]+[Guarded(b"\1"+data[i:i+65536]) for i in range(0,len(data),65536)]
block_frames=[Guarded(b"")]+[Guarded(data[i:i+65536]) for i in range(0,len(data),65536)]
records=[]
compress={b:Native("original","compression",b) for b in BACKENDS}
aff=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(aff)})
def run(module,frames):
    state=Guarded(b"\xc7"*1247);out=Guarded(b"\xa5"*39)
    start_cpu=time.process_time_ns();start=time.monotonic_ns()
    for frame in frames:assert module.f(frame.ptr,frame.n,out.ptr,out.n,state.ptr,state.n)==0
    wall=time.monotonic_ns()-start;cpu=time.process_time_ns()-start_cpu
    assert out.read()==b"\xa5"*39
    return state.read(),cpu,wall
try:
    for rep in range(5):
        for backend in BACKENDS:
            pair=[("batched_update",variants["batched",backend]["raw"],raw_frames),
                  ("compression_only",compress[backend],block_frames)]
            if rep%2:pair.reverse()
            states={}
            for role,module,frames in pair:
                st,cpu,wall=run(module,frames);states[role]=st
                records.append(dict(rep=rep,backend=backend,role=role,cpu_ns=cpu,wall_ns=wall))
            a,b=states["batched_update"],states["compression_only"]
            # Exact original chaining words, K/W schedule, last message block,
            # untouched digest/flags/outer tails. Length and owner marker differ
            # by design; this is not a digest authority or owner replacement.
            assert a[:1088]==b[:1088]
            assert a[1104:1208]==b[1104:1208]
            assert a[1224:]==b[1224:]
    for frame in raw_frames+block_frames:assert frame.read()==frame.data
finally:
    os.sched_setaffinity(0,aff)
    for m in compress.values():m.close()
    for modules in variants.values():
        for m in modules.values():m.close()
summary={}
for backend in BACKENDS:
 for role in ("batched_update","compression_only"):
  v=[r["cpu_ns"] for r in records if r["backend"]==backend and r["role"]==role]
  summary[f"{backend}/{role}"]=dict(cpu_p50_ns=statistics.median(v),cpu_min_ns=min(v),cpu_max_ns=max(v))
result=dict(schema="trnm.sha256.original-compression-cost-decomposition.v1",input_bytes=len(data),blocks=len(data)//64,updates=67,
            same_public_data_sha256=sha(data),same_chaining_schedule_block_bytes=True,
            no_finalization_or_digest_authority=True,production_activation=False,summary=summary,records=records)
(ROOT/"compression-cost.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k!="records"},sort_keys=True))
