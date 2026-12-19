"""Finite conditional capacity checks; no node, network, or model execution."""
import argparse, gzip, hashlib, itertools, json, pathlib, platform, sys, time
from cell_deadline_flow_v1 import Problem, robust, solve
from independent_checks import assignment_maximum, cut_minimum
BASE = pathlib.Path(__file__).resolve().parent
FILES = ("cell_deadline_flow_v1.py", "independent_checks.py", "run_campaign.py", "preregistration.json")
def identity():
    return {p: hashlib.sha256((BASE/p).read_bytes()).hexdigest() for p in FILES}
def supports(d):
    return tuple(tuple(i for i in range(d) if m & (1 << i)) for m in range(1 << d))
def ordinary_grid():
    for d in range(1,4):
        for n in range(1,4):
            for s in itertools.product(supports(d),repeat=n):
                for c in itertools.product(range(3),repeat=d):
                    for k in range(1,n+1):
                        yield "one_cell",Problem((k,),(s,),c),()
    for ns in ((1,1),(1,2),(2,1),(2,2)):
        for flat in itertools.product(supports(2),repeat=sum(ns)):
            for c in itertools.product(range(3),repeat=2):
                for ks in itertools.product(*(range(1,n+1) for n in ns)):
                    yield "two_cells",Problem(ks,(flat[:ns[0]],flat[ns[0]:]),c),()
    for flat in itertools.product(supports(3),repeat=3):
        for c in itertools.product(range(2),repeat=3):
            yield "three_cells",Problem((1,1,1),tuple((s,) for s in flat),c),()
def fault_grid():
    for flat in itertools.product(supports(3),repeat=2):
        for k in (1,2):
            for count in range(2):
                for f in itertools.combinations(range(3),count):
                    yield "one_cell_failures",Problem((k,),(flat,),(1,1,1)),f
        for count in range(3):
            for f in itertools.combinations(range(3),count):
                yield "two_cell_failures",Problem((1,1),tuple((s,) for s in flat),(1,1,1)),f
def examples():
    shared=Problem((1,1),(((0,),),((0,),)),(1,))
    assert all(solve(Problem((1,),(s,),(1,)))["complete_version_feasible_under_assumptions"] for s in shared.supports)
    a=solve(shared)
    assert a["maximum_complete_shards"]==1
    rs=Problem((4,),(((0,),(0,),(1,),(1,),(2,),(2,)),),(1,1,1))
    b=solve(rs)
    assert b["maximum_complete_shards"]==3
    bottleneck=Problem((1,1,1),(((0,),),((0,),),((1,),)),(1,2))
    c=solve(bottleneck)
    assert sum(bottleneck.capacities)==3 and c["maximum_complete_shards"]==2
    d=robust(Problem((4,),rs.supports,(2,2,2)),1)
    assert d["all_declared_failures_feasible"]
    return {"individual_success_joint_failure":a,"six_rows_three_slots":b,
            "total_slots_wrong_placement":c,"rs46_one_loss_two_slots_each":d}
def refusals():
    bad=(
        (Problem((),(),(1,)),(),"CELL_BOUND"),
        (Problem((1,),(((0,),),),(True,)),(),"CAPACITY"),
        (Problem((2,),(((0,),),),(1,)),(),"DECODE_NEED"),
        (Problem((1,),(((0,0),),),(1,)),(),"DOMAIN_ORDER_OR_DUPLICATE"),
        (Problem((1,),(((1,),),),(1,)),(),"DOMAIN_ID"),
        (Problem((True,),(((0,),),),(1,)),(),"DECODE_NEED"),
        (Problem((1,),(((0,),),),(1,)),(0,0),"FAILED_DOMAIN_SET"),
        (Problem((1,),(((0,),),),(1,)),(1,),"FAILED_DOMAIN_SET"))
    for p,f,e in bad:
        try: solve(p,f)
        except ValueError as error: assert str(error)==e
        else: raise AssertionError("INVALID_INPUT_ACCEPTED")
    return len(bad)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=pathlib.Path,required=True)
    args=parser.parse_args()
    if args.output.exists(): raise ValueError("OUTPUT_EXISTS")
    before=identity()
    contract=json.loads((BASE/"preregistration.json").read_text())
    wall,cpu=time.perf_counter(),time.process_time()
    args.output.mkdir(parents=True)
    digest=hashlib.sha256()
    counts={}
    with (args.output/"comparisons.jsonl.gz").open("xb") as raw:
        with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as archive:
            for kind,p,failed in itertools.chain(ordinary_grid(),fault_grid()):
                result=solve(p,failed)
                capacities=tuple(0 if d in failed else c for d,c in enumerate(p.capacities))
                a=assignment_maximum(p.needs,p.supports,capacities)
                c=cut_minimum(p.needs,p.supports,capacities)
                row={"kind":kind,"needs":p.needs,"supports":p.supports,"capacities":p.capacities,
                     "failed":failed,"flow":result["maximum_complete_shards"],
                     "assignment_enumeration":a,"cut_enumeration":c,
                     "flow_cut_readback":result["cut"]["capacity"]}
                encoded=(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n").encode()
                archive.write(encoded);digest.update(encoded)
                if len({row["flow"],a,c,row["flow_cut_readback"]})!=1: raise AssertionError(row)
                counts[kind]=counts.get(kind,0)+1
    assert sum(counts[k] for k in ("one_cell","two_cells","three_cells"))==contract["ordinary_cases"]
    assert sum(counts[k] for k in ("one_cell_failures","two_cell_failures"))==contract["failure_conditioned_cases"]
    counterexamples=examples()
    negative=refusals()
    assert before==identity()
    report={"schema":contract["schema"],"result":"PASS","source_sha256":before,"source_unchanged":True,
            "counts":counts,"total_case_comparisons":sum(counts.values()),"comparisons_sha256":digest.hexdigest(),
            "comparisons_archive_sha256":hashlib.sha256((args.output/"comparisons.jsonl.gz").read_bytes()).hexdigest(),
            "independent_algorithms":["augmenting_path_flow","exhaustive_assignments","enumerated_cut_formula"],
            "negative_input_cases":negative,"counterexamples":counterexamples,
            "host":{"python":sys.version,"system":platform.system(),"machine":platform.machine()},
            "campaign_wall_seconds":time.perf_counter()-wall,"campaign_cpu_seconds":time.process_time()-cpu,
            "network_or_model_executed":False,"capacity_calibrated":False,
            "production_qualification":False,"native_runtime_integrated":False}
    (args.output/"result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:report[k] for k in ("result","counts","total_case_comparisons","comparisons_sha256","campaign_wall_seconds")},sort_keys=True))
if __name__=="__main__": main()
