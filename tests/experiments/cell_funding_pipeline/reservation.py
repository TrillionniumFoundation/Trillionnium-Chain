"""Reservation coverage for a known sequence of task slots on a single branch."""
from functools import lru_cache
from itertools import product
from collections import Counter


def required(slots,delay=0,originals=4,repairs=3,depth=6):
    # slots end at the last height eligible for inclusion.
    if not all(type(x) is int and x>=0 for x in (*slots,delay,originals,repairs,depth)) or not originals:
        raise ValueError("nonnegative integer slots, delay, repair bound, depth and positive originals required")
    total=0
    first=None
    for t,cap in enumerate(slots,1):
        total+=cap
        if first is None and total>=originals:
            first=t
    if total<originals+repairs or first is None or first+delay>len(slots):
        return None
    reveal=first+depth+delay
    return max(0,repairs-sum(slots[reveal:]))


@lru_cache(None)
def advance(states,t,cap,delay):
    # Literal allocations. A tuple counts originals, total repair funding,
    # reveal height (zero if unknown) and funding committed before reveal.
    result=set()
    for n,k,at,cost in states:
        for primary in range(1+min(4-n,cap)):
            for extra in range(1+min(3-k,cap-primary)):
                h=at if at or n+primary<4 else t+6+delay
                # Observation at the end of h can affect placement only at h+1.
                paid=cost+(extra if not at or t<=at else 0)
                result.add((n+primary,k+extra,h,paid))
    return tuple(sorted(result))


def oracle(slots,delay):
    states=((0,0,0,0),)
    for t,capacity in enumerate(slots,1):
        states=advance(states,t,capacity,delay)
    return min((cost for n,k,t,cost in states if n==4 and k==3 and t<=len(slots)+6),default=None)


def finite():
    counts=Counter()
    for slots in product((0,1,4),repeat=8):
        for delay in (0,1):
            expected=oracle(slots,delay)
            actual=required(slots,delay)
            if actual!=expected:
                raise AssertionError((slots,delay,actual,expected))
            counts[str(actual)]+=1
    return dict(sorted(counts.items()))


if __name__=="__main__":
    print(finite())
