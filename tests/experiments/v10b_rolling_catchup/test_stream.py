"""Independent finite enumeration, retained record checks and optional V10b re-execution."""
import argparse
from copy import deepcopy
from itertools import product
import json
from pathlib import Path

import membership as m
import service as s
from service import v,check


def finite():
    windows=0
    for n in range(1,6):
        for cost in product(range(1,4),repeat=n):
            for d in range(1,7):
                good=[]
                for spacing in range(5):
                    jobs=[j*spacing for j in range(n)]
                    explicit=[max(sum(cost[i:j+1])-(jobs[j]-jobs[i]) for i in range(j+1))
                              for j in range(n)]
                    check(explicit==s.replay(jobs,cost),"suffix identity")
                    if max(explicit)<=d:
                        good.append(spacing)
                    windows+=1
                check(s.spacing(cost,d)==min(good,default=None),"least spacing")
    intervals=0
    for lo in range(-4,15):
        for hi in range(lo+1,17):
            for d in range(32):
                left,right=s.crossing(lo,hi,d)
                for gap in range(9):
                    check((left<=gap<=right)==(6*gap+lo<=d<6*gap+hi),"same-tick membership")
                    intervals+=1
    print("finite",windows,intervals)


def records(root):
    folder=v.HERE/"observations"
    data=v.read(folder)
    blob=s.report(folder)
    check(blob==(v.HERE/"summary.json").read_bytes(),"regenerate service table")
    z=json.loads(blob)
    check(z["original_threshold_reproduced"],"published threshold")
    check(z["fit_intersection_ns"][0]<=954_000_000<=z["fit_intersection_ns"][1],"chosen interior")
    # Check both ends separately. The opening of the next qualified interval is exclusive.
    max_leave=6*954_000_000+max(z["first_cut"][k]["offsets_ns"][0] for k in ("paced","steady"))
    min_join=6*954_000_000+min(z["first_cut"][k]["offsets_ns"][1] for k in ("paced","steady"))
    d=6*v.SECOND
    check(d-max_leave==49_819_873 and min_join-d-1==41_347_325,"two distinct bounds")
    r=z["fitted_offset_margin_ns"]
    check(max_leave+r<=d<min_join-r and not (max_leave+r+1<=d<min_join-r-1),"tight margin")
    check(z["stages"]["busy"]["late"]=={"6":12,"8":0},"dense baseline")
    check([t["observed"]["late"]["6"] for t in z["held_out"].values()]==[0,4,0],
          "all held out observations")
    for trial,x in data.items():
        rows,releases,work,delays=s.trace(x)
        held=[sum(t[8]<=r<t[14] for t in rows) for r in releases]
        check(max(held)==z["stages"][trial]["peak_held_packets"],"outstanding count by interval")
        for j,age in enumerate(delays):
            check(age==max(sum(work[i:j+1])+releases[i]-releases[j] for i in range(j+1)),
                  "all finite suffixes")
    cohort=(v.HERE/"cohort.json").read_bytes()
    if root:
        check(cohort==m.report(folder,root.resolve()),"original checker replay")
    group=json.loads(cohort)
    check(group["qualification"]=="HOLD_NO_GO" and len(group["rows"])==64,"declared scope")
    for item in group["rows"]:
        name=item["stage"]
        if name in ("renew","renew2") and item["seconds"]==6:
            held=129 in item["reader_present_at_live_cuts"]
            expected=not (item["renew"] and z["first_cut"][name]["inside"])
            check(held==expected,"exact first maturity under both owner declarations")
    print("verified",len(data),"stages",len(group["rows"]),"membership projections",bool(root))


def changed():
    folder=v.HERE/"observations"
    raw,_,meta=v.recover(folder,"renew")
    obj=json.loads(raw)
    for op in range(4):
        o=deepcopy(obj)
        tail=o["joining"]["tail"]
        if op==0:
            tail["progress"]["after"][1][3]=True
        if op==1:
            tail["progress"]["times"][3]=tail["progress"]["times"][4]
        if op==2:
            tail["trace"][7][15]+=256
        if op==3:
            tail["rechecked"].pop()
        modified=v.compact(o)
        altered=deepcopy(meta)
        altered["runs"][0]["stdout"]=v.digest(modified)
        try:
            v.case("renew",modified,altered)
        except ValueError:
            continue
        raise ValueError("unexpected acceptance of changed observation")
    print("rejected 4 inconsistent measurement records")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    args=p.parse_args()
    finite()
    records(args.source)
    changed()
