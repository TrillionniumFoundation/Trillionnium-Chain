"""Check source restoration, the native cancellation cases and all live receipt pairs."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import analyze_lease as z
import native_tests
import lease_counts
import reconcile
import setup_lease as setup
from analyze_lease import a,check,v


def source(root):
    check(a.digest((a.HERE/"PLAN.md").read_bytes())=="bf3f384b4cf581a20ae8894db4e49765da9d6705fd9039ed75a40dc2fd5daef7",
          "fixed test specification")
    check(a.digest(a.generate())==a.PIN,"external driver")
    if root is None:
        return
    old,new=setup.audit(root.resolve(),False)
    control=old.replace(b"pub(super) fn verify_history_with_readback(",b"fn original_history_with_readback(")
    check(new.startswith(control) and {setup.PATH:a.digest(new)}==a.PATCHED,"original control and appended reader")
    text=new[len(control):].decode()
    for pattern in ("mode == 0 || db.is_autocommit() || cache.is_none()",
                    "db, settings, block, &mut checked, cache, readback",
                    "handle.clear_bindings()","self.db.prepare_cached(sql)?"):
        check(pattern in text,"required live condition")
    check(text.count("db, settings, block, &mut checked, cache, readback")==2,"same callback wrapper")
    check("TRNM_DEV_LEASE_TEST_MODE" in text[text.index("#[cfg(test)]"):],"test-only environment")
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
        check(copy==body(old,name),"restored "+name)


def altered(folder):
    raw,_,meta=v.recover(folder,"smoke_leased")
    for i in range(10):
        obj=json.loads(raw)
        t=obj["joining"]["tail"]
        meter=t["meters"][1]
        if i==0:
            meter[0][0]+=1
        if i==1:
            meter[0][1]=0
        if i==2:
            meter[0][2]=1
        if i==3:
            meter[1][3]-=1
        if i==4:
            meter[0][7]+=1
        if i==5:
            meter[3][v.v.prior.FIELDS.index("record_calls")]-=1
        if i==6:
            meter[4][v.v.prior.FIELDS.index("atomic_calls")]-=1
        if i==7:
            t["peak"]=2*1024*1024
        if i==8:
            t["progress"][2]["before"][0][3]=False
        if i==9:
            t["trace"][-1][15]-=256
        changed=v.compact(obj)
        m=deepcopy(meta)
        m["runs"][0]["stdout"]=a.digest(changed)
        try:
            v.case("smoke_leased",changed,m)
        except ValueError:
            continue
        raise ValueError("changed observation accepted "+str(i))
    print("rejected ten inconsistent live observations")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    parser.add_argument("--smoke-only",action="store_true")
    args=parser.parse_args()
    path=a.HERE/"short" if args.smoke_only else a.HERE
    folder=path/"observations"
    source(args.source)
    record=json.loads((a.HERE/"native.json").read_bytes())
    checks=native_tests.verify(record)
    print("finite",lease_counts.finite(),"ordered stops",lease_counts.native_cuts(record))
    print("progress",lease_counts.panels(v.read(folder,args.smoke_only)))
    mix=reconcile.report(folder,args.smoke_only)
    check(mix==(path/"reconciliation.json").read_bytes(),"exact trace decomposition")
    print("native pairs",len(checks),"incomplete routed walks",sum(c["uncompleted"] for c in checks))
    raw=z.report(folder,args.smoke_only)
    check((path/"summary.json").read_bytes()==raw,"same live summary")
    runs=json.loads(raw)["runs"]
    for label,q in json.loads(mix).items():
        check(len(q["cases"])==16 and sum(c["measured"] for c in q["cases"])==2,"observed and mixed traces")
        for item,tag in ((q["cases"][0],"native"),(q["cases"][15],"leased")):
            s=runs[label+"_"+tag]
            check(item["span_ns"]==s["span_ns"] and
                  item["within_inclusion_due"]==s["clocks"]["inclusion_due"]["within_six"] and
                  item["within_inclusion_ready"]==s["clocks"]["inclusion_ready"]["within_six"],
                  "measured ends and clocks")
    for key,s in runs.items():
        n,last,interval,_,_,mode=a.STAGES[key]
        count=last-n
        check(s["offered"]==s["processed"]==count and s["confirmations"]==2560*(count//16)
              and s["reopened"]==2560*(last//16),"all transfers")
        if mode==2:
            check(sum(s["projection_reads"])==sum(15*h+4 for h in range(n+1,last+1))
                  and sum(s["projection_checkouts"])==12*count,"all ordered reads and checkouts")
        else:
            check(s["projection_reads"] is s["projection_checkouts"] is None,"plain checkout not sampled")
        check(s["clocks"]["inclusion_due"]["within_six"]<=s["clocks"]["inclusion_ready"]["within_six"]
              and s["clocks"]["inclusion_due"]["within_eight"]<=s["clocks"]["inclusion_ready"]["within_eight"],
              "age from earlier scheduled release is no smaller")
    altered(folder)
    print("verified live pairs",len(runs)//2)


if __name__=="__main__":
    main()
