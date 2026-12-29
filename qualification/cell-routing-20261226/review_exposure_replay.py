"""Replay reachable symbol sequences for each retained single-fee witness."""
from collections import Counter
import json

from payout_check import get,need
from priced_review_replay import trace
from review_exposure import PRICES,STATES,SIGNALS,members,solve,brief
from review_exposure_check import permitted,expand
from robust_feedback_check import POINTS


def replay(raw):
    total = Counter()
    detail = {}
    for sig in SIGNALS:
        local = Counter()
        for d in STATES:
            history = raw["data"][sig][d]
            for p in PRICES:
                pair,plans = solve(d,sig,p)
                rows = next(entries for v,entries in reversed(history) if p>=v)
                match = json.loads(json.dumps([brief(x) for x in plans]))
                need(match==rows)
                for f,roots in enumerate(pair,1):
                    results = permitted(f,d,POINTS[sig],p)
                    for mask,options in roots.items():
                        need(expand(options)==results[mask])
                        local["permissions"] += 128
                        for exposed,tree in options.items():
                            observed = 0
                            for t in members(mask):
                                # p+1 is the open interval endpoint. trace
                                # uses p+1/2 and also returns the exact limit.
                                stats,least,peak = trace(tree,d,t,f,POINTS[sig],1,p+1)
                                need(least>p and peak<=1)
                                if peak:
                                    observed |= 1<<t
                                local.update(stats)
                            need(observed==exposed)
                            local["roots"] += 1
                for front in plans:
                    for expected,partition in front.items():
                        seen = covered = 0
                        for m,a,b in partition:
                            need(not seen&m and a in pair[0][m] and b in pair[1][m])
                            seen |= m
                            covered |= a|b
                        need(seen==127 and covered==expected)
                        local["plans"] += 1
        detail[sig] = dict(local)
        total.update(local)
    return dict(schema="review-exposure-paths-1",totals=dict(total),by_signal=detail,
            settlement=False,external=False)


if __name__=="__main__":
    print(json.dumps(replay(get("review_exposure.json")),sort_keys=True,separators=(",",":")))
