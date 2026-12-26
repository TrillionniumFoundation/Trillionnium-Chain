"""A lower bound from the immutable original 64-entry record pool."""
from itertools import combinations


def check(valid,reason):
    if not valid:
        raise ValueError(reason)

CAPACITY=64


def walks(height):
    # One old-head and one new-head walk in admission, then the new head.
    # The handoff sites are ancestors excluding each starting tip.
    return (height-1,height,height)


def floor(height,k=CAPACITY):
    return sum(max(0,length-k) for length in walks(height))


def interval(rows):
    return sum(floor(r[0]) for r in rows)


def unpaired(height):
    # Total originally measured reads less the two sides of every edge.
    return (4*height+17)-2*(2*height-1),(2*height+4)-2*height


def ratio_range(lower,extra):
    # With two ordinary misses per eligible edge and at most "extra"
    # misses outside those edges, multiply through before rounding.
    if lower<=0:
        return None
    return [round(lower/(2*lower+extra),9),0.5]


def finite():
    # Validate the inequality independently on every possible subset retained
    # throughout each small walk. Adding arbitrary outside positions cannot
    # lower the number of misses on the walk.
    n=0
    for h in range(1,9):
        for k in range(h+2):
            best=None
            for size in range(k+1):
                for pool in combinations(range(h+1),size):
                    count=sum(j not in pool for d in walks(h) for j in range(d))
                    check(count>=floor(h,k),"immutable-pool lower bound")
                    best=min(count,best) if best is not None else count
                    outside=sum(unpaired(h))
                    for e in (0,outside):
                        # The omitted fraction decreases monotonically in e.
                        if count:
                            check(floor(h,k)*(2*count+e)<=count*(2*floor(h,k)+outside)
                                  and 2*count<=2*count+e,"bound on omitted fraction")
                    n+=1
            check(best==floor(h,k),"attainable on the small domain")
    return n


if __name__=="__main__":
    print("enumerated",finite(),"fixed pools")
