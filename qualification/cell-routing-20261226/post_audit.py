"""Post-execution settlement alphabet under a noisy pre-execution bit."""
import json
from itertools import combinations
import sys

from information_offer import STATES,prepare,original,verify,ROOT
from noisy_signal import rows,need
from signal_budget import search


def width(scores,amounts):
    buckets={}
    for score,owed in zip(scores,amounts,strict=True):
        buckets.setdefault(score,set()).add(owed)
    return max(map(len,buckets.values()))


def collision(scores,values):
    return next(([j,k] for j,k in combinations(range(7),2)
                 if scores[j]==scores[k] and values[j]!=values[k]),None)


def dispatch(scores,paid):
    groups={}
    for j,z in enumerate(scores):
        groups.setdefault(z,set()).add(paid[j])
    return [[value,sorted(options)] for value,options in sorted(groups.items())]


def attach(choices,pay,found):
    result=[]
    for d,rec in enumerate(found["records"]):
        used=sorted({g for queue in rec["plan"] for g,v in queue})
        gains=dict(choices[d])
        result.append([[g,dispatch(gains[g],pay[d])] for g in used])
    return result


def trial(data,prior,e):
    w,choices,pay=prepare(data,prior,e)
    table=[rows(w,choices,d,None) for d in STATES]
    blind=[]
    fixed=[]
    for d,menu in enumerate(choices):
        evidence=[[g,collision(v,w[d])] for g,v in menu]
        if all(pair for _,pair in evidence):
            blind.append([d,evidence])
        if all(collision(v,pay[d]) for g,v in menu):
            fixed.append(d)
    need(blind)
    result=[]
    for n in (2,3,4):
        eligible=[{g:table[d][g] for g,v in menu if width(v,pay[d])<=n}
                  for d,menu in enumerate(choices)]
        need(all(eligible))
        optimum=search(eligible)
        print(e,n,optimum["value"],optimum["mask"],max(z["peak"] for z in optimum["records"]),
              file=sys.stderr,flush=True)
        result.append(dict(symbols=n,admissible=list(map(len,eligible)),
                           decoders=attach(choices,pay,optimum),optimum=optimum))
    return dict(cost=e,no_total=blind,no_legacy=fixed,cases=result)


def run():
    data=original()
    prior=json.loads((ROOT/"available_offer.json").read_bytes())
    verify(prior,data)
    return dict(order=list(data),error="1/10",costs=[trial(data,prior,e) for e in (0,1)])


if __name__=="__main__":
    sys.stdout.write(json.dumps(run(),sort_keys=True,separators=(",",":"))+"\n")
