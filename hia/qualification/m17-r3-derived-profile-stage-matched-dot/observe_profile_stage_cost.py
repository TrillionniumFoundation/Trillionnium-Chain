"""One bounded same-work stage-cost run after exact raw parity."""
from pathlib import Path
import hashlib,json,os,subprocess,statistics,math
ROOT=Path(__file__).resolve().parent
OUT=Path(os.environ["TRNM_M17_PROFILE_STAGE_EVIDENCE"])
def ident(p):
 b=p.read_bytes();return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
prior=OUT/"public-observation.json"
assert ident(prior)=={"bytes":4208,"sha256":"a6a3ded66b557082ff5e841d554af4205cce31efbeeb6c311abdc5ebeeb3b873"}
parity=json.loads(prior.read_text())
assert parity["raw_bit_mismatches"]==0 and parity["formatted_text_mismatches"]==0 and parity["actual_field_pairs"]==11883
for p,want in parity["sources"]["exact_retained_fragments"].items():assert ident(ROOT/p)==want
assert ident(ROOT/"profile_profile_native.o")==parity["sources"]["numeric_profile_object"]
fixture=OUT/"public-profile-inputs.txt";assert ident(fixture)==parity["actual_public_original_corpus"]
raw=OUT/"profile-stage-results.txt";assert ident(raw)==parity["actual_results"]
# Verify the same original 51 call-list and field order, with only raw result adapter changed.
old=(ROOT/"original_adapter.rs").read_text()
old=old[old.index("fn profile("):]
new=(ROOT/"original_profile_words.rs").read_text()
new=new[new.index("fn profile_words("):]
assert new==old.replace("fn profile(words: &[u64]) -> String {","fn profile_words(words: &[u64]) -> [u64; 51] {").replace('    .join(" ")\n',"")
rust=os.environ["RUSTC"]
binary=OUT/"profile-stage-matched"
compiled=subprocess.run([rust,"--edition=2021","-O",str(ROOT/"benchmark_profile_stage.rs"),"-C","link-arg="+str(ROOT/"profile_profile_native.o"),"-o",str(binary)],capture_output=True,check=True)
(OUT/"matched-compile.stdout").write_bytes(compiled.stdout);(OUT/"matched-compile.stderr").write_bytes(compiled.stderr)
cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu});assert len(os.sched_getaffinity(0))==1
actual=subprocess.run([str(binary)],input=fixture.read_bytes(),capture_output=True,check=True,timeout=90)
assert not actual.stderr
timing=OUT/"matched-stage-timing.csv";timing.write_bytes(actual.stdout)
rows=[]
for line in actual.stdout.decode().splitlines():
    repeat,case,first,nc,nw,rc,rw=map(int,line.split(","))
    assert repeat==len(rows)//233 and case==len(rows)%233 and first==(repeat+case)%2
    assert min(nc,nw,rc,rw)>0
    rows.append({"repeat":repeat,"case":case,"first":"native" if first==0 else "rust","native_cpu_ns":nc,"native_wall_ns":nw,"rust_cpu_ns":rc,"rust_wall_ns":rw})
assert len(rows)==699
def stats(values):
    ordered=sorted(values);return {"min":ordered[0],"median":statistics.median(ordered),"p95_nearest_rank":ordered[math.ceil(.95*len(ordered))-1],"max":ordered[-1]}
cost={}
for metric in ("cpu","wall"):
    native=[r["native_"+metric+"_ns"] for r in rows];rust_rows=[r["rust_"+metric+"_ns"] for r in rows]
    cost[metric]={"native_ns_per_call":stats([v/4 for v in native]),"rust_ns_per_call":stats([v/4 for v in rust_rows]),"paired_native_over_rust_ratio_dimensionless":stats([a/b for a,b in zip(native,rust_rows)]),"paired_difference_ns_per_call":stats([(a-b)/4 for a,b in zip(native,rust_rows)]),"native_slower_groups":sum(a>b for a,b in zip(native,rust_rows))}
report={"schema":"trnm.m17.r3.derived-profile-stage-matched-cost.v1","status":"PASS_MATCHED_BPRO_STAGE_COST_ONLY_FULL_REPORT_HOLD","authority":"HOLD_M17_FULL_REPORT_COST","current_commit":parity["current_commit"],"current_tree":parity["current_tree"],"actual_prior_bit_parity":ident(prior),"actual_parity_pairs":233,"actual_parity_fields":11883,"raw_mismatches":0,"formatted_mismatches":0,"exact_public_source_and_archive":parity["sources"],"actual_matched_sources":{p:ident(ROOT/p) for p in ("benchmark_profile_stage.rs","original_profile_words.rs","observe_profile_stage_cost.py")},"actual_binary":ident(binary),"actual_compile_stdout":ident(OUT/"matched-compile.stdout"),"actual_compile_stderr":ident(OUT/"matched-compile.stderr"),"actual_raw_matched_timing":ident(timing),"actual_input":ident(fixture),"matched_groups":len(rows),"distinct_original_rows":233,"calls_per_arm_per_group":4,"actual_measured_calls_each_arm":len(rows)*4,"actual_complete_output_416_bytes_equal_every_call":True,"same_process_single_cpu":True,"paired_order":"alternating by fixed row and repeat, three repeats all 233 rows, all rows retained","timed_scope":"same BPRO0001 144-byte frame creation, same exact retained native wrapper with its input/output/scratch allocation and checks, and same 51 numeric outputs in BPROOUT1 416-byte frame; only actual native Selfhost projection vs Rust original methods adapter differs. Complete byte equality checked outside every arm. No report rendering or owner path. Private scratch algorithms differ, public output and wrapper work are matched.","actual_cost":cost,"all_paired_samples":rows,"production_activation":False,"full_report_cost_blocker_closed":False,"default_activation_changed":False,"whole_chain_native":False,"interpretation":"Measured overhead of this separate BPRO projection stage under a matched synthetic profile corpus, not the entire CLI or report residual. Original CLI also constructs human-readable diagnostic fields but the relative share in an end-to-end run cannot be inferred from this benchmark."}
result=OUT/"matched-cost-observation.json";result.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print(json.dumps({"identity":ident(result),"groups":len(rows),"cost":cost},sort_keys=True))
