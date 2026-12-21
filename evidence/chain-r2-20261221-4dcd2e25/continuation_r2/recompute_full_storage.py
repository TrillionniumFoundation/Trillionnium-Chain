"""Independent recomputation of the preserved exact-2c normal throughput run."""
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics

root = Path(__file__).resolve().parent.parent
raw_path = root / "storage_r2/exact2c-full-matched-native.jsonl"
summary = json.loads((root / "storage_r2/exact2c-full-matched-summary.json").read_text())
rows = [json.loads(s) for s in raw_path.read_text().splitlines()]
checks = []
def check(name, condition):
    checks.append({"name": name, "passed": bool(condition)})

check("raw_matches_reviewed_sha256", hashlib.sha256(raw_path.read_bytes()).hexdigest() == summary["raw_stdout_sha256"])
pre = {r["payload_bytes"]:r for r in rows if r["event"] == "preregistered_limits"}
obs = [r for r in rows if r["event"] == "observation"]
final = [r for r in rows if r["event"] == "source_final"]
check("42_total_36_observations_2_prereg_4_final", (len(rows),len(obs),len(pre),len(final)) == (42,36,2,4))
expected = set(itertools.product([8388608,33554432],["window_w64","parallel_1_w64","parallel_2_w64"],[False,True],range(3)))
seen = [(r["observation"]["payload_bytes"],r["observation"]["mode"],r["observation"]["source_budget_on"],r["observation"]["repeat"]) for r in obs]
check("entire_fixed_case_set_without_duplicates", set(seen)==expected and len(seen)==len(expected))
last_network, last_work, group = {}, {}, {}
for p, r in pre.items():
    check(f"fixed_deadline_{p}",r["original_deadline_after_experiment_start_ns"]==500000000000 and r["request_timeout_ns"]==5000000000)
    check(f"fixed_source_cpu_limit_{p}",all(x["source_budget_on"]["max_thread_cpu_ns"]==10000000000 for x in r["per_peer_limits"]))
    check(f"no_production_activation_{p}",r["production_activation"] is False and r["qualification"]=="HOLD_NO_GO")
    check(f"published_observer_source_{p}",r["source_sha256"]["observer"]=="3913db15abf7be4974da42158616040d92b9ea6293f155e85053ab76422db820")
    check(f"published_selector_source_{p}",r["source_sha256"]["selection"]=="badd18bfa9fd3fcedbf16e1385f82d75a9c75715368c7dc167593e72113ac0ae")
for number,r in enumerate(obs):
    o=r["observation"]; p=o["payload_bytes"]; on=o["source_budget_on"]
    check(f"row_{number}_ordinary_completion",o["status"]=="PASS_LOCAL_OBSERVATION" and o["client_error"] is None and not o["proxy_errors"] and not o["source_receipt_errors"] and o["complete_payload_verified"])
    computed=p/(1024**2)/(o["complete_transfer_wall_ns"]/1e9)
    check(f"row_{number}_goodput_formula", math.isclose(computed,o["verified_goodput_mib_s"],rel_tol=1e-12))
    check(f"row_{number}_deadline",o["complete_transfer_wall_ns"]<=o["original_deadline_remaining_before_ns"])
    sent=received=connections=0
    for source in o["sources"]:
        k=(p,on,source["logical_source_peer"])
        before=source["network_before"]; after=source["network_after"]
        prior=last_network.get(k,{a:0 for a in before})
        check(f"row_{number}_owner_{k}_network_continuity",before==prior)
        check(f"row_{number}_owner_{k}_deadline",source["original_deadline_preserved"] and source["error"] is None)
        check(f"row_{number}_owner_{k}_monotonic",all(after[a]>=before[a] for a in before))
        last_network[k]=after
        sent+=after["sent_bytes"]-before["sent_bytes"]
        received+=after["received_bytes"]-before["received_bytes"]
        connections+=after["connections"]-before["connections"]
        if on:
            prior=last_work.get(k,{a:(False if isinstance(v,bool) else 0) for a,v in source["source_work_before"].items()})
            check(f"row_{number}_owner_{k}_work_continuity",source["source_work_before"]==prior)
            last_work[k]=source["source_work_after"]
    check(f"row_{number}_byte_accounting",sent==o["client_network"]["received_bytes"] and received==o["client_network"]["sent_bytes"] and connections==o["client_network"]["connections"])
    key=(p,o["mode"],on)
    group.setdefault(key,[]).append((computed,sum(s["source_thread_cpu_ns"] for s in o["sources"])/1e6))
for r in final:
    p=r["payload_bytes"];peer=r["logical_source_peer"];state=r["state"]
    check(f"final_{p}_{peer}_no_error",r["error"] is None)
    for on,label in [(False,"off"),(True,"on")]:
        check(f"final_{p}_{peer}_{label}_continuity",state["budget_"+label+"_network"]==last_network[(p,on,peer)])
    work=state["budget_on_source_work"]; policy=state["policy"]["source_budget_on"]
    check(f"final_{p}_{peer}_work_continuity",work==last_work[(p,True,peer)])
    checks_map={"chunk_loads":"max_chunk_loads","reserved_chunk_hash_bytes":"max_reserved_chunk_hash_bytes","reserved_logical_read_bytes":"max_reserved_logical_read_bytes","cpu_time_ns":"max_thread_cpu_ns"}
    check(f"final_{p}_{peer}_all_original_work_limits",all(work[a]<=policy[b] for a,b in checks_map.items()) and not work["refusal_latched"] and not work["cpu_clock_fault"])
for g in summary["groups"]:
    key=(g["payload_bytes"],g["mode"],g["budget_on"])
    values=group[key]
    check(f"group_{key}_goodput",math.isclose(statistics.median(v[0] for v in values),g["median_verified_goodput_mib_s"],rel_tol=1e-12))
    check(f"group_{key}_cpu",math.isclose(statistics.median(v[1] for v in values),g["median_source_cpu_ms"],rel_tol=1e-12))
result={"schema":"root-independent-full-storage-recompute-v1","source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"checks":len(checks),"failed":[c for c in checks if not c["passed"]],"observations":len(obs),"whole_chain_qualification":False,"historical_failure_superseded":False,"all_checks":checks}
out=Path(__file__).resolve().parent/"storage_full_independent_recompute.json"
out.write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k!="all_checks"}))
raise SystemExit(bool(result["failed"]))
