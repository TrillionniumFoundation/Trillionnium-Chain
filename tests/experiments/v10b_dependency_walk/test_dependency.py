"""Check source restoration, the finite schedule and both complete native receipts."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import analyze_dependency as z
import finite
import setup_dependency as setup
from analyze_dependency import a,check,v


def source(root):
    check(a.digest((a.HERE/"PLAN.md").read_bytes())=="eabddb25693b015bd5e5494aab864073d967dbfd5c2cced471676c5eb567570f",
          "fixed test specification")
    check(a.digest(a.generate())==a.PIN,"external driver")
    if root is None:
        return
    old,new=setup.audit(root.resolve(),False)
    check(new.startswith(old) and {setup.PATH:a.digest(new)}==a.PATCHED,"only appended reader")
    def body(raw,name):
        text=raw.decode()
        index=text.index("fn "+name+"(")
        return text[index:text.index("\n}",index)+2]
    names=("load_observed","native_block_with_cache","visit_deltas","stored_delta_root_observed",
           "verify_record","verify_history_with_readback")
    for name in names:
        copy=body(new,"dep_"+name)
        copy=copy.replace("\n    plans: &mut DepPlans<'_>,","")
        for key in names:
            copy=copy.replace("dep_"+key+"(plans, ",key+"(")
            copy=copy.replace("dep_"+key+"(plans,\n",key+"(\n")
        copy=copy.replace("fn dep_","fn ").replace("plans.prepare_cached","db.prepare_cached")
        copy=copy.replace(" = plans\n            .prepare_cached"," = db\n            .prepare_cached")
        if "        if plans.probe {" in copy:
            copy=copy[:copy.index("        if plans.probe {")]+copy[copy.index("        match record.parent {"):]
        check(copy==body(old,name),"restored "+name)


def check_prior_shape():
    # This is a separate observed workload. No prior timings enter the new pairs.
    prior=a.HERE.parent/"v10b_history_scope"/"summary.json"
    if not prior.is_file():
        return
    data=json.loads(prior.read_bytes())
    for name,other in (("smoke","smoke"),("long","traced")):
        n,last,*_=a.STAGES[name]
        record=data[other]
        observed=record["scope"]["combined"]
        check([record["first"],record["last"]]==[n+1,last],"same height span")
        points=sum(observed[k] for k in ("records","blocks","parents","iterations"))
        check(points==sum(15*h+4 for h in range(n+1,last+1)),"three distinct loop prefixes")
        check(observed["packet_bytes"]==sum(2*v.volume(h)+v.volume(h-1) for h in range(n+1,last+1)),
              "prior logical packet volume")
        print("prior",name,points,observed["packet_bytes"])


def negative():
    raw,_,meta=v.recover(a.HERE/"observations","smoke")
    for i in range(12):
        obj=json.loads(raw)
        t=obj["joining"]["tail"]
        w=t["walks"]
        d=t["dependencies"]
        if i==0:
            d[2][0]+=1
        if i==1:
            d[3][2]-=1
        if i==2:
            d[4][4]-=1
        if i==3:
            w[1][4]-=1
        if i==4:
            w[2][5][0]-=1
        if i==5:
            w[3][6][0]+=1
        if i==6:
            w[1],w[2]=w[2],w[1]
        if i==7:
            w[6][8][v.v.prior.FIELDS.index("delta_rows_observed")]+=1
        if i==8:
            w[6][8][v.v.prior.FIELDS.index("record_calls")]-=1
        if i==9:
            t["peak"]=2*1024*1024
        if i==10:
            t["walk_ns"]=0
        if i==11:
            w[8][8][v.v.prior.FIELDS.index("atomic_calls")]+=1
        changed=v.compact(obj)
        m=deepcopy(meta)
        m["runs"][0]["stdout"]=a.digest(changed)
        try:
            v.case("smoke",changed,m)
        except ValueError:
            continue
        raise ValueError("inconsistent observation was accepted")
    print("rejected twelve changed observations")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    args=parser.parse_args()
    source(args.source)
    print(finite.check_domain())
    check_prior_shape()
    raw=z.table(a.HERE/"observations")
    check(raw==(a.HERE/"summary.json").read_bytes(),"same paired tables")
    for r in json.loads(raw).values():
        check(r["new_distinct_confirmed"]==r["onward"]//16*2560 and
              r["all_rechecked"]==r["height"]//16*2560,"ordinary confirmation denominator")
        check(r["loop_queries"]==5*r["height"]+3,"SQL request count")
        for effect in r["pairs"].values():
            check(effect["placed_before"]["n"]==effect["placed_after"]["n"]==6,"balanced positions")
            check(effect["change_ns"]==effect["first_cycle"]["change_ns"]+
                  effect["second_cycle"]["change_ns"],"both cycles")
    negative()
    print("verified two processes, two dependency probes and 72 timed walks")


if __name__=="__main__":
    main()
