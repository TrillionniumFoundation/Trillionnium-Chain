"""Read the same actual completion and demand clocks into two link contracts."""
import argparse
import json
from pathlib import Path
import sys
from reservation import Request,feasibility,earliest
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_pinned_delivery"))
import read_frozen as c
from read_frozen import check,S


def delivery(row):
    name,k,ms,r,x,_=row
    tail=x["tail"]
    tape=tail["requests"]
    n=len(tape)
    check(n==100 and k==120 and len(tail["trace"])==80,"workload")
    projected={}
    for at,source in ((2,"at_receipt"),(5,"after_read")):
        items=[Request(v[at],v[0],v[6][5])for v in tape]
        cases=[]
        for allowance in (S//4,S):
            for flight in (0,S//10):
                answer=feasibility(items,allowance,flight)
                result=dict(allowance=allowance,one_way=flight,**answer)
                # Compare the same complete stream at a fixed offered
                # reservation, preserving any already missed windows.
                for speed in [8,16,32]:
                    service=earliest(items,allowance,flight,speed*10**6)
                    result[str(speed)]=[len(service["misses"]),service["worst_ns"]]
                if answer["bps"]is not None:
                    result["uninterrupted"]=len(answer["uninterrupted"]["misses"])
                    result["ideal"]=answer["ideal"]["worst_ns"]
                cases.append(result)
        projected[source]=cases
    for left,right in zip(*projected.values(),strict=True):
        check(right["bps"]is None or (left["bps"]is not None and left["bps"]<=right["bps"]),
              "later availability cannot improve preemptive reservation")
    return dict(name=name,period=ms,mode=tail["mode"],bytes=sum(q[6][5]for q in tape),**projected)


def report(rows):
    return dict(links=[delivery(r)for r in rows[2:]],qualification="HOLD_NO_GO",production=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,default=c.HERE/"observations")
    a=p.parse_args()
    print(json.dumps(report(c.collect(a.folder)),sort_keys=True,separators=(",",":")))
