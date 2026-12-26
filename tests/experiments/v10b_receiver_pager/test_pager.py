"""Check sealed inputs, accounting, signed receipt identity and both deadline origins."""
import argparse
from copy import deepcopy
from itertools import product
import json
from pathlib import Path

import analysis as z
import pager_setup as setup
from analysis import check,p,b

PLAN="60168257ca432b6a27b159fc6d3cabcd2fe30a8fe783eb8a8a43c9218ae2bf5b"


def enumerate_prefix():
    cases=0
    for start in range(6):
        for n in range(1,5):
            for gaps in product((0,1,3),repeat=n):
                arrivals=[]
                current=0
                for d in gaps:
                    current+=d
                    arrivals.append(current)
                for costs in product((1,2),repeat=n):
                    clock=start
                    rows=[]
                    for a,w in zip(arrivals,costs,strict=True):
                        clock=max(clock,a)+w
                        rows.append([0]*8+[a]+[0]*5+[clock])
                    x=dict(rows=[[start]],tail=dict(trace=rows))
                    check(z.trace(x)[2]==list(costs),"actual startup overlap")
                    cases+=1
    print("finite prefix cases",cases)


def records(source):
    check(setup.digest((p.HERE/"PLAN.md").read_bytes())==PLAN,"original trial order")
    if source:
        check(setup.pins(source.resolve(),False)==p.a.PATCHED,"two exact additions")
    folder=p.HERE/"observations"
    blob=z.report(folder)
    check(blob==(p.HERE/"summary.json").read_bytes(),"regenerate summary")
    check(z.report(folder,periods=True)==(p.HERE/"periods.json").read_bytes(),"regenerate period table")
    summary=json.loads(blob)
    groups=p.read(folder)
    for name,(x,m) in groups.items():
        s=summary["stages"][name]
        t=x["tail"]
        r=t["trace"]
        due=[k[0] for k,tick in t["bookings"]]
        expected=0
        for i,row in enumerate(r):
            if i%16>=6:
                check(row[16][-1][3],"full original depth")
                expected+=256*(row[14]<=due[i]+b.D)
        check(expected==s["totals"]["on_time_positive"],"planned positives")
        check(len(r)==s["totals"]["offered"]==s["totals"]["realized"],"no discarded work")
        check(s["account"]["ordinary"]==[s["overall"][k] for k in ("hits","misses","writes","spills")],
              "disjoint counter totals")
        check(len(s["overall"]["after_handover_bytes"])==4 and
              s["overall"]["owner"]["verify_history_calls"]==3*len(r),"all checks retained")
        payload=s["payload"]
        repeated=0
        length=0
        n=len(x["rows"])
        for j in range(1,n+len(r)+1):
            packet=49508+(201*256 if (j-1)%16<10 else 0)
            if j>n:
                repeated+=3*length+5*prior+6*packet
            length+=packet
            prior=packet
        check(repeated==payload["packet_bytes"] and length==payload["final_payload_bytes"],"byte coverage")
        check(payload["first_payload_over_target"]==(24 if name.endswith("default") else 615),
              "nominal target crossing")
        for meter in t["meters"]:
            check(meter[1][6]>=meter[0][6] and meter[1][7]>=meter[0][7],"read-only counters")
    for group,cases in summary["counterfactuals"].items():
        check(len(cases)==8 and sum(q["measured"] for q in cases)==2,"full three-factor comparison")
        for q in cases:
            if q["measured"]:
                name=group+("_large" if q["arrivals"] else "_default")
                actual=summary["stages"][name]["totals"]
                check(q["late"]==actual["late_plan"] and q["timely_rate"]==actual["planned_on_time_rate"],
                      "actual diagonal")
    print("verified",len(groups),"runs")


def changes():
    raw,_,meta=p.recover(p.HERE/"observations","dense_large")
    for i in range(6):
        obj=json.loads(raw)
        t=obj["joining"]["tail"]
        if i==0:
            t["meters"][0][0][0]=-2000
        if i==1:
            t["meters"][6][2]=None
        if i==2:
            t["meters"][7][1][7]=0
        if i==3:
            t["meters"][8][0][3]=1
        if i==4:
            t["meters"][9][1][11]=2*1024*1024
        if i==5:
            t["progress"][1]["before"][1][3]=True
        body=p.compact(obj)
        m=deepcopy(meta)
        m["runs"][0]["stdout"]=p.digest(body)
        try:
            p.case("dense_large",body,m)
        except ValueError:
            continue
        raise ValueError("accepted altered measurement")
    print("rejected six altered observations")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    args=parser.parse_args()
    enumerate_prefix()
    records(args.source)
    changes()
