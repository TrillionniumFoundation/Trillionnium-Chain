"""Independent integral byte-slot check of finite preemptive link feasibility."""
from itertools import combinations_with_replacement,product
from reservation import Request,feasibility,earliest


def brute(requests,horizon,capacity):
    # All endpoints integral, each tick carries 'capacity' separate byte slots.
    # Enumerate reachable residual demand vectors with no fixed service order.
    current={tuple(i.size for i in requests)}
    limit=max(r.wanted+horizon for r in requests)
    for t in range(limit):
        available=[k for k,i in enumerate(requests)if i.wanted<=t and i.at<=t<i.wanted+horizon]
        for _ in range(capacity):
            future=set()
            for v in current:
                choices=[k for k in available if v[k]]
                if not choices:
                    future.add(v)
                for k in choices:
                    future.add(v[:k]+(v[k]-1,)+v[k+1:])
            current=future
        current={v for v in current if all(not e or t+1<r.wanted+horizon
                                         for r,e in zip(requests,v,strict=True))}
        if not current:
            return False
    return (0,)*len(requests)in current


def run():
    alphabet=[Request(w+l,w,n)for w,l,n in product(range(3),range(3),(1,2))]
    total=impossible=finite=checked=differ=0
    for requests in combinations_with_replacement(alphabet,3):
        for horizon in (1,2,3,4):
            q=feasibility(requests,horizon,0)
            total+=1
            if q["bps"]is None:
                impossible+=1
            else:
                finite+=1
                differ+=bool(q["uninterrupted"]["misses"])
            for cap in (1,2,3):
                bps=cap*8*10**9
                pred=q["bps"]is not None and bps>=q["bps"]
                exact=brute(requests,horizon,cap)
                observed=not earliest(requests,horizon,0,bps)["misses"]
                if not pred==exact==observed:
                    raise ValueError("unmatched integral case")
                checked+=1
    return dict(total=total,impossible=impossible,finite=finite,
                uninterrupted_edf_misses_at_minimum=differ,answers=checked)


if __name__=="__main__":
    print(run())
