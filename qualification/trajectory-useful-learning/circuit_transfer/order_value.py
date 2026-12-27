"""Independent four-tool state enumeration and contingent query policy values."""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations,permutations

N = 4
ALL = (1<<(N*N))-1
POINTS = tuple(range(N))
PAIRS = tuple(combinations(POINTS,2))
TESTS = (*combinations(POINTS,3),POINTS)


def check(ok):
    if not ok:
        raise ValueError("ordered pair evidence")


def edge(a,b):
    return 1<<(N*a+b)


def extend(seq):
    return sum(edge(a,b) for a,b in combinations(seq,2))


def orders():
    # Generate transitive relations by intersecting total orders.
    every = [extend(seq) for seq in permutations(POINTS)]
    options = set(every)
    queue = list(every)
    while queue:
        v = queue.pop()
        for u in every:
            w = v&u
            if w not in options:
                options.add(w)
                queue.append(w)
    check(len(options)==219)
    return tuple(sorted(options))


def first(w):
    return sum(edge(b,a) if edge(b,a)&w else edge(a,b) for a,b in PAIRS)


def observed():
    groups = defaultdict(list)
    for w in orders():
        groups[first(w)].append(w)
    return {k:tuple(v) for k,v in groups.items()}


def union(items):
    result = 0
    for item in items:
        result |= item
    return result


@lru_cache(None)
def completions(h):
    return sum(any(not (h&extend(path[::-1])) for path in permutations(task)) for task in TESTS)


def successors(states,remaining,witness):
    for i,(a,b) in enumerate(PAIRS):
        bit = 1<<i
        if not bit&remaining or not witness&edge(a,b):
            continue
        # For an increasing first response, the other teacher agrees iff this pair is forced.
        agree = tuple(w for w in states if w&edge(a,b))
        reverse = tuple(w for w in states if not w&edge(a,b))
        if not reverse:
            continue
        nxt = remaining^bit
        yield i,([(agree,nxt,witness)] if agree else [])+[(reverse,nxt,witness^edge(a,b))]


def best(rows):
    # Increasing total queries, retain the best strictly increasing upper concave chain.
    by_cost = {}
    for requests,value in rows:
        by_cost[requests] = max(by_cost.get(requests,-1),value)
    h = []
    for x,y in sorted(by_cost.items()):
        if h and y<=h[-1][1]:
            continue
        while len(h)>=2:
            a,b = h[-2]
            c,d = h[-1]
            if (d-b)*(x-c)>(y-d)*(c-a):
                break
            h.pop()
        h.append((x,y))
    return tuple(h)


def combine(left,right):
    return best((a+c,b+d) for a,b in left for c,d in right)


def solve(contract):
    @lru_cache(None)
    def choose(states,remaining,witness):
        present = union(states) if contract else witness
        n = len(states)
        before = completions(present)
        if before==5:
            return ((0,5*n),),0,None
        rows = [(0,before*n)]
        max_cost = 99
        actions = []
        for i,children in successors(states,remaining,witness):
            frontier = ((n,0),)
            depth = 0
            for next_state in children:
                other,risk,_ = choose(*next_state)
                frontier = combine(frontier,other)
                depth = max(depth,risk)
            max_cost = min(max_cost,depth+1)
            rows.extend(frontier)
            actions.append((frontier[-1][0],i,children))
        h = best(rows)
        check(h[-1][1]==5*n and max_cost<=6)
        ask,index,children = min(actions)
        check(ask==h[-1][0])
        return h,max_cost,index

    frontier = ((0,0),)
    max_cost = 0
    start = observed()
    traces = {}
    for witness,states in sorted(start.items()):
        root = (states,63,witness)
        cols,risk,_ = choose(*root)
        frontier = combine(frontier,cols)
        max_cost = max(max_cost,risk)
        for w in states:
            node = root
            order = []
            while True:
                action = choose(*node)[2]
                if action is None:
                    break
                order.append(action)
                children = next(c for i,c in successors(*node) if i==action)
                node, = [c for c in children if w in c[0]]
            proof = union(node[0]) if contract else node[2]
            check(completions(proof)==5 and (proof&w)==w)
            traces[str(w)] = order
    check(sum(map(len,traces.values()))==frontier[-1][0])
    slopes = [str(Fraction(d-b,c-a)) for (a,b),(c,d) in zip(frontier,frontier[1:])]
    return dict(initial_groups=len(start),frontier=[list(r) for r in frontier],
                cut_prices=slopes,minimum_worst=max_cost,min_total_policy=traces)


def report():
    return dict(trajectory=solve(False),priority=solve(True),eligible=False,settlement=False)


if __name__=="__main__":
    import json
    print(json.dumps(report(),sort_keys=True,separators=(",",":")))
