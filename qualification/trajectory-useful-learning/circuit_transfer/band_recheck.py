"""Recompute two arms, deletion responses, arrival savings and downside from pinned aggregates."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys

import twenty_check as t
from cluster import check


PINS = {"band":"ce70b973b414f91975cde0e50f76f1f4554363db1e7ac728fc407e22e902ffcb",
        "fixed":"0aad48863d02aeb1c802bb17c67fa672bb6c8501b921569b71abdafec9c299f5",
        "band_history":"debcd02888d7e679cea0e23236541409fd8afaca5102c5860b8759544eac6179",
        "narrow_history":"2d7b3a5c72b3c72c1c27846731ca99684ee040dddf14ffe9cd935fb08f93e7f0"}


def audit(data,bands,key,name,mode):
    x = data[name]
    obs = t.parse(x["frames"],key)
    check(t.advance(obs)==x["advance"]==(name!="uninformative"))
    check(t.policy(obs)==x["arms"]["primary"] and t.stress(obs)==x["sensitivity"])
    for i in range(20):
        check(t.policy(obs[:i]+obs[i+1:])==x["arms"]["without_"+str(i)])
    costs = x["meter"]
    members = x["members"]
    check(len(members)==len(x["splits"])==20)
    paused = not t.advance(obs)
    count = costs["attempts"]-costs["failed"]
    check(count==(8 if paused else 4096)*20)
    check(6*costs["attempts"]+costs["arrivals"]==costs["total_calls"])
    for v,person in zip(x["splits"],members):
        if paused:
            check(v is None)
        else:
            check(0<=v["errors"]<=2176 and 2176<=v["attempts"]<=v["arrivals"]<=person["tasks"])
            want = next(k for cap,k in bands if cap>v["errors"]) if mode=="band" else None
            check(want==v["selected"])
    whole = x["scores"]["adaptive"]
    for v in [*members,whole]:
        check(abs(v["max_total"]/(3200*v["tasks"])-v["per_task"])<1e-14)
    check(sum(v["tasks"] for v in members)==costs["arrivals"]==whole["tasks"])
    check(sum(v["at_zero"] for v in members)==whole["at_zero"])
    return dict(arrivals=whole["tasks"],individual=[v["tasks"] for v in members],
                at_zero=str(F(whole["at_zero"],3200)),net=str(F(whole["max_total"],3200)),
                negative=sum(v["max_total"]<0 for v in members),gain=whole["per_task"],
                stress=sum(x["sensitivity"].values()),observations=count,selection=t.policy(obs))


def run(root):
    data = {}
    for key,digest in PINS.items():
        buf = (root/(key+".json")).read_bytes()
        check(sha256(buf).hexdigest()==digest)
        data[key] = json.loads(buf)
    v,u = data["band"],data["fixed"]
    size = v["unit"]
    check(v["n"]==2176 and v["b"]==4096 and v["first"]==35 and size==10**15)
    upper = 1-(1-F(v["single_upper"],size))**20+F(20*v["late_upper"]+v["short_upper"],size)
    lower = 1-(1-F(u["individual_lower"],size))**20-F(20*u["over_upper"]+u["short_upper"],size)
    check(upper<F(1,20)<lower)
    check(abs(upper-F(v["joint_upper"],size))<=F(42,size))
    check(abs(lower-F(u["joint_lower"],size))<=F(42,size))
    wait = F(v["expected_arrivals_upper"])
    check(v["expected_arrivals_ceiling"]-1<wait<=v["expected_arrivals_ceiling"]<u["arrivals"])
    a,b = data["band_history"],data["narrow_history"]
    check(a["seed"]==b["seed"] and all(x["simulated"] and not(x["payment"] or x["production"])
                                     for x in (a,b)))
    out = []
    for key,name in enumerate(("normal","inverted","uninformative"),3500):
        x,y = [audit(r,v["bands"],key,name,r["mode"]) for r in (a,b)]
        pairs = list(zip(x.pop("individual"),y.pop("individual")))
        out.append(dict(group=name,band=x,narrow=y,fewer=sum(i<j for i,j in pairs),
                        savings=str(1-F(x["arrivals"],y["arrivals"]))))
    return dict(rows=out,bands_upper=str(upper),fixed_lower=str(lower),source=PINS,paid=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
