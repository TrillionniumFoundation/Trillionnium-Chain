"""Recheck finite conditional bounds, retained data, and conservation of all offered work."""
from copy import deepcopy
from itertools import product
import json

import budget as b
from budget import v,check


def bounds():
    count=0
    for n in range(1,5):
        for limits in product((1,2,3),repeat=n):
            for B in range(3):
                for deadline in range(1,8):
                    # Recursively evaluate the latest admissible release and full service.
                    feasible=[]
                    for spacing in range(5):
                        end=0
                        late=False
                        for i,cost in enumerate(limits):
                            due=i*spacing
                            end=max(end,due+B)+cost
                            late |= end>due+deadline
                        if not late:
                            feasible.append(spacing)
                        count+=1
                    check(b.ex_ante(limits,deadline,B)==min(feasible,default=None),"least robust spacing")
    print("finite spacing cases",count)


def queues():
    trials=0
    for n in range(1,5):
        for upper in product((2,3),repeat=n):
            for w in product((1,2),repeat=n):
                for gaps in product((1,2,3),repeat=n-1):
                    releases=[1]
                    for d in gaps:
                        releases.append(releases[-1]+d)
                    elapsed=b.fifo.replay(releases,w)
                    finish=[r+t for r,t in zip(releases,elapsed)]
                    for i,r in enumerate(releases):
                        observed=sum(y<=r for y in finish[:i])
                        for ack in range(observed+1):
                            # Any older acknowledged prefix is allowed.
                            check(elapsed[i]<=sum(upper[ack:i+1]),"reservation with stale completion report")
                            trials+=1
    print("finite reservation cases",trials)


def records():
    folder=v.HERE/"observations"
    blob=b.report(folder)
    check(blob==(v.HERE/"summary.json").read_bytes(),"regenerate all rates")
    data=json.loads(blob)["stages"]
    check(b.ex_ante(v.costs(128,288),v.D,v.PRODUCTION)==v.a.STAGES["contract"][2],"fixed trial plan")
    check(b.ex_ante(v.costs(128,208),v.D,v.PRODUCTION)==233_544_304,"short window bound")
    for key,(x,meta) in v.read(folder).items():
        s=data[key]
        t=x["tail"]
        rows=t["trace"]
        books=[item[0] for item in t["bookings"]]
        check(s["dropped"]==0 and s["offered"]==len(rows)==len(books)==s["executed"],"no loss")
        check(s["max_outstanding_released"]==max(sum(r[8]<=p[8]<r[14] for r in rows) for p in rows),
              "peak released backlog")
        check(s["max_outstanding_planned"]==max(sum(m[0]<=p[0]<r[14] for m,r in zip(books,rows)) for p in books),
              "peak requested backlog")
        positive=0
        for i,r in enumerate(rows):
            h=r[0]-6
            if h>len(x["rows"]) and (h-1)%16<10:
                check(r[16][-1][0]==h and r[16][-1][3],"full successor credit")
                positive+=256*(r[14]<=books[i][0]+v.D)
        check(positive==s["planned_on_time_positives"],"all positives against original schedule")
        check(s["service_cpu_ns"]==sum(p["period_cpu_ns"] for p in s["period"]),"CPU partition")
        if s["gate"] and not s["service_cap_excess"]:
            check(s["late_ready"]["6"]==0,"conditional receiver guarantee")
    check(data["rapid_cap"]["waited_for_ack"]>0 and
          data["rapid_cap"]["planned_on_time_positives"]<data["rapid_cap"]["live_positives"],
          "retained deferred load")
    print("verified",len(data),"stages")


def inconsistencies():
    raw,_,meta=v.recover(v.HERE/"observations","rapid_cap")
    for op in range(6):
        obj=json.loads(raw)
        t=obj["joining"]["tail"]
        booking=t["bookings"][8][0]
        if op==0:
            booking[0]+=1
        if op==1:
            booking[3]=t["trace"][8][0]
        if op==2:
            booking[4]-=1
        if op==3:
            t["progress"][1]["version"]=1
        if op==4:
            t["progress"][1]["after"][1][3]=True
        if op==5:
            t["bookings"].pop()
        body=v.compact(obj)
        m=deepcopy(meta)
        m["runs"][0]["stdout"]=v.digest(body)
        try:
            v.case("rapid_cap",body,m)
        except ValueError:
            continue
        raise ValueError("changed observation passed")
    print("rejected 6 inconsistent recordings")


if __name__=="__main__":
    bounds()
    queues()
    records()
    inconsistencies()
