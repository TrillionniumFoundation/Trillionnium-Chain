"""Independent stock, timing attribution, comparator and round-trip checks."""
from copy import deepcopy
from itertools import combinations_with_replacement
import json

import windows as w
from windows import b,v,check


def enumerated():
    count=0
    for n in range(1,4):
        sequences=list(combinations_with_replacement(range(5),n))
        for a in sequences:
            for r in sequences:
                if any(i>j for i,j in zip(a,r)):
                    continue
                for c in sequences:
                    if any(i>j for i,j in zip(r,c)):
                        continue
                    for t in range(6):
                        check(w.stock(a,r,c,t)==[sum(p<=t for p in a),sum(p<=t<q for p,q in zip(a,r)),
                                                  sum(p<=t<q for p,q in zip(r,c)),sum(p<=t for p in c)],
                              "pointwise conservation")
                        count+=1
    print("finite cut cases",count)


def controls():
    folder=v.HERE/"observations"
    blob=w.report(folder)
    check(blob==(v.HERE/"summary.json").read_bytes(),"same derived report")
    z=json.loads(blob)
    samples=v.read(folder)
    for name,(x,m) in samples.items():
        s=z["stages"][name]
        t=x["tail"]
        n=len(x["rows"])
        costs=b.fifo.trace(x)[2]
        check(sum(sum(k["phase_ns"].values()) for k in s["segments"])==sum(costs),"all service time")
        check(sum(k["cpu_ns"] for k in s["segments"])==s["totals"]["service_cpu_ns"],"all CPU")
        check([h for seg in s["segments"] for h in seg["excess_heights"]]==s["totals"]["service_cap_excess"],
              "cost envelope by segment")
        for horizon in s["horizons"]:
            j=horizon["N"]
            rows=t["trace"][:j]
            plan=[b[0] for b,tick in t["bookings"][:j]]
            for attr,cut in [("at_last_plan",plan[-1]),("at_last_release",rows[-1][8]),
                             ("at_last_deadline",plan[-1]+w.D)]:
                direct=[j,sum(r[8]>cut for r in rows),sum(r[8]<=cut<r[14] for r in rows),sum(r[14]<=cut for r in rows)]
                check(horizon[attr]==direct and sum(direct[1:])==j,"all window endpoints")
            ontime=sum(256 for i,r in enumerate(rows) if i%16>=6 and r[14]-plan[i]<=w.D)
            check(ontime==horizon["on_time_positives"] and horizon["total_positives"]==j//16*2560,"batch credit")
            check(horizon["admissible_spacing_ns"]==b.ex_ante(v.p.costs(n,n+j),w.D,w.PRODUCTION),"window formula")
        if name!="smoke":
            check(s["horizons"][1]["admissible_spacing_ns"]==268_867_925 and
                  s["horizons"][3]["admissible_spacing_ns"]==286_363_637,"frozen bounds")
        last=s["horizons"][-1]
        check(last["plan_late"]==s["totals"]["late_plan"] and last["ready_late"]==s["totals"]["late_ready"],
              "entire deadlines")
    for row in z["comparisons"]:
        if row["measured"]:
            s=z["stages"][row["release"]]["totals"]
            check(row["timely"]==s["planned_on_time_positives"] and row["late_original"]==s["late_plan"]
                  and row["late_ready"]==s["late_ready"],"diagonal equality")
    check(len(z["comparisons"])==8 and sum(m["measured"] for m in z["comparisons"])==2,"complete contrast")
    print("verified",len(samples),"processes and 8 comparisons")


def changes():
    raw,_,meta=v.recover(v.HERE/"observations","long_bound")
    for key in range(5):
        o=json.loads(raw)
        t=o["joining"]["tail"]
        if key==0:
            t["progress"][2]["epoch"]=2
        if key==1:
            t["progress"][3]["version"]=1
        if key==2:
            t["progress"][3]["before"][1][3]=True
        if key==3:
            t["bookings"][-1][0][0]+=1
        if key==4:
            t["trace"].pop()
        altered=v.compact(o)
        m=deepcopy(meta)
        m["runs"][0]["stdout"]=v.digest(altered)
        try:
            v.case("long_bound",altered,m)
        except ValueError:
            continue
        raise ValueError("accepted inconsistent record")
    print("rejected 5 inconsistent observations")


if __name__=="__main__":
    enumerated()
    controls()
    changes()
