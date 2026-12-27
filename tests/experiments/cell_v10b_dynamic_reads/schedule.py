"""Public synthetic read sequences and raw-residency decisions."""
from collections import OrderedDict

# Per retained group, corresponding original public binding for this release.
BIND = {"P":(None,5,6,7,3,8,1,4), "C":(9,10,11,12,3,2,0,None)}
CANON = (9,10,11,12,3,2,0,4)
SLOTS = (0,2,4,5)
RAW = (16384,16384,16384,16384,34,27,59,16384)
WIRE = tuple(81+(n+3)//4 for n in RAW)
WEIGHT = [sum(w for j,w in enumerate(RAW) if bits>>j&1) for bits in range(256)]
BUDGETS = (0,16384,32768,49272,65655,65656,82040)
MODES = ("single","range","adjacent","bundle")
COMMON = 126
PARENT = 254


def full(v):
    return v,[(j,0,RAW[j]) for j in ((7 if v=="P" else 0),1,2,3,6,5,4)]


def patch(v):
    # Four F32 fixture values at indices 100..103 in the first Base piece.
    return v,[(7 if v=="P" else 0,4504,16)]


TRACES = {
    "switch":[full(v) for v in "PCCPCP"],
    "slices":[patch(v) for v in "PCCPCP"],
    "mixed":[full("P"),patch("C"),("C",[(0,16376,8),(1,0,8),(5,0,27)]),
             patch("C"),patch("P"),("C",[(2,16376,8),(3,0,8),(4,0,34)]),
             patch("C"),full("P")],
}


def policies(limit):
    yield "lru"
    if limit >= WEIGHT[COMMON]:
        yield "common"
    if limit >= WEIGHT[PARENT]:
        yield "parent"
    yield "offline"


def online(seq,limit,policy):
    pin = {"lru":0,"common":COMMON,"parent":PARENT}[policy]
    recent = OrderedDict()
    for j in seq:
        if j in recent:
            recent.move_to_end(j)
        else:
            used = sum(RAW[i] for i in recent)
            fixed = sum(RAW[i] for i in recent if pin>>i&1)
            if fixed+RAW[j] <= limit:
                while used+RAW[j] > limit:
                    old = next(k for k in recent if not pin>>k&1)
                    used -= RAW[old]
                    del recent[old]
                recent[j] = True
        yield sum(1<<i for i in recent)


def offline(seq,limit):
    """Minimize range-source bytes. A tie favors greater summed residency."""
    states = {0:(0,0,())}
    feasible = [s for s in range(256) if WEIGHT[s]<=limit]
    for j in seq:
        bit = 1<<j
        # For each required subset find the cheapest prior superset, charging
        # a read exactly if that prior state lacks this step's requested group.
        inf = (10**12,0,())
        table = [inf]*256
        for s,(cost,weight,route) in states.items():
            table[s] = (cost+(0 if s&bit else 4*WIRE[j]),weight,route)
        for k in range(8):
            b = 1<<k
            for s in range(256):
                if not s&b:
                    table[s] = min(table[s],table[s|b])
        states = {}
        for t in feasible:
            cost,w,route = table[t&~bit]
            if cost < inf[0]:
                states[t] = (cost,w-WEIGHT[t],route+(t,))
    return min(states.values())[2]


def plan(trace,limit,policy):
    seq = [j for _,batch in TRACES[trace] for j,_,_ in batch]
    if policy == "offline":
        return offline(seq,limit)
    return tuple(online(seq,limit,policy))
