"""Replay all exact logical counts. Timing observations are host-specific."""
import argparse
from collections import Counter
from pathlib import Path
import json

from checkpoint import HERE,OLD,PERIODS,ORDER,STEPS,FEATURE,CARRY,check,compact,digest,pins


def cost_model(ledger,arm):
    extra=arm=="boundary"
    n=ledger["accepted"]
    cuts=ledger["switches"]
    return dict(accepted=n,duplicates=ledger["duplicates"],receipt_probes=n+ledger["duplicates"],
                progress_probes=n,progress_hits=ledger["progress_hits"],switches=cuts,
                migration_reads=ledger["suffix" if extra else "full"],
                migration_projections=ledger["full"] if arm=="scan" else cuts,
                checkpoint_probes=cuts if extra else 0,checkpoint_hits=ledger["checkpoint_hits"] if extra else 0,
                checkpoint_writes=cuts if extra else 0,audit_receipts=ledger["audit_receipts"],
                audit_progress=ledger["audit_progress"],audit_checkpoints=ledger["checkpoints"] if extra else 0)


def payload(ledgers):
    counts=Counter()
    for row in ledgers:
        counts.update(row)
    uncut=counts["full"]*FEATURE.size
    suffix=counts["suffix"]*FEATURE.size
    incremental={k:counts[k]*CARRY.size for k in ("switches","checkpoint_hits","checkpoints")}
    saved=uncut-suffix-sum(incremental.values())
    last=ledgers[-1]["checkpoints"]*CARRY.size
    return dict(full=uncut,suffix=suffix,incremental=incremental,net_saving=saved,
                additional_audits_strictly_positive=(saved-1)//last if last else None)


def readback(report):
    pins()
    check(report["worker"]==digest((HERE/"checkpoint.py").read_bytes()),"worker digest")
    check(report["design"]==digest((HERE/"DESIGN.md").read_bytes()),"design digest")
    old=json.loads((OLD/"outcomes.json").read_bytes())
    check(report["fixture"]==old["inputs"],"same inputs")
    check(report["reference"]["fixed"]["outputs"][-1]==old["outcomes"][5],"same receipt stream")
    sizes=[r[0] for rows in old["files"].values() for r in rows]
    check(len(report["samples"])==60,"complete paired samples")
    index=0
    output={}
    for plan in PERIODS:
        cuts=[]
        tails=[]
        files=0
        for size in sizes:
            a=0
            k=0
            while True:
                gap=PERIODS[plan][k%len(PERIODS[plan])]
                if a+gap>=size:
                    break
                k+=1
                a+=gap
                cuts.append(a)
                tails.append(gap)
            files+=k>0
        ledger=report["reference"][plan]["cost"]
        check(sum(x["switches"] for x in ledger)==len(cuts) and
              sum(x["full"] for x in ledger)==sum(cuts) and
              sum(x["suffix"] for x in ledger)==sum(tails) and
              max(x["max_full"] for x in ledger)==max(cuts) and
              max(x["max_suffix"] for x in ledger)==max(tails) and
              ledger[-1]["checkpoints"]==files,"independent per-file exposure")
        output[plan]=dict(bytes=payload(ledger),full_max=max(cuts),tail_max=max(tails),passes=[])
    for order in (ORDER,ORDER[::-1]):
        total={key:Counter() for key in order}
        elapsed={key:[] for key in order}
        for j in range(5):
            for plan,arm in order:
                row=report["samples"][index]
                index+=1
                ref=report["reference"][plan]["cost"][j]
                check(ref["audit_receipts"]==STEPS[j] and ref["accepted"]==STEPS[j+1]-STEPS[j],
                      "cold scope")
                check(Counter(row["counts"])==Counter(cost_model(ref,arm)),"row conservation")
                check(row["max_tail"]==ref["max_suffix" if arm=="boundary" else "max_full"],"read ceiling")
                t=row["clock"]
                check(t["store"][0]==1 and t.get("audit",[0])[0]==(j>0),"cold replay")
                check(t.get("switch",[0])[0]==t.get("migration",[0])[0]==ref["switches"],
                      "migration timer")
                check(t.get("steady",[0])[0]==ref["accepted"]-ref["switches"] and
                      t["duplicate"][0]==ref["duplicates"],"request count")
                check(row["elapsed"]>=t["store"][1] and row["rss_kib"]>0,"process resources")
                elapsed[plan,arm].append(row["elapsed"])
                a=total[plan,arm]
                for field in ("elapsed","cpu_ns"):
                    a[field]+=row[field]
                for k in ("store","steady","switch","migration","duplicate","audit"):
                    a[k]+=t.get(k,[0,0,0])[1]
                    a[k+"_cpu"]+=t.get(k,[0,0,0])[2]
                a["peak_kib"]=max(a["peak_kib"],row["rss_kib"])
                a["db"]=max(a["db"],row["sizes"][0])
                a["footprint"]=max(a["footprint"],sum(row["sizes"]))
        for plan in PERIODS:
            result={arm:dict(total[plan,arm]) for arm in ("scan","fold","boundary")}
            ratios={}
            for arm in ("scan","fold"):
                ratios["boundary_over_"+arm]={k:round(result["boundary"][k]/result[arm][k],6)
                  for k in ("elapsed","cpu_ns","store","steady","migration","switch","audit")}
            diagnostic={}
            for arm in ("scan","fold"):
                saving=[a-b for a,b in zip(elapsed[plan,arm],elapsed[plan,"boundary"],strict=True)]
                diagnostic[arm]=dict(by_slice=saving,faster_slices=sum(x>0 for x in saving),
                                     leave_one_min=sum(saving)-max(saving),
                                     leave_one_max=sum(saving)-min(saving))
            output[plan]["passes"].append(dict(totals=result,ratios=ratios,sensitivity=diagnostic))
    return output


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--observations",type=Path,default=HERE/"observations.json")
    args=p.parse_args()
    x=readback(json.loads(args.observations.read_bytes()))
    print(json.dumps(x,sort_keys=True))
