"""Actual complete ordinary original/R3/combined BLOG report paired cohort."""
import os,hashlib,json,subprocess,resource,time,statistics,itertools
from pathlib import Path
OUT=Path(os.environ["TRNM_M17_ACTIVE_EVIDENCE"])
A=Path(os.environ["TRNM_M17_ACTIVE_CANDIDATE_ROOT"])
B=Path(os.environ["TRNM_M17_ACTIVE_BASELINE_ROOT"])
assert len(os.fsencode(A))==len(os.fsencode(B))
BINARY={"original":OUT/"R3-release-target/release/trnm-bench","R3":OUT/"R3-release-target/release/trnm-bench","candidate":OUT/"candidate-release-target/release/trnm-bench"}
ROOT={"original":B,"R3":B,"candidate":A}
ENV="TRNM_BENCH_PROFILE_EPOCH_TEXT_PROFILE"
SELECTOR="selfhost-linux-x64-report-v1"
DYNAMIC={"elapsed_ms","profile.report.capture_started_at_epoch","profile.report.capture_started_at_iso","profile.report.capture_stamp","profile.report.capture_stamp_epoch","profile.report.elapsed_ms","profile.report.path","profile.report.artifact_basename"}
WORKLOADS=list(itertools.product(("classic","mixed","hot-streak"),("original","footprint-desc","write-first","write-last","hot-bucket-interleave","auto-adaptive","aggressive-greedy"),(("65","0"),("513","1"))))
def identity(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def call(role,work):
    w,s,(n,repeats)=work
    args=["--txs",n,"--keys","9","--workload",w,"--strategy",s,"--read-fanout","4","--write-every","3","--determinism-repeats",repeats,"--profile"]
    clean={k:v for k,v in os.environ.items() if k!=ENV and not k.startswith(("TRNM_AGGR_","TRNM_AUTO_","TRNM_HOT_"))}
    if role!="original":clean[ENV]=SELECTOR
    begin=resource.getrusage(resource.RUSAGE_CHILDREN)
    now=time.perf_counter_ns()
    r=subprocess.run([str(BINARY[role]),*args],cwd=ROOT[role],env=clean,capture_output=True,timeout=30)
    wall=time.perf_counter_ns()-now
    end=resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu=round(((end.ru_utime-begin.ru_utime)+(end.ru_stime-begin.ru_stime))*1e9)
    assert r.returncode==0 and not r.stderr,(role,work,r.returncode,r.stderr)
    stdout=r.stdout.decode("utf-8");fields={}
    for l in stdout.splitlines():
        if "=" not in l:continue
        k,v=l.split("=",1);assert k not in fields,(role,k);fields[k]=v
    assert "profile.report.persist_error" not in fields
    assert fields["profile.report.elapsed_ms"]==fields["elapsed_ms"]
    assert fields["profile.report.capture_stamp"]==fields["profile.report.capture_started_at_epoch"]==fields["profile.report.capture_stamp_epoch"]
    epoch=int(fields["profile.report.capture_started_at_epoch"]);name=f"executor-profile-summary-{epoch}.txt"
    assert fields["profile.report.artifact_basename"]==name
    path=(ROOT[role]/"trillionnium/run/bench"/name).resolve(strict=True)
    assert path==Path(fields["profile.report.path"])
    lines=extent=0
    for _ in range(12):
        expected=(stdout+f"profile.report.output_line_count={lines}\nprofile.report.output_bytes={extent}\n").encode("utf-8")
        calc=(len(expected.splitlines()),len(expected))
        if calc==(lines,extent):break
        lines,extent=calc
    else:raise AssertionError("original fixedpoint did not converge")
    # Exact original current report readback before next process can overwrite
    # a same-epoch artifact, with all live dynamic fields untouched.
    actual=path.read_bytes();assert actual==expected,(role,work)
    stable={k:v for k,v in fields.items() if k not in DYNAMIC}
    return stable,{"cpu_ns":cpu,"wall_ns":wall,"stdout":identity(r.stdout),"stderr":identity(r.stderr),"persisted":identity(actual),"stable":identity(json.dumps(stable,sort_keys=True,separators=(",",":")).encode()),"line_count":lines,"output_bytes":extent,"dynamic_source_path_extent":len(os.fsencode(path))}
def percentile(a,p):
    a=sorted(a);i=(len(a)-1)*p;j=int(i)
    return a[j]+(a[min(j+1,len(a)-1)]-a[j])*(i-j)
def compare(rows,x,y,field):
    a=[r["arms"][x][field] for r in rows];b=[r["arms"][y][field] for r in rows]
    d=[j-i for i,j in zip(a,b)];q=[j/i for i,j in zip(a,b)]
    def stats(v):return {"min":min(v),"p50":percentile(v,.5),"p95":percentile(v,.95),"p99":percentile(v,.99),"max":max(v)}
    return {"baseline":stats(a),"candidate":stats(b),"paired_delta":stats(d),"candidate_over_baseline":stats(q),"slower":sum(j>i for i,j in zip(a,b)),"equal":sum(j==i for i,j in zip(a,b))}
def main():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    roles=("original","R3","candidate");rows=[];position={r:[0,0,0] for r in roles}
    assert len(WORKLOADS)==42
    for repeat in range(3):
        for i,w in enumerate(WORKLOADS):
            shift=(repeat+i)%3;order=roles[shift:]+roles[:shift];arms={};stable=None
            for pos,role in enumerate(order):
                got,arm=call(role,w)
                if stable is None:stable=got
                else:assert stable==got,(role,w,sorted(k for k in stable.keys()|got.keys() if stable.get(k)!=got.get(k)))
                arms[role]=arm;position[role][pos]+=1
            assert len({a["dynamic_source_path_extent"] for a in arms.values()})==1
            assert len({a["line_count"] for a in arms.values()})==1
            stage_weights=[int(stable["profile.stage_"+stage+"_hits"]) for stage in ("ww","wr","rw")]
            assert sum(stage_weights)==int(stable["profile.attributed_retry_hits"])
            rows.append({"repeat":repeat,"index":i,"workload":w[0],"strategy":w[1],"n":w[2][0],"determinism_repeats":w[2][1],"order":order,"arms":arms,"actual_public_stage_weights":stage_weights,"positive_stage_weights":sum(v>0 for v in stage_weights)})
        print("complete repeat",repeat,"groups",len(rows),flush=True)
    assert len(rows)==126 and all(v==[42,42,42] for v in position.values())
    report={"schema":"trnm.m17.bprof-combined-blog-current88-matched-complete-report.v1","status":"PASS_ACTUAL_EXACT_ORIGINAL_FIXEDPOINT_AND_STABLE_FIELDS","workload_count":42,"actual_triplets":126,"actual_processes":378,"all_stable_fields_equal":True,"all_original_persisted_fixedpoints_exact":True,"same_root_path_byte_extent":True,"same_report_line_count_each_triplet":True,"all_zero_exit_empty_stderr":True,"positions":position,"binary_identities":{r:identity(BINARY[r].read_bytes()) for r in roles},"pairs":{f"{y}_vs_{x}":{field:compare(rows,x,y,field) for field in ("cpu_ns","wall_ns")} for x,y in (("original","R3"),("original","candidate"),("R3","candidate"))},"rows":rows,"production_activation":False,"no_significance_claim":True}
    report["actual_public_stage_weight_strata"]={str(k):{"triplets":len(group),"candidate_vs_R3":{f:compare(group,"R3","candidate",f) for f in ("cpu_ns","wall_ns")}} for k in range(4) if (group:=[row for row in rows if row["positive_stage_weights"]==k])}
    p=OUT/"full-report-matched-original-r3-combined-blog.json";p.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="rows"},sort_keys=True));print(identity(p.read_bytes()))
if __name__=="__main__":main()
