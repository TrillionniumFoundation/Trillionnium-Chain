#!/usr/bin/env python3
"""Synthetic Cell supply planning, not a network or Chain execution benchmark."""
import argparse, hashlib, json, os, platform, random, resource, sys, time
from pathlib import Path

def case(n, scenario):
    rng = random.Random(35662 + n)
    rates = [80 + (i % 5) * 24 for i in range(64)]
    groups = [224] * 8
    if scenario == "rare_required_cell": rates[0] = 4
    if scenario == "shared_uplink": groups[0] = 32
    if scenario == "repair_reservation": groups = [128] * 8
    objects = []
    for i in range(n):
        providers = sorted(rng.sample(range(64), 3))
        if scenario == "rare_required_cell" and i % 32 < 6: providers = [0]
        if scenario == "shared_uplink" and i % 4 == 0: providers = sorted(rng.sample(range(8), 3))
        objects.append({"id":i,"missing_mib":0 if i % 11 == 0 else 8 + (i % 5)*8,"providers":providers})
    return {"scenario":scenario,"objects":objects,"provider_rates":rates,"group_residual_rates":groups,"receiver_mib_s":2048}

def solve(c):
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix
    objects=c["objects"];arcs=[(o["id"],p) for o in objects if o["missing_mib"] for p in o["providers"]]
    nvars=len(arcs)+1;er=[];ec=[];ev=[];ur=[];uc=[];uv=[]
    for j,(oid,pid) in enumerate(arcs):
        er.append(oid);ec.append(j);ev.append(1.)
        for r in [pid,64+pid//8,72]:ur.append(r);uc.append(j);uv.append(1.)
    caps=c["provider_rates"]+c["group_residual_rates"]+[c["receiver_mib_s"]]
    for r,cap in enumerate(caps):ur.append(r);uc.append(nvars-1);uv.append(-float(cap))
    ae=coo_matrix((ev,(er,ec)),shape=(len(objects),nvars)).tocsr()
    au=coo_matrix((uv,(ur,uc)),shape=(len(caps),nvars)).tocsr()
    demands=np.array([o["missing_mib"] for o in objects],dtype=float)
    cost=np.zeros(nvars);cost[-1]=1
    before=time.perf_counter()
    sol=linprog(cost,A_ub=au,b_ub=np.zeros(len(caps)),A_eq=ae,b_eq=demands,bounds=(0,None),method="highs")
    elapsed=time.perf_counter()-before
    if not sol.success:raise RuntimeError(f"solver: {sol.status}: {sol.message}")
    duration=float(sol.x[-1]);total=int(sum(demands))
    residuals=[float(np.max(np.abs(ae@sol.x-demands))),float(max(0,np.max(au@sol.x))),float(max(0,-np.min(sol.x)))]
    tolerance=1e-7*max(1.,float(max(demands)))
    if max(residuals)>tolerance:raise RuntimeError("allocation residual exceeds declared tolerance")
    bounds={"receiver":total/c["receiver_mib_s"],"aggregate_groups":total/sum(c["group_residual_rates"])}
    for pid,rate in enumerate(c["provider_rates"]):
        exclusive=sum(o["missing_mib"] for o in objects if o["providers"]==[pid])
        if exclusive:bounds[f"exclusive_provider_{pid}"]=exclusive/rate
    for gid,rate in enumerate(c["group_residual_rates"]):
        exclusive=sum(o["missing_mib"] for o in objects if all(p//8==gid for p in o["providers"]))
        if exclusive:bounds[f"exclusive_group_{gid}"]=exclusive/rate
    if duration+1e-7*max(1.,duration)<max(bounds.values()):raise RuntimeError("below independent necessary cut")
    group_load=[0.]*8
    for j,(_,pid) in enumerate(arcs):group_load[pid//8]+=float(sol.x[j])
    return {"scenario":c["scenario"],"objects":len(objects),"assignment_variables":len(arcs),"missing_mib":total,
            "ideal_fluid_seconds":duration,"ideal_fluid_mib_s":total/duration,"planning_solver_wall_seconds":elapsed,
            "solver_iterations":int(sol.nit),"maximum_equality_residual_mib":residuals[0],
            "maximum_capacity_residual_mib":residuals[1],"maximum_nonnegative_residual_mib":residuals[2],
            "acceptance_tolerance_mib":tolerance,"necessary_cut_lower_bounds_seconds":bounds,"group_assigned_mib":group_load}

def main():
    argv=sys.argv[1:]
    if argv and Path(argv[0]).resolve()==Path(__file__).resolve():argv=argv[1:]
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sizes",type=int,nargs="+",default=[128,1024,4096])
    p.add_argument("--output",type=Path,default=Path("artifacts"));a=p.parse_args(argv)
    if any(n<1 or n>16384 for n in a.sizes):raise ValueError("finite planning size limit")
    a.output.mkdir(parents=True,exist_ok=True)
    import numpy,scipy
    begin=time.perf_counter()
    cases=[case(n,s) for n in a.sizes for s in ["balanced","rare_required_cell","shared_uplink","repair_reservation"]]
    raw=(json.dumps(cases,sort_keys=True,separators=(",",":"))+"\n").encode()
    (a.output/"capacity_inputs.json").write_bytes(raw)
    rows=[]
    for c in cases:
        r=solve(c);rows.append(r)
        print(json.dumps({k:r[k] for k in ["scenario","objects","missing_mib","ideal_fluid_seconds","planning_solver_wall_seconds"]}),flush=True)
    receipt={"schema":"trnm-normal-cell-capacity-scale-v1","scope":"synthetic fluid planning, not network or Chain runtime execution",
      "native_chain_execution":False,"network_transfer_benchmark":False,
      "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"input_sha256":hashlib.sha256(raw).hexdigest(),
      "cases":len(rows),"python":sys.version,"numpy":numpy.__version__,"scipy":scipy.__version__,
      "platform":platform.platform(),"cpu_count":os.cpu_count(),"process_cpu_seconds":time.process_time(),
      "total_wall_seconds":time.perf_counter()-begin,"max_rss_platform_units":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
      "assumptions":["divisible objects","fixed suppliers","constant rates","disjoint shared uplinks",
      "repair_reservation reserves 96 MiB/s of each 224 MiB/s uplink","no RTT, disk, validation, decoding or training costs",
      "no dynamic repair, version selection or runtime permissions modelled"],"rows":rows}
    (a.output/"capacity_results.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps({"result":"PASS_SCOPED_NUMERICAL_PLANNING","cases":len(rows),"source_sha256":receipt["source_sha256"]}),flush=True)

if __name__=="__main__":main()

