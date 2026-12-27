"""Independent enumeration of placement profiles and minimum additional inputs."""
import argparse
from itertools import combinations, permutations, product
import json
from pathlib import Path

import capacity as c


def require(ok, label):
    if not ok:
        raise ValueError(label)


def add(a, b):
    return tuple(x+y for x,y in zip(a, b, strict=True))


def lower(vectors):
    """Retain every componentwise minimal site triple."""
    ordered = sorted(set(vectors))
    # In ascending first-coordinate order, a candidate is dominated exactly
    # when an earlier second coordinate <= b had a third coordinate <= d.
    indices = {b:i+1 for i,b in enumerate(sorted({r[1] for r in ordered}))}
    minimum = [float("inf")] * (len(indices)+1)
    kept = set()
    for a,b,d in ordered:
        j = indices[b]
        while j and minimum[j]>d:
            j -= j & -j
        if j:
            continue
        kept.add((a,b,d))
        j = indices[b]
        while j<len(minimum):
            minimum[j]=min(minimum[j],d)
            j += j & -j
    return kept


def profiles():
    """Enumerate every assignment of six labeled items to subsets of three sites.

    Collapse only after evaluating each physical label placement. A mask bit
    indicates a site pair that can decode this binding from no cache.
    """
    masks = range(64)
    count = [len([i for i in range(6) if v & (1 << i)]) for v in masks]
    conditions = {"cold": [True]*64}
    for k in (1, 2, 3):
        variants = [sum(1<<i for i in subset) for subset in combinations(range(6), k)]
        conditions[k] = [count[u | variants[0]] >= 4 for u in masks]
        conditions["any"+str(k)] = [all(count[u | v]>=4 for v in variants) for u in masks]
    classes = {policy:[set() for _ in range(8)] for policy in conditions}
    visited = 0
    for a,b,d in product(masks, repeat=3):
        visited += 1
        x,y,z = a|b, a|d, b|d
        success = int(count[x]>=4) + 2*int(count[y]>=4) + 4*int(count[z]>=4)
        loads = count[a],count[b],count[d]
        for policy, allowed in conditions.items():
            if allowed[x] and allowed[y] and allowed[z]:
                classes[policy][success].add(loads)
    require(visited==262144, "all placements")
    return {k:[lower(opts) for opts in groups] for k,groups in classes.items()}


def combine(groups):
    """Both partial-cache promises are required, but cold coverage may switch."""
    return lower(add(a,b) for i,A in enumerate(groups) for j,B in enumerate(groups)
                 if i|j==7 for a in A for b in B)


def relaxed(h):
    """The minimal integer count triples with each pair sum at least h."""
    return {x for v in range(h//2+1) for x in permutations((v,h-v,h-v))}


def peak_floor(h):
    # The two private large chunks have a threshold of four. Three equal
    # large chunks have threshold h. The summed minimum is divisible by three.
    big = 2*6 + 3*((3*h+1)//2)
    require(big%3 == 0, "equal lower bound for the large chunks")
    small = min(max(96*x+88*y+90*z for x,y,z in zip(a,b,d,strict=True))
                for a,b,d in product(relaxed(h),relaxed(h),relaxed(4)))
    require(small < 4177, "an extra large slot exceeds the remainder")
    return 11447 + (big//3)*4177 + small


def fit(available, single, dual):
    """Exact feasibility against three separate storage ceilings.

    A frontier consists of nondominated remaining alternatives. Each value
    gives the cumulative B on the three sites for one partial layout.
    """
    frontier = {(11447,)*3}
    for width,count,choices in ((4177,2,single),(4177,3,dual),(96,1,dual),
                                (88,1,dual),(90,1,single)):
        costs = [tuple(v*width for v in row) for row in choices]
        for _ in range(count):
            out = set()
            for a,b in product(frontier, costs):
                t = add(a,b)
                if all(x<=y for x,y in zip(t,available,strict=True)):
                    out.add(t)
            if not out:
                return None
            frontier = lower(out)
    return min(frontier, key=lambda x:(sum(x),max(x),x))


def check_witnesses(h):
    for load in relaxed(h):
        a,b = c.realize(load,h)
        require(max(a+b)<=63 and all(x.bit_count()+y.bit_count()==total
                for x,y,total in zip(a,b,load,strict=True)), "realized counts")
        for i,j in combinations(range(3),2):
            require((a[i]|a[j]).bit_count()>=4, "available first binding")
            require((b[i]|b[j]|((1<<(8-h))-1)).bit_count()>=4,
                    "available complementary pieces")


def independent_pull_check():
    # For one binding and one site pair, only the two sets of slot labels
    # matter. Enumerate every cached set, every available set and all pulls.
    tested = 0
    for cached,offered in product(range(64), repeat=2):
        old = set(i for i in range(6) if cached & 1<<i)
        candidates = {i for i in range(6) if offered & 1<<i}
        best = min((n for n in range(5) for pick in combinations(candidates,n)
                    if len(old|set(pick))>=4),default=None)
        rec = c.pull({9:(offered,0,0)},(0,1),partial={9:cached},lanes=(0,1),
                     demand=(((9,),16384),))
        require(c.sumcost(rec)==(None if best is None else 4212*best), "exact extent pull")
        tested += 1
    # Two incompatible partial bindings cannot share individual coded labels.
    demand = (((0,1),59),)
    for masks in product(range(8),repeat=4):
        a,b,old_a,old_b = masks
        p = {0:(a,0,0),1:(b<<3,0,0)}
        partial = {0:old_a<<3,1:old_b}
        offers = [(k,s) for k in (0,1) for s in range(6) if p[k][0] & 1<<s]
        feasible = []
        for n in range(5):
            for chosen in combinations(offers,n):
                if any(len({s for tag,s in chosen if k==tag} |
                           {s for s in range(6) if partial[k] & 1<<s})>=4
                       for k in (0,1)):
                    feasible.append(131*n)
        value = c.pull(p,(0,1),partial=partial,lanes=(0,1),demand=demand)
        require(c.sumcost(value)==min(feasible,default=None),"choose one binding")
        tested += 1
    require(c.pull({},(0,),demand=()) is None, "insufficient control")
    require(c.pull({},(0,),lanes=(0,),demand=()) is None, "same control twice")
    require(c.pull({},(0,),lanes=(1,),demand=())==(11447,0,0), "complementary controls")
    print("Exhaustive and small paired pull checks",tested)


def main(args):
    stored=json.loads(Path(__file__).with_name("report.json").read_text())
    require(stored==json.loads(json.dumps(c.report())),"deterministic result")
    require(stored["slot_B"]==[96,96,88,90]+[4177]*4+[88]+[4177]*4,"physical widths")
    require(sum(stored["slot_B"])==33874 and 6*sum(stored["slot_B"])==203244,"all bindings")
    require(stored["pull_B_by_cached_lane_count"]=={
        "both_empty":{"0":108650,"1":97203,"2":85756},
        "parent_only":{"0":91802,"1":80355,"2":68908},
        "advance_parent":{"0":39742,"1":28295,"2":16848},
        "return_from_child":{"0":39742,"1":28295,"2":16848},
        "both_cached":{"0":22894,"1":11447,"2":0}},"cache table")
    independent_pull_check()
    for h in range(4,9):
        check_witnesses(h)
    # Three cached labels outside the chosen prefix can cost a cold fetch.
    p=c.placement(3)
    demand=(((0,1),59),)
    known=0b000111
    other=0b111000
    for online in c.PAIR:
        require(c.sumcost(c.pull(p,online,partial={0:known},lanes=(0,1),demand=demand))==131,
                "one complement")
        require(c.sumcost(c.pull(p,online,partial={0:other},lanes=(0,1),demand=demand))==524,
                "binding fallback")
    found=profiles()
    single=found["cold"][7]
    require(min(map(sum,single))==6, "single binding cut")
    print("Enumerated 262144 placements per physical binding including replication.")
    envelope={}
    for k,r in enumerate(stored["fixed_prefix"]):
        dual=combine(found[k or "cold"])
        h=8-k if k else 4
        require(dual==relaxed(h) and single==relaxed(4),"exact asymmetric capacity frontiers")
        require(min(map(sum,dual))==(3*h+1)//2,"two-binding minimum")
        require(3*11447+6*(2*4177+90)+min(map(sum,dual))*(3*4177+96+88)==r["total_B"],
                "total capacity")
        floor=peak_floor(h)
        require(floor==r["peak_B"],"unrestricted peak bound")
        require(fit(r["site_B"],single,dual)==tuple(r["site_B"]),"exact site vector")
        require(fit((floor-1,)*3,single,dual) is None,"one byte below minimum per-site cap")
        envelope[str(k)]=dual
        print("fixed",k,"total",r["total_B"],"peak",floor,"profile frontier",len(dual))
        if k:
            robust=combine(found["any"+str(k)])
            require(robust==relaxed(8) and min(map(sum,robust))==12,"arbitrary cache promise")
            require(peak_floor(8)==79195,"unrestricted cache peak")
            envelope["any"+str(k)]=robust
    require(fit((62119,62303,62303),single,envelope["3"]) is not None and
            fit((62119,62302,62304),single,envelope["3"]) is None,
            "equal-total asymmetric examples")
    print("Arbitrary slot subsets for each k in 1, 2, 3 require 237585 total and 79195 peak.")
    if args.budgets:
        result=fit(tuple(args.budgets),single,envelope[args.profile])
        print("Best feasible site byte tuple" if result else "Infeasible capacities",result or args.budgets)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budgets",nargs=3,type=int,metavar=("A","B","C"))
    parser.add_argument("--profile",choices=("0","1","2","3","any1","any2","any3"),default="3")
    main(parser.parse_args())
