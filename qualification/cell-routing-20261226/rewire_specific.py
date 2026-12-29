"""Separate matching the global peak from matching every supply-specific optimum."""
from itertools import product
import json

from rewire import CAPS, options, panel, pinned
from sunk_market import STATES, need


def details(data,e):
    panels=[panel(p,e) for p in data.values()]
    rows=[]
    for task,(goals,menu) in enumerate(panels):
        for d in STATES:
            initial=options(d,goals,menu)
            for f in range(5):
                allowed=[a for a in STATES if not a&~d and (d^a).bit_count()<=f]
                peak={g:[max(route[a][r][0] for a in allowed) for r in CAPS]
                      for g,route in initial.items()}
                bound=[min(y[r] for y in peak.values()) for r in CAPS]
                need(bound[0]>=bound[-1]>=0)
                different=[g for g in peak if peak[g]!=bound]
                rows.append(dict(t=task,d=d,f=f,cap=bound,common=len(different)<len(peak),
                                 budget=bound.index(bound[-1])))
    subset=[]
    for f in CAPS:
        bucket=[row for row in rows if row["f"]==f]
        need(len(bucket)==112)
        subset.append(dict(f=f,budget=[sum(row["budget"]==r for row in bucket) for r in CAPS],
                           no_joint_initial=sum(not row["common"] for row in bucket),
                           worst_extra_at_one=max(row["cap"][1]-row["cap"][-1] for row in bucket),
                           first=next((row for row in bucket if row["budget"]>1),None)))
    # Can one initial graph per (task, declaration) satisfy every global peak bound?
    maxima={(f,r):max(row["cap"][r] for row in rows if row["f"]==f) for f,r in product(CAPS,repeat=2)}
    failures=[]
    for task,(goals,menu) in enumerate(panels):
        for d in STATES:
            pool=options(d,goals,menu)
            good=[g for g,paths in pool.items()
                  if all(items[r][0]<=maxima[(d^a).bit_count(),r]
                         for a,items in paths.items() for r in CAPS)]
            if not good:
                failures.append([task,d])
    return dict(e=e,supply_specific=subset,common_initial_exceptions=failures)


if __name__=="__main__":
    print(json.dumps([details(pinned("sunk_offer.json")["gross"],e) for e in (0,1)],
                     sort_keys=True,separators=(",",":")))
