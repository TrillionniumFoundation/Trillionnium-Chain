"""One matched same-work BPRO stage cost, stratified by supplied adjacent weights."""
from pathlib import Path
import hashlib,json,os,subprocess
OUT=Path(os.environ["TRNM_M17_EQ_EVIDENCE"])
PRIOR=Path(os.environ["TRNM_M17_PROFILE_PRIOR"])
def identity(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def pct(a,p):
    a=sorted(a);i=(len(a)-1)*p;j=int(i)
    return a[j]+(a[min(j+1,len(a)-1)]-a[j])*(i-j)
def metrics(rows,dimension):
    a=[r["prior_"+dimension+"_ns_four_calls"]/4 for r in rows]
    b=[r["candidate_"+dimension+"_ns_four_calls"]/4 for r in rows]
    d=[y-x for x,y in zip(a,b)]
    q=[y/x for x,y in zip(a,b)]
    def stats(v):return {"p50":pct(v,.5),"p95":pct(v,.95),"p99":pct(v,.99),"max":max(v)}
    return {"prior_ns_per_call":stats(a),"candidate_ns_per_call":stats(b),"paired_candidate_minus_prior_ns_per_call":stats(d),"paired_candidate_over_prior":stats(q),"candidate_slower_pairs":sum(y>x for x,y in zip(a,b)),"candidate_equal_pairs":sum(y==x for x,y in zip(a,b)),"prior_over_candidate_median_ratio":pct(a,.5)/pct(b,.5)}
def main():
    parity=json.loads((OUT/"complete-parity.json").read_text())
    retained=json.loads((OUT/"retained-profile-current-results.json").read_text())
    assert parity["status"]=="PASS_THREE_ROLE_COMPLETE_OUTPUT_SCRATCH_AND_REFUSALS"
    assert set(retained)=={"direct","selfhost"} and all(r["exit"]==0 and r["source_unchanged"] and r["counts"]["profile-synthetic-original_entropy_bit_differences"]==r["counts"]["profile-actual-schedulers-original_entropy_bit_differences"]==0 for r in retained.values())
    inp=(PRIOR/"public-profile-inputs.txt").read_bytes();assert identity(inp)["sha256"]=="04ea5c7bf5a558101f6a989f85ce2867f63e4d82f03dd89761737334ea864974"
    hits=[]
    for line in inp.decode().splitlines():
        row=[int(x,16) for x in line.split()];a,b,c=(row[i] for i in (12,14,16));hits.append(int(a==b!=0)+int(b==c!=0))
    assert len(hits)==233
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    run=subprocess.run([str(OUT/"benchmark_profile_adjacent_equal")],input=inp,capture_output=True,timeout=240)
    (OUT/"matched-stage-rows.csv").write_bytes(run.stdout);(OUT/"matched-stage-stderr.txt").write_bytes(run.stderr)
    assert run.returncode==0 and not run.stderr
    rows=[]
    for line in run.stdout.decode().splitlines():
        repeat,index,first,old_cpu,old_wall,new_cpu,new_wall=map(int,line.split(","))
        assert repeat==len(rows)//233 and index==len(rows)%233 and first==(repeat+index)%2
        rows.append({"repeat":repeat,"index":index,"first":first,"adjacent_positive_equal_pairs":hits[index],"prior_cpu_ns_four_calls":old_cpu,"prior_wall_ns_four_calls":old_wall,"candidate_cpu_ns_four_calls":new_cpu,"candidate_wall_ns_four_calls":new_wall})
    assert len(rows)==699
    groups={"all":rows,"unaffected":[r for r in rows if r["adjacent_positive_equal_pairs"]==0],"affected":[r for r in rows if r["adjacent_positive_equal_pairs"]>0],"one":[r for r in rows if r["adjacent_positive_equal_pairs"]==1],"two":[r for r in rows if r["adjacent_positive_equal_pairs"]==2]}
    report={"schema":"trnm.m17.bprof-adjacent-equal-matched-stage-cost.v1","status":"PASS_ACTUAL_SAME_WORK_COMPLETE_OUTPUT_PAIRED","fixture_rows":233,"pairs":699,"calls_per_arm_per_pair":4,"calls_per_arm":2796,"same_process_interleaved_single_cpu":True,"all_complete_output_original_rust_exact":True,"groups":{n:{"pairs":len(rr),"cpu":metrics(rr,"cpu"),"wall":metrics(rr,"wall")} for n,rr in groups.items()},"raw_pair_rows":identity(run.stdout),"stderr":identity(run.stderr),"paired_rows":rows,"benchmark_build":identity((OUT/"matched-build.json").read_bytes()),"additional_boundary_rows_timed":False,"whole_report_claim":False,"production_activation":False}
    p=OUT/"matched-stage-cost.json";p.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="paired_rows"},sort_keys=True));print(identity(p.read_bytes()))
if __name__=="__main__":main()
