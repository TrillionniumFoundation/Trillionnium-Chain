"""Deterministic evidence checks. Wall, CPU and resident samples are retained as observations."""
from pathlib import Path
import json
from fractions import Fraction as F

from service import ARMS,check,compact,digest,CARRY,FEATURE

HERE=Path(__file__).resolve().parent


def counts(outcomes,arm):
    sizes=[row[0] for rows in outcomes["files"].values() for row in rows]
    n=sum(sizes)
    active=sum((k-1)//8 for k in sizes)
    reloads=sum(4*t*(t+1) for t in ((k-1)//8 for k in sizes))
    checks=[*range(512,n,512),n]
    duplicates=n//32+active+2*len(checks)
    changed=arm in ("alternate","reset","scan","sum")
    return dict(accepted=n,duplicates=duplicates,receipt_probes=n+duplicates,
                progress_probes=n,progress_hits=n-len(sizes),audit_receipts=sum(checks),
                switches=active if changed else 0,migration_reads=reloads if arm=="scan" else 0,
                migration_projections=reloads if arm=="scan" else active if arm=="sum" else 0)


def verify(data,expected):
    check(data["worker"]==digest((HERE/"service.py").read_bytes()),"worker")
    check(data["source"]==expected["inputs"],"source")
    wanted=ARMS+ARMS[::-1]
    check([trial["arm"] for trial in data["trials"]]==list(wanted),"complete paired order")
    common=None
    for trial in data["trials"]:
        arm=trial["arm"]
        stats=trial["counts"]
        check(trial["receipt"]==expected["outcomes"][ARMS.index(arm)],"joint output digest")
        for k,value in counts(expected,arm).items():
            check(stats.get(k,0)==value,"count "+k)
        check(stats["audit_progress"]>0,"full progress check")
        if common is None:
            common=stats["audit_progress"]
        check(common==stats["audit_progress"],"common reopening work")
        check(len(trial["sizes"])==5 and all(all(v>=0 for v in s) for s in trial["sizes"]),"size scan")
        t=trial["clock"]
        check(t["campaign"][0]==1 and t["duplicate"][0]==stats["duplicates"] and
              t["reopen"][0]==4 and t["steady"][0]+t.get("switch",[0])[0]==stats["accepted"] and
              t.get("migration",[0])[0]==t.get("switch",[0])[0]==stats.get("switches",0),
              "timer coverage")
        for i in (1,2):
            check(t["campaign"][i]>=sum(v[i] for k,v in t.items() if k not in ("migration","campaign")),
                  "additive timer boundary")
            check(t.get("migration",[0,0,0])[i]<=t.get("switch",[0,0,0])[i],"nested migration")
        check(trial["peak_process_kib"]>0,"process resident high water")
    return common


def compare(data,expected):
    audit=verify(data,expected)
    c=counts(expected,"scan")
    compare=[]
    for block in (data["trials"][:7],data["trials"][7:]):
        index={t["arm"]:t for t in block}
        def elapsed(arm,key,axis):
            t=index[arm]["clock"]
            if key=="service":
                return sum(t.get(k,[0,0,0])[axis] for k in ("steady","switch","duplicate"))
            return t[key][axis]
        comparisons={}
        for a,b,key in (("run","raw","campaign"),("carry","run","campaign"),
                        ("sum","scan","campaign"),("sum","scan","service"),
                        ("sum","scan","migration"),("sum","scan","switch")):
            comparisons[a+"_over_"+b+"_"+key]=[
                round(elapsed(a,key,i)/elapsed(b,key,i),6) for i in (1,2)]
        compare.append(comparisons)
    return dict(carry_record=CARRY.size,scan_input_bytes=c["migration_reads"]*FEATURE.size,
                extra_carry_bytes=[CARRY.size*v for v in
                                  (c["accepted"],c["progress_hits"],audit)],
                audit_progress=audit,ratios=compare)


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--observations",type=Path,default=HERE/"observations.json")
    x=json.loads(p.parse_args().observations.read_bytes())
    y=json.loads((HERE/"outcomes.json").read_bytes())
    print(json.dumps(compare(x,y),sort_keys=True))
