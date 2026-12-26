"""Offline structural checks and paired comparisons over original public Node receipts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from run import HERE, FLAGS, LABELS, LIBS, SCRIPTS, check, compact, plan, sha, sources

BATCHES=(64,256)
STAGES=("sign","make","producer_admit","producer_activate","wire","peer_admit","peer_activate",
        "read_active_pair","producer_pending","peer_pending","producer_confirm","peer_confirm")
TARGET="7"+"f"*63


def valid(s):
    return isinstance(s,str) and len(s)==64 and len(bytes.fromhex(s))==32


def integer(x):
    return type(x) is int and x>=0


def load(folder,name):
    raw=(folder/name).read_bytes()
    x=json.loads(raw)
    check(compact(x)==raw and len(raw)<50000,"exact compact JSON")
    return x


def occurrence(o,origin,h,batch):
    j,d,work,need,confirmed,count,stamp=o
    check((j,d,work,need,count)==(origin,h-origin,2*(h-origin),12,batch)
          and confirmed is (d>=6 and work>=need) and valid(stamp),"observed depth, work and decision")


def history(x,batch,pins):
    check(x["batch"]==batch and x["timestamp"]==1800000000 and
          all(valid(x[k]) for k in ("network","parameters","genesis")),"development origin")
    check(len(x["blocks"])==16 and len(x["final"])==10,"complete prefix and confirmation tail")
    targets=[]
    observed=[]
    for h,b in enumerate(x["blocks"],1):
        n,tip,target,work,total,attempts,length,proof,encoded,root,receipts,keys,checks=b
        check((n,target,work,total)==(h,TARGET,2,h*2),"installed target and cumulative work")
        check([tip,length,attempts]==pins["historical"][str(batch)][h-1],"earlier packet fixtures")
        check(length==49508+(201*batch if h<=10 else 0) and proof==49188 and keys==7+h,
              "wire length and active state count")
        check(all(valid(k) for k in (tip,target,encoded,root,receipts)),"ordered commitments")
        origins=[h-lag for lag in (5,6) if 1<=h-lag<=10]
        check(len(checks)==len(origins),"complete batch observation schedule")
        for origin,row in zip(origins,checks,strict=True):
            occurrence(row,origin,h,batch)
            observed.append(row)
        targets.append(target)
    for i,row in enumerate(x["final"],1):
        occurrence(row,i,16,batch)
    check(x["final"][-1]==observed[-1] and len(observed)==20 and
          sum(t[5] for t in observed if t[4])==10*batch,"final observation repeated once")
    return dict(distinct_tx=10*batch,packet_bytes=sum(b[6] for b in x["blocks"]),
                proof_bytes=sum(b[7] for b in x["blocks"]),attempts=sum(b[5] for b in x["blocks"]),
                pending_per_store=10*batch,confirmed_per_store=10*batch,rechecked_per_store=10*batch,
                observations_per_store=30*batch,target_variants=len(set(targets)),work=32,
                ancestry_per_store=sum(b[0]*len(b[-1]) for b in x["blocks"])+160,
                logical_including_tail_per_s=10*batch/160,
                logical_during_loaded_blocks_per_s=10*batch/100)


def sample(s,record,hist):
    n=record["batch"]
    check((s["batch"],s["producer"],s["workers"],s["confirmed"])==
          (n,record["producer"],record["workers"],10*n),"observed configuration")
    raw=compact(dict(history=hist,sample=s))
    check(sha256(raw).hexdigest()==record["stdout"] and record["exit"]==record["stderr_bytes"]==0,
          "reconstructed stdout")
    check(len(s["rows"])==16,"timing samples")
    prev=0
    for h,values in enumerate(s["rows"],1):
        check(len(values)==13 and all(map(integer,values)) and min(values[:8])>0,"stages")
        for j,lag in ((8,5),(10,6)):
            due=1<=h-lag<=10
            check(all((t>0)==due for t in values[j:j+2]),"two complete confirmation calls")
        check(sum(values[:-1])<=values[-1]-prev,"nested timer")
        prev=values[-1]
    check(len(s["requery"])==2 and min(s["requery"])>0 and s["online"]>=prev>0,"online interval")
    phases=[s[k] for k in ("opened","online","closed","reopened","restored")]+s["requery"]
    check(min(phases)>0 and record["wall_ns"]>=s["checked"]>=sum(phases) and record["cpu_ns"]>0,
          "lifetime accounting")
    bindings=s["authenticated_bindings"]
    check(len(bindings)==5 and all(map(integer,bindings)) and sum(bindings[:2])<=sum(bindings[2:]),
          "authenticated owner diagnostics")
    timing={k:sum(r[i] for r in s["rows"]) for i,k in enumerate(STAGES)}
    timing["other_online"]=s["online"]-sum(timing.values())
    timing["open"]=s["opened"]
    timing["reopen"]=s["reopened"]
    timing["restore"]=s["restored"]
    timing["requery_pair"]=sum(s["requery"])
    timing["online"]=s["online"]
    timing["checked"]=s["checked"]
    timing["process"]=record["wall_ns"]
    timing["process_cpu"]=record["cpu_ns"]
    timing["tail"]=s["online"]-s["rows"][9][-1]
    timing["receiver"]=timing["peer_admit"]+timing["peer_activate"]
    timing["persistence_pair"]=timing["receiver"]+timing["producer_admit"]+timing["producer_activate"]
    timing["query_pair"]=sum(timing[k] for k in STAGES[8:])
    timing["median_6_step_lag"]=median(s["rows"][i+6][-1]-s["rows"][i][-1] for i in range(10))
    timing["producer"]=s["producer"]
    return timing


def med(xs):
    return round(median(xs),5)


def serial_budget(samples):
    """Bound speedup while keeping the observed serial admission and activation calls."""
    limits=[x["online"]/x["persistence_pair"] for x in samples]
    omit_make=[x["online"]/(x["online"]-x["make"]) for x in samples]
    return dict(unchanged_admit_activate_ceiling=[round(x,5) for x in limits],
                only_make_ceiling=[round(x,5) for x in omit_make],
                online_over_half_admit_activate=sum(2*x["persistence_pair"]>x["online"] for x in samples))


def backend(groups):
    out={}
    for owner in ("legacy","authenticated"):
        timings={}
        for key in ("admit","activate","confirm","pending"):
            values=[x[("producer_" if x["producer"]==owner else "peer_")+key] for x in groups]
            timings[key+"_ms"]=med(v/1e6 for v in values)
        out[owner]=timings
    return out


def describe(rows,batch):
    check(len(rows)==4,"four trials per arm")
    fields=sorted(set(rows[0])-{"producer"})
    rates=[10*batch*1e9/r["process"] for r in rows]
    return dict(bounds=serial_budget(rows),owners=backend(rows),median_ms={key:med(r[key]/1e6 for r in rows) for key in fields},
                process_confirmed_per_s=[round(x,4) for x in rates],
                median_process_confirmed_per_s=med(rates),
                median_online_confirmed_per_s=med(10*batch*1e9/r["online"] for r in rows),
                persistence_pair_share=med(r["persistence_pair"]/r["online"] for r in rows))


def ratio(baseline,compared,key):
    check(len(baseline)==len(compared)==4,"four matched histories")
    factors=[a[key]/b[key] for a,b in zip(baseline,compared,strict=True)]
    return dict(median=med(factors),faster=sum(x>1 for x in factors),pairs=[round(x,5) for x in factors])


def summary(rows,bindings):
    out={}
    for batch,groups in rows.items():
        arms={(name,w):[g[name,w] for g in groups] for name in LABELS for w in (1,8)}
        comparisons={}
        for label,left,right in [
            ("main_over_candidate_1",("main",1),("candidate",1)),
            ("main_over_candidate_8",("main",8),("candidate",8)),
            ("main_1_over_8",("main",1),("main",8)),
            ("candidate_1_over_8",("candidate",1),("candidate",8))]:
            comparisons[label]={k:ratio(arms[left],arms[right],k) for k in
                    ("online","process","receiver","persistence_pair","make","query_pair","process_cpu")}
        out[str(batch)]=dict(timings={f"{v}_{w}":describe(t,batch) for (v,w),t in arms.items()},
                             contrasts=comparisons)
    return dict(workloads=out,authenticated_parent_counters=bindings)


def verify(folder):
    pins=sources()
    m=load(folder,"receipt.json")
    check(m["scripts"]=={k:sha(HERE/k) for k in SCRIPTS} and m["flags"]==FLAGS,"caller and profile flags")
    a,b=[m["builds"][n] for n in LABELS]
    check(a["rustc"]==b["rustc"] and a["rustc"].startswith("rustc 1.95.0 ") and
          a["profiles"]==b["profiles"] and a["cargo_json"]!=b["cargo_json"],"matched profile streams")
    for label,build in m["builds"].items():
        check(build["revision"]==pins[label]["revision"] and set(build["linked"])==set(LIBS)
              and all(valid(t) for t in (build["binary"],build["cargo_json"],*build["linked"].values())),
              "revision and artifacts")
        p=build["profiles"]["trnm_pon_node"]
        check(p["debug_assertions"] and p["overflow_checks"] and p["opt_level"]=="3"
              and p["test"] is False and p["debuginfo"]==0,"Node profile")
    check(a["linked"]["trnm_pon_node"]!=b["linked"]["trnm_pon_node"] and a["binary"]!=b["binary"],
          "independent artifacts")
    histories={k:load(folder,f"history-{k}.json") for k in BATCHES}
    scope={str(k):history(histories[k],k,pins) for k in BATCHES}
    for key in ("genesis","network","parameters"):
        check(len({v[key] for v in histories.values()})==1,"common development parameters")
    check(len(m["runs"])==32,"complete paired set")
    rows={k:[] for k in BATCHES}
    bindings={}
    for g in range(8):
        group=load(folder,f"group-{g}.json")
        check(len(group)==4,"four runs")
        results={}
        for i,(s,(label,n,w,owner)) in enumerate(zip(group,plan(g),strict=True)):
            record=m["runs"][4*g+i]
            check((record["group"],record["name"],record["batch"],record["workers"],record["producer"])==
                  (g,label,n,w,owner),"rotated process order")
            results[label,w]=sample(s,record,histories[n])
            name=f"{label}_{owner}_producer"
            count=bindings.setdefault(name,[0]*5)
            for j,value in enumerate(s["authenticated_bindings"]):
                count[j]+=value
        rows[n].append(results)
    return dict(history=scope,**summary(rows,bindings))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?",default=HERE/"observations")
    print(json.dumps(verify(parser.parse_args().folder),indent=1,sort_keys=True))
