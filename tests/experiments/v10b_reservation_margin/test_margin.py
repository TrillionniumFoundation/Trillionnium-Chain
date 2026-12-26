"""Independent finite checks on monotone starts and all original observations."""
from itertools import product
from copy import deepcopy
import json

import sensitivity as s
from sensitivity import v,check


def exhaustive():
    count=0
    for n in range(1,5):
        for bounds in product((1,2),repeat=n):
            for step in range(4):
                for costs in product((1,2),repeat=n):
                    for jitter in product((0,1),repeat=n):
                        plan=[step*i for i in range(n)]
                        first=s.replay(plan,jitter,[1]*n,costs,bounds,4)
                        larger=[x+1 for x in bounds]
                        second=s.replay(plan,jitter,[1]*n,costs,larger,4)
                        check(all(a<=b for pair in zip(first,second) for a,b in zip(*pair)),"monotone")
                        for i,prefix in enumerate(s.prefixes(larger,4)):
                            check(prefix==min(k for k in range(i+1) if sum(larger[k:i+1])<=4),"minimal prefix")
                            check(second[1][i]-second[0][i]<=4,"conditional release deadline")
                            count+=1
    print("finite cases",count)


def observed():
    folder=v.HERE/"observations"
    obj=s.report(folder)
    check(obj==(v.HERE/"summary.json").read_bytes(),"derived output")
    data=json.loads(obj)
    for kind,bundle in data["trials"].items():
        if kind=="margin":
            _,x,_=v.recover(folder,"margin")
        else:
            _,x,_=v.prior.recover(v.prior.HERE/"observations","middle_cap")
        r=x["tail"]["trace"]
        booked=x["tail"]["bookings"]
        a=bundle["observed"]
        check(bundle["offered"]==len(r)==320 and bundle["all_positive"]==51_200 and
              bundle["credited_total"]==71_680,"all transfer counts")
        check(a["max_total"]==max(t[14]-p[0] for t,(p,_) in zip(r,booked)),"fixed schedule")
        check(a["max_wait"]==max(t[14]-t[8] for t in r),"release time")
        check(a["timely"]==sum(ans[4] for row,(p,_) in zip(r,booked) if row[14]-p[0]<=s.D
                              for ans in row[16] if ans[3]),"on-time numerator")
    check(len(data["observed_phase_ns"])==4,"every phase")
    print("verified all actual and replayed schedules")


def changes():
    raw,_,meta=v.recover(v.HERE/"observations","margin")
    for i in range(4):
        obj=json.loads(raw)
        tail=obj["joining"]["tail"]
        if i==0:
            tail["checks"][5][0]=0
        if i==1:
            tail["bookings"][-2][0][4]-=1
        if i==2:
            tail["progress"][3]["version"]=1
        if i==3:
            tail["trace"][-1][15]-=256
        m=deepcopy(meta)
        body=v.compact(obj)
        m["runs"][0]["stdout"]=v.digest(body)
        try:
            v.case("margin",body,m)
        except ValueError:
            continue
        raise ValueError("expected rejection")
    print("rejected 4 inconsistent observations")


if __name__=="__main__":
    exhaustive()
    observed()
    changes()
