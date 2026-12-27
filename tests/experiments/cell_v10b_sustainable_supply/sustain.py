"""Finite repeated placement with explicit information timing. Integer sizes only."""
from collections import deque
from functools import lru_cache
from itertools import product
import json

NAMES="ABCD"
# At one site each of the four possible labels denotes two assigned pieces.
# A stage specifies prep capacity, prep input, overlap capacity, overlap
# input, and retained capacity, all in piece units after fixed bytes.
COUNTS=tuple(product(range(3),repeat=4))
INITIAL=(0,0,(2,0,0,0))


def others(x):
    return tuple(y for y in range(4) if y!=x)


def cost_profiles(stage):
    p,u,o,v,r=stage
    return dict(prepare_capacity_B=25610+11447+4177*p, prepare_input_B=4212*u,
                overlap_capacity_B=25610+2*11447+4177*o, overlap_input_B=11447+4212*v,
                retained_capacity_B=25610+11447+4177*r)


@lru_cache(None)
def sets(x,cap):
    return tuple(z for z in COUNTS if z[x]==2 and sum(z)<=cap)


def moves(a,b):
    return sum(max(0,z-w) for w,z in zip(a,b,strict=True))


@lru_cache(None)
def options(stage,x,memory):
    p,u,o,v,r=stage
    choices={}
    for gap in sets(x,p):
        if moves(memory,gap)>u:
            continue
        responses={}
        for y in others(x):
            allowed=[]
            for end in sets(y,r):
                overlap=end[:x]+(2,)+end[x+1:]
                if sum(overlap)<=o and moves(gap,overlap)<=v:
                    allowed.append(end)
            responses[y]=tuple(allowed)
        choices[gap]=responses
    return choices


def game(phases):
    out={}
    for t,stage in enumerate(phases):
        for x in range(4):
            for memory in sets(x,phases[t-1][-1]):
                choices=options(stage,x,memory)
                nt=(t+1)%len(phases)
                out[t,x,memory]={g:{y:frozenset((nt,y,z) for z in ends)
                                    for y,ends in mapping.items()}
                                 for g,mapping in choices.items()}
    return out


def viability(graph,early):
    """An early request is visible before choosing prep. Late comes after."""
    viable=set(graph)
    removals=[]
    while True:
        fresh=set()
        for s in viable:
            actions=graph[s]
            if early:
                keep=all(any(row[y]&viable for row in actions.values()) for y in others(s[1]))
            else:
                keep=any(all(a & viable for a in row.values()) for row in actions.values())
            if keep:
                fresh.add(s)
        if fresh==viable:
            return viable,removals
        removals.append(viable-fresh)
        viable=fresh


def combined(graph):
    return {s:{y:frozenset().union(*(r[y] for r in by_gap.values()))
               for y in others(s[1])} for s,by_gap in graph.items()}


def advance(graph,states,y):
    return frozenset().union(*(graph[s][y] for s in states))


def hindsight(graph,initial=INITIAL):
    """Every request word may have its own placement sequence."""
    edges=combined(graph)
    start=frozenset((initial,))
    known={start}
    queue=deque([(start,"")])
    while queue:
        states,word=queue.popleft()
        x=next(iter(states))[1]
        for y in others(x):
            nxt=advance(edges,states,y)
            if not nxt:
                return False,word+NAMES[y],len(known)
            if nxt not in known:
                known.add(nxt)
                queue.append((nxt,word+NAMES[y]))
    return True,None,len(known)


def policy(graph,viable,start):
    """A closed finite witness for late requests, rooted at the given start."""
    seen={start}
    queue=deque([start])
    table=[]
    while queue:
        s=queue.popleft()
        for gap,by_request in sorted(graph[s].items()):
            if all(rows & viable for rows in by_request.values()):
                nxt={NAMES[y]:min(rows & viable) for y,rows in by_request.items()}
                table.append([s,gap,nxt])
                for z in nxt.values():
                    if z not in seen:
                        queue.append(z)
                        seen.add(z)
                break
        else:
            raise ValueError("missing viable preparation")
    return table


def solve(phases,initial=INITIAL):
    graph=game(phases)
    universal,witness,subsets=hindsight(graph,initial)
    result={"stages":phases,"sizes_per_site":[cost_profiles(p) for p in phases],
            "states":len(graph),"hindsight":universal,"bad_word":witness,
            "subsets_seen":subsets}
    for early,name in ((True,"early"),(False,"late")):
        safe,layers=viability(graph,early)
        first=next((n for n,layer in enumerate(layers,1) if initial in layer),None)
        result[name]={"possible":initial in safe,"viable_states":len(safe),
                      "first_infeasible_horizon":first,"lost_by_step":[len(d) for d in layers]}
        if not early and initial in safe:
            result["late_witness"]=policy(graph,safe,initial)
    return result


def alternating(oc=5,ov=3,r=3,pc=3,pu=0,lv=1):
    return ((3,0,oc,ov,r),(pc,pu,4,lv,2))


PERIOD=((3,0,5,2,3),(3,0,4,1,2),(2,0,4,2,2),(2,0,4,2,3))
START_WARM=(0,0,(2,1,0,0))


def periodic(phases,word="BCDA",initial=START_WARM):
    """One transition is a whole word, ending at the original active label."""
    if len(phases)!=len(word) or word[-1]!=NAMES[initial[1]]:
        raise ValueError("expected a closed request period")
    edges=combined(game(phases))
    boundary=sorted(s for s in edges if s[:2]==initial[:2])
    rel={}
    for s in boundary:
        reachable={s}
        for request in word:
            reachable=advance(edges,reachable,NAMES.index(request))
        rel[s]=reachable
    current={initial}
    sizes=[1]
    for _ in range(len(boundary)):
        current=frozenset().union(*(rel[s] for s in current))
        sizes.append(len(current))
        if not current:
            break
    return {"stages":phases,"word":word,"initial":initial,
            "period_relation":[[s,sorted(rel[s])] for s in boundary],
            "reachable_counts":sizes,"sustainable":bool(current)}


def sample():
    profiles={"fixed_pairs_only":alternating(4,2),
              "hindsight_only":alternating(),
              "early_only":alternating(pu=1),
              "short_space":alternating(pc=4,pu=2),
              "short_input":alternating(pc=5,pu=1),
              "late_possible":alternating(pc=5,pu=2),
              "direct_possible":alternating(4,2,2,2,0,2),
              "late_minimal":alternating(4,2,3,5,2,1),
              "retimed":alternating(4,2,3,5,1,2)}
    return {"alternating":{k:solve(v) for k,v in profiles.items()},
            "periodic":{"depleted":periodic(PERIOD),
                        "renewable":periodic(((3,0,5,3,3),)+PERIOD[1:])}}


if __name__=="__main__":
    print(json.dumps(sample(),sort_keys=True,separators=(",",":")))
