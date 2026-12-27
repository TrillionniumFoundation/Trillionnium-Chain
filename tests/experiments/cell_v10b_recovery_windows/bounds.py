"""Deterministic capacity lower bounds and matching schedules on six piece positions."""
import json

# One cost per decoded group. Restoring one of its labeled extents costs
# its published length plus a fixed, hypothetical 35-byte work record.
COSTS = (131,123,125,4212,4212,4212,4212,4212)
SHAPES = ((3,2,1),(2,2,2),(2,2,1,1),(2,1,1,1,1),(1,1,1,1,1,1))


def partition(weights,bins,maximize_minimum=False):
    """Return an exact weighted division and one witness using unlabeled bins."""
    # Future choices depend only on the sorted bin loads. Retain a single
    # representative assignment for each such load vector.
    table = {(0,)*bins:tuple(() for _ in range(bins))}
    for i,w in enumerate(weights):
        new={}
        for loads,groups in table.items():
            for j in range(bins):
                if j and loads[j]==loads[j-1]:
                    continue
                row=list(zip(loads,groups,strict=True))
                row[j]=(loads[j]+w,groups[j]+(i,))
                row.sort()
                new.setdefault(tuple(v for v,_ in row),tuple(g for _,g in row))
        table=new
    loads=max(table,key=lambda v:v[0]) if maximize_minimum else min(table,key=lambda v:v[-1])
    return dict(loads=loads,groups=table[loads])


def minimum(weights,shape,deadline=None):
    """None deadline asks for readability at each loss, allowing old holes."""
    if not weights or min(weights)<=0 or not shape or min(shape)<1 or sum(shape)!=6:
        raise ValueError("positive costs and a partition of six required")
    if deadline is not None and deadline<1:
        raise ValueError("a positive deadline is required")
    if max(shape)>2:
        return None
    w=sum(weights)
    pairs=shape.count(2)
    if pairs>=2:
        return 2*w
    if pairs==1:
        if deadline is None:
            return w
        # More nonempty bins than objects cannot help.
        return w+partition(weights,min(deadline,len(weights)))["loads"][-1]
    if deadline is None:
        return w-partition(weights,6,True)["loads"][0]
    if deadline<=6:
        return w
    raise ValueError("singleton deadline result is claimed only through six rounds")


def one_more(shape):
    """Minimum copies per group restored after the first loss, by domain."""
    if max(shape)>2:
        return None
    return [max(0,a+max(shape[:i]+shape[i+1:])-2) for i,a in enumerate(shape)]


def report():
    return dict(
        costs_B=COSTS,per_label_total_B=sum(COSTS),
        all_stored_extent_B=6*sum(q-35 for q in COSTS),
        singleton_omissions=partition(COSTS,6,True),
        extra_repair_rounds={r:partition(COSTS,r) for r in range(1,7)},
        profiles=[dict(sizes=h,one_more_pieces_per_group=one_more(h),
                       readable_B=minimum(COSTS,h),
                       deadline_B=[minimum(COSTS,h,r) for r in range(1,7)]) for h in SHAPES])


if __name__=="__main__":
    print(json.dumps(report(),indent=2,sort_keys=True))
