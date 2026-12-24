"""Matched same-process independent experimental LLVM vs Rust scalar call benchmark."""
from pathlib import Path
from collections import Counter
import hashlib,json,math,os,statistics,subprocess,sys

ROOT=Path(__file__).resolve().parent
OUT=Path(os.environ["TRNM_EXPERIMENTAL_LE64_MATCHED_EVIDENCE"])
PRIOR=ROOT/"prior" if (ROOT/"prior").is_dir() else ROOT.parent/"experimental-typed-le64-llvm-v1"
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def ident(p):return identity(p.read_bytes())
prior_expected={"native_llvm.py":"970b70cdc5d509a60aa4691c8132bed834e972c3c5358dfcd5355f782d508d54","native_fixture.c":"18309bb9e049cd56b2979176d3997c6169d7195fd18dc2d7a5edc6c24bd88fe2","test_native_llvm.py":"6e2c737952555945cfdea25359f6dcfa4c2800f719f6e94ce6a42eb23c3f95df"}
for p,sha in prior_expected.items():assert ident(PRIOR/p)["sha256"]==sha
sys.path.insert(0,str(PRIOR))
import test_native_llvm as prior
def fixture():
    all_rows=[(k,s,d,r,w,v,a) for k,s,d,r,w,v,a,_ in prior.old.cases()]
    raw=("\n".join(map(prior.fixture_line,all_rows))+"\n").encode()
    result=("\n".join(map(prior.answer,all_rows))+"\n").encode()
    assert identity(raw)=={"bytes":745104,"sha256":"8ae0bd2672633cbf5dbe287c6b144ee470119da96e3e4857d7610cd6489a4a4d"}
    assert identity(result)=={"bytes":398035,"sha256":"0685e0384aa7f966d1a98b054e97c2ff7c55a037a8520e71f5f558f3771c2ed2"}
    rows=[row for row in all_rows if row[0]=="transform"]
    rows.extend(row for row in prior.extra_rows() if row[0] in ("transform","alias"))
    assert rows
    return rows,("\n".join(map(prior.fixture_line,rows))+"\n").encode(),("\n".join(map(prior.answer,rows))+"\n").encode()
def cohort():
    sb=bytearray();db=bytearray();rv=bytearray();config=bytearray()
    mask=(1<<64)-1
    for i in range(16384):
        r=i%8;w=(i*3+1)%8;d=i*2654435761+17
        s=bytes((i*37+k*19+i//11)&255 for k in range(24))
        value=(int.from_bytes(s[r:r+8],"little")+d)&mask
        b=bytearray([165]*24);b[w:w+8]=value.to_bytes(8,"little")
        sb.extend(s);db.extend(b);rv.extend(value.to_bytes(8,"little"))
        for v in (r,w,d):config.extend(v.to_bytes(8,"little"))
    return {"sources":identity(bytes(sb)),"destinations":identity(bytes(db)),"scalar_results_le":identity(bytes(rv)),"offset_and_delta_records_le":identity(bytes(config))}
def stats(v):
    ordered=sorted(v);return {"median_ns":statistics.median(v),"minimum_ns":ordered[0],"p95_nearest_rank_ns":ordered[math.ceil(.95*len(v))-1],"maximum_ns":ordered[-1]}
def run():
    # Exact span helper from prior Rust source; the matched ABI removes only the fixture's
    # Vec allocation and text transport, retaining numeric and geometry semantics.
    original=(prior.V1/"rust_reference.rs").read_text()
    matched=(ROOT/"matched_rust.rs").read_text()
    span=original[original.index("fn span("):original.index("fn run(")]
    assert matched[matched.index("fn span("):matched.index("#[no_mangle]")]==span
    compiler="/usr/bin/clang-18"
    rustc=os.environ["RUSTC"]
    versions={"clang":subprocess.check_output([compiler,"--version"],text=True).splitlines()[0],"rust":subprocess.check_output([rustc,"--version"],text=True).strip()}
    assert versions["rust"].split()[1]=="1.95.0"
    ir=OUT/"x64.ll";ir.write_text(prior.emit_module("x64",prior.programs))
    assert ident(ir)=={"bytes":7014,"sha256":"f6ee34d76d06c609f91d1007c69a9751698bcd2a87d085ca20700f65bff05a1a"}
    obj=OUT/"x64.o"
    subprocess.run([compiler,"--target=x86_64-unknown-linux-gnu","-O2","-c",str(ir),"-o",str(obj)],check=True)
    assert ident(obj)=={"bytes":1304,"sha256":"b77add8ff1ee70b06885d008a09d219e39eff973bc3c7989cd20286487e8cd97"}
    library=OUT/"librust_matched.a"
    subprocess.run([rustc,"--edition=2021","--crate-type=staticlib","-C","opt-level=3","-C","panic=abort",str(ROOT/"matched_rust.rs"),"-o",str(library)],check=True)
    exe=OUT/"matched-benchmark"
    subprocess.run([compiler,"-O2","-Wall","-Wextra","-Werror",str(ROOT/"matched_fixture.c"),str(obj),str(library),"-ldl","-lpthread","-lm","-o",str(exe)],check=True)
    rows,fixture_bytes,expected=fixture()
    actual=subprocess.run([str(exe),"verify"],input=fixture_bytes,capture_output=True,check=True,timeout=20)
    assert not actual.stderr and actual.stdout==expected
    (OUT/"verify-fixture.txt").write_bytes(fixture_bytes)
    (OUT/"verify-result.txt").write_bytes(actual.stdout)
    # Pin this isolated harness only; child inherits a single allowed CPU.
    cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
    assert len(os.sched_getaffinity(0))==1
    run_result=subprocess.run([str(exe),"bench"],capture_output=True,check=True,timeout=45)
    assert not run_result.stderr
    (OUT/"paired-timing.csv").write_bytes(run_result.stdout)
    lines=run_result.stdout.decode().splitlines()
    assert len(lines)==22 and lines[-1]=="calls_per_arm,1048576"
    samples=[]
    for i,line in enumerate(lines[:-1]):
        n,first,llvm,rust=map(int,line.split(","))
        assert n==i and first==i%2 and llvm>0 and rust>0
        samples.append({"pair":n,"first":"llvm" if first==0 else "rust","llvm_ns":llvm,"rust_ns":rust,"ratio_llvm_over_rust":llvm/rust})
    ll=[x["llvm_ns"] for x in samples];rr=[x["rust_ns"] for x in samples]
    ratios=[x["ratio_llvm_over_rust"] for x in samples]
    dis={}
    for symbol in ("transform","rust_transform","timed"):
        path=OUT/(symbol+".disassembly")
        path.write_bytes(subprocess.check_output(["/usr/bin/objdump","-dr","--disassemble="+symbol,str(exe)]))
        dis[symbol]=ident(path)
    report={"schema":"trnm.experimental.numeric-le64.matched-x64-cost.v1","status":"PASS_MATCHED_EXPERIMENTAL_SCALAR_BACKEND_COST_ONLY","authority":"HOLD_EXPERIMENTAL_HIA_CAPABILITY","prior_llvm_source_identities":{p:ident(PRIOR/p) for p in prior_expected},"retained_reference_v1":{p:ident(prior.V1/p) for p in prior.EXPECTED_SOURCES},"new_source_identities":{p:ident(ROOT/p) for p in ("matched_rust.rs","matched_fixture.c","benchmark_matched.py")},"exact_prior_llvm_ir":ident(ir),"exact_prior_llvm_object":ident(obj),"matched_rust_library":ident(library),"matched_executable":ident(exe),"native_disassembly":dis,"compiler_versions":versions,"exact_original_span_helper":identity(span.encode()),"verification":{"actual_pairs":len(rows),"actual_status_counts":dict(Counter(s.split("|",1)[0] for s in expected.decode().splitlines())),"fixture":identity(fixture_bytes),"actual_result":identity(actual.stdout),"complete_outputs_inputs_and_refusal_sentinels_exact":True},"benchmark":{"same_process_single_cpu_affinity":True,"roles":"identical private scalar entry ABI: full alias/range preflight, one LE64 load, wrap-add, one LE64 destination store, one scalar result store","timed_region":"same C noinline function-pointer loop; no allocation, serialization, fixture generation, or comparison inside; complete output and status checked outside every arm","rows":16384,"bytes_per_input_and_destination":24,"passes_per_arm":64,"calls_per_arm":1048576,"repeat_pairs":21,"warmup_passes_each":4,"paired_order_alternating":True,"deterministic_cohort":cohort(),"actual_all_complete_outputs_exact":True,"samples":samples,"llvm":stats(ll),"rust":stats(rr),"paired_ratio_llvm_over_rust":stats(ratios),"median_of_arm_medians_ratio":statistics.median(ll)/statistics.median(rr),"llvm_ns_per_call_p50":statistics.median(ll)/1048576,"rust_ns_per_call_p50":statistics.median(rr)/1048576,"raw_timing":ident(OUT/"paired-timing.csv")},"scope":"separate experimental scalar function cost on one synthetic x64 workload; matched Rust adapter uses exact original span/numeric semantics and caller-owned buffers, not CLI allocation or transport; no stock HIA, Selfhost or Chain cost attribution","stock_hia_direct_qualified":False,"stock_hia_selfhost_qualified":False,"production_activation":False,"whole_chain_native":False}
    p=OUT/"public-observation.json";p.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"identity":ident(p),"report":report},sort_keys=True))
if __name__=="__main__":run()
