"""One identical historical native renderer paired cost only."""
from pathlib import Path
import os,hashlib,json,subprocess
OUT=Path(os.environ["TRNM_M17_LF_EVIDENCE"])
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def p(a,q):
    a=sorted(a);i=(len(a)-1)*q;j=int(i)
    return a[j]+(a[min(j+1,len(a)-1)]-a[j])*(i-j)
def stats(a):return {"min":min(a),"p50":p(a,.5),"p95":p(a,.95),"p99":p(a,.99),"max":max(a)}
def compare(rows,dimension):
    a=[r["active_R3_"+dimension+"_ns_eight_calls"]/8 for r in rows]
    b=[r["candidate_"+dimension+"_ns_eight_calls"]/8 for r in rows]
    return {"active_R3_ns_per_call":stats(a),"candidate_ns_per_call":stats(b),"paired_candidate_minus_active_ns_per_call":stats([y-x for x,y in zip(a,b)]),"paired_candidate_over_active":stats([y/x for x,y in zip(a,b)]),"candidate_slower_pairs":sum(y>x for x,y in zip(a,b)),"candidate_equal_pairs":sum(y==x for x,y in zip(a,b))}
def main():
    allparity=json.loads((OUT/"complete-parity.json").read_text())
    assert allparity["status"]=="PASS_EXACT_BOTH_VERSIONS_STATES_AND_ATOMIC_REFUSALS" and set(allparity["roles"])=={"direct","selfhost"}
    prior=json.loads((OUT/"retained-original-fixedpoint.json").read_text());assert prior["stateless_cases"]==32 and prior["oracle_candidate_files"]==28
    frame=json.loads((OUT/"same-frame-parity.json").read_text());assert frame["status"]=="PASS_EXACT_ORIGINAL_R3_AND_CANDIDATE_COMPLETE_OUTPUT"
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    r=subprocess.run([str(OUT/"complete-renderer-structural-stage"),"--measure"],capture_output=True,timeout=90)
    (OUT/"matched-cost.stdout").write_bytes(r.stdout);(OUT/"matched-cost.stderr").write_bytes(r.stderr)
    assert r.returncode==0 and not r.stderr
    rows=[]
    for line in r.stdout.decode().splitlines():
        i,first,ac,aw,bc,bw=map(int,line.split(","))
        assert i==len(rows) and first==i%2
        rows.append({"index":i,"first":first,"active_R3_cpu_ns_eight_calls":ac,"active_R3_wall_ns_eight_calls":aw,"candidate_cpu_ns_eight_calls":bc,"candidate_wall_ns_eight_calls":bw})
    assert len(rows)==101
    doc={"schema":"trnm.m17.structural-lf-same-frame-matched-native-cost.v1","status":"PASS_ACTUAL_SAME_WORK_COMPLETE_OUTPUT_MATCHED_NATIVE_RENDERER","fixture_count":1,"pairs":101,"calls_per_arm_per_pair":8,"calls_per_arm":808,"same_process_interleaved_single_cpu":True,"same_typed_frame_and_original_comparison_guard":True,"all_stdout_and_persisted_output_bytes_exact":True,"only_native_report_machine_entry_differs":True,"no_BPRO_scheduler_live_clock_path_resolution_or_persistence":True,"no_full_CLI_startup_or_timing":True,"historical_frame_only":True,"cpu":compare(rows,"cpu"),"wall":compare(rows,"wall"),"paired_rows":rows,"actual_complete_buffer_parity":ident((OUT/"complete-parity.json").read_bytes()),"same_frame_parity":ident((OUT/"same-frame-parity.json").read_bytes()),"raw_rows":ident(r.stdout),"stderr":ident(r.stderr),"generalized_current_workload_claim":False,"production_activation":False}
    path=OUT/"matched-stage-cost.json";path.write_text(json.dumps(doc,sort_keys=True,indent=2)+"\n");print(json.dumps({k:v for k,v in doc.items() if k!="paired_rows"},sort_keys=True));print(ident(path.read_bytes()))
if __name__=="__main__":main()
