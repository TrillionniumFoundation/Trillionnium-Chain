"""Exact whole-trace accounting for a strict, irreversible change of policy."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import inf, isfinite


@dataclass(frozen=True)
class Trace:
    novel: bool
    reason: str
    left: float
    right: float

    def accepts(self, cut):
        return self.reason=="eligible" and self.left<=cut<self.right


def interval(target, old, proposed, score, follow, split):
    """All predictions use the correct past. The cut does not enter follow."""
    if type(split) is not int or split<1 or not len(target):
        raise ValueError("nonempty trace and positive split required")
    if not all(len(x)==len(target) for x in (old,proposed,score,follow)):
        raise ValueError("length")
    for i in range(len(target)):
        t,p,j,s,q = target[i],old[i],proposed[i],score[i],follow[i]
        if not (all(type(x) is int and x>=0 for x in (t,p,j,q)) and p<split<=j):
            raise ValueError("disjoint prefix outputs")
        if type(s) not in (int,float) or not isfinite(s):
            raise ValueError("finite score")
    first = next((i for i,t in enumerate(target) if t>=split),len(target))
    novel = first<len(target)
    left = max(score[:first],default=-inf)
    right = score[first] if novel else inf
    if any(x!=y for x,y in zip(target[:first],old[:first],strict=True)):
        why = "prefix"
    elif novel and proposed[first]!=target[first]:
        why = "entry"
    elif any(x!=y for x,y in zip(target[first+1:],follow[first+1:],strict=True)):
        why = "continuation"
    elif left>=right:
        why = "order"
    else:
        why = "eligible"
    return Trace(novel,why,left,right)


def ceiling(traces, budget):
    """A hindsight bound. A returned cut of None means accept every proposal."""
    if type(budget) is not int or budget<0:
        raise ValueError("budget")
    events = defaultdict(lambda:[0,0])
    reasons = Counter()
    base = 0
    for x in traces:
        if not isinstance(x,Trace):
            raise TypeError("expected interval() records")
        if not x.novel:
            base += int(x.reason=="eligible")
        else:
            reasons[x.reason] += 1
        if x.reason!="eligible":
            continue
        idx = int(x.novel)
        events[x.left][idx] += 1
        if x.novel:
            events[x.right][idx] -= 1
    old = new = maximum = 0
    best = None
    events[-inf]
    for t,(a,b) in sorted(events.items()):
        old += a
        new += b
        if base-old<=budget:
            maximum = max(maximum,new)
            candidate = (old+new,new,t)
            if best is None or candidate>best:
                best = candidate
    if best is None or old!=base or new!=0:
        raise ArithmeticError("inconsistent intervals")
    total,mixed,cut = best
    return dict(protected=base,maximum_mixed=maximum,total=total,mixed=mixed,
                cut=None if cut==-inf else cut,reasons=dict(reasons))
