"""One exact historical complete renderer stage paired cost only."""
from pathlib import Path
import os,hashlib,json,subprocess
OUT=Path(os.environ["TRNM_M17_RENDER_EVIDENCE"])
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def p(a,q):
    a=sorted(a);i=(len(a)-1)*q;j=int(i)
    return a[j]+(a[min(j+1,len(a)-1)]-a[j])*(i-j)
def stats(a):return {"min":min(a),"p50":p(a,.5),"p95":p(a,.95),"p99":p(a,.99),"max":max(a)}
def compare(rows,dimension):
    a=[r["original_"+dimension+"_ns_eight_calls"]/8 for r in rows]
    b=[r["native_"+dimension+"_ns_eight_calls"]/8 for r in rows]
    return {"original_ns_per_call":stats(a),"native_ns_per_call":stats(b),"paired_native_minus_original_ns_per_call":stats([y-x for x,y in zip(a,b)]),"paired_native_over_original":stats([y/x for x,y in zip(a,b)]),"native_slower_pairs":sum(y>x for x,y in zip(a,b)),"native_equal_pairs":sum(y==x for x,y in zip(a,b))}
def main():
    parity=json.loads((OUT/"actual-parity.json").read_text())
    assert parity["status"]=="PASS_EXACT_ORIGINAL_BODY_TYPED_FRAME_AND_COMPLETE_STDOUT_FILE"
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    r=subprocess.run([str(OUT/"complete-renderer-stage-r2"),"--measure"],capture_output=True,timeout=90)
    (OUT/"matched-cost.stdout").write_bytes(r.stdout);(OUT/"matched-cost.stderr").write_bytes(r.stderr)
    assert r.returncode==0 and not r.stderr
    rows=[]
    for line in r.stdout.decode().splitlines():
        i,first,ac,aw,bc,bw=map(int,line.split(","))
        assert i==len(rows) and first==i%2
        rows.append({"index":i,"first":first,"original_cpu_ns_eight_calls":ac,"original_wall_ns_eight_calls":aw,"native_cpu_ns_eight_calls":bc,"native_wall_ns_eight_calls":bw})
    assert len(rows)==101
    doc={"schema":"trnm.m17.complete-renderer-one-historical-frame-matched-cost.v1","status":"PASS_ACTUAL_COMPLETE_OUTPUT_MATCHED_RENDERER_STAGE_ONLY","fixture_count":1,"pairs":101,"calls_per_arm_per_pair":8,"calls_per_arm":808,"same_process_interleaved_single_cpu":True,"all_stdout_and_persisted_output_bytes_exact":True,"precomputed_common_derived_fields":True,"original_role":"typed supplied fields to exact original complete report body and persisted fixedpoint bytes","native_role":"same typed supplied fields to exact original BRPT marshal excluding only BPRO call, actual active R3 guarded renderer and mandatory comparison/decoder; comparison reference lines supplied outside timing","native_owner_also_performs_original_body_work_in_actual_full_report":True,"scope_not_full_selected_owner":True,"no_BPRO_scheduler_live_clock_path_resolution_or_persistence":True,"no_full_CLI_startup_or_timing":True,"historical_frame_only":True,"cpu":compare(rows,"cpu"),"wall":compare(rows,"wall"),"paired_rows":rows,"actual_parity":ident((OUT/"actual-parity.json").read_bytes()),"raw_rows":ident(r.stdout),"stderr":ident(r.stderr),"generalized_current_workload_claim":False,"production_activation":False}
    path=OUT/"matched-stage-cost.json";path.write_text(json.dumps(doc,sort_keys=True,indent=2)+"\n");print(json.dumps({k:v for k,v in doc.items() if k!="paired_rows"},sort_keys=True));print(ident(path.read_bytes()))
if __name__=="__main__":main()
