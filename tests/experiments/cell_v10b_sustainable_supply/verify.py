"""Check the finite game against explicit piece subsets and reverse word closure."""
from collections import Counter, defaultdict, deque
from functools import lru_cache
from itertools import product
from pathlib import Path
import json
import sustain as main

GROUP=tuple(3<<(2*i) for i in range(4))
ALL=range(256)


def need(ok,label):
    if not ok:
        raise ValueError(label)


@lru_cache(None)
def supplies(active,capacity):
    return tuple(mask for mask in ALL if active&mask==active and mask.bit_count()<=capacity)


@lru_cache(None)
def released(x,y,prepared,cap,incoming,retire):
    # Enumerate intermediate holdings too, including unnecessary acquisitions.
    after=set()
    for both in supplies(GROUP[x]|GROUP[y],cap):
        if (both&~prepared).bit_count()<=incoming:
            for left in supplies(GROUP[y],retire):
                if left&both==left:
                    after.add(left)
    return frozenset(after)


@lru_cache(None)
def turns(phase,x,current):
    prep,topup,cap,bill,retire=phase
    return {gap:{y:released(x,y,gap,cap,bill,retire) for y in range(4) if y!=x}
            for gap in supplies(GROUP[x],prep) if (gap&~current).bit_count()<=topup}


@lru_cache(None)
def counts(bits):
    return tuple((bits&m).bit_count() for m in GROUP)


def expand(phases):
    d={}
    for t,phase in enumerate(phases):
        for x in range(4):
            for mask in supplies(GROUP[x],phases[t-1][4]):
                d[t,x,mask]=turns(phase,x,mask)
    return d


def compare_edges(phases,g,bits):
    # The compact graph must preserve every available label-count action
    # and its response set for every request.
    for (t,x,mask),options in bits.items():
        ref=g[t,x,counts(mask)]
        need(set(ref)=={counts(v) for v in options},"prepared holdings")
        for prep,choices in options.items():
            for y,variants in choices.items():
                expect={((t+1)%len(phases),y,counts(v)) for v in variants}
                need(ref[counts(prep)][y]==expect,"overlap/retirement relation")


def losing(phases,d,early):
    failed=set()
    while True:
        new=set()
        for state,actions in d.items():
            if state in failed:
                continue
            t,x,mask=state
            failures=[]
            for gap,row in actions.items():
                failures.append({y for y,options in row.items()
                                 if all(((t+1)%len(phases),y,q) in failed for q in options)})
            if early:
                # A single request rules out every possible preparation.
                bad={y for y in range(4) if y!=x}
                for blocked in failures:
                    bad=bad & blocked
                excluded=bool(bad)
            else:
                # For each preparation some request has no surviving choice.
                excluded=all(failures)
            if excluded:
                new.add(state)
        if not new:
            return failed
        failed|=new


def reverse_words(phases,raw,initial):
    """Close all possible suffix acceptance sets under one prepended request."""
    by_phase=defaultdict(set)
    for t,x,mask in raw:
        by_phase[t,x].add(mask)
    todo=deque((t,x,frozenset(s)) for (t,x),s in by_phase.items())
    seen=set(todo)
    while todo:
        t,y,allowed=todo.popleft()
        if (t,y)==initial[:2] and initial[2] not in allowed:
            return False
        back=(t-1)%len(phases)
        for x in range(4):
            if x==y:
                continue
            possible=frozenset(m for m in by_phase[back,x]
                               if any(row[y]&allowed for row in raw[back,x,m].values()))
            new=(back,x,possible)
            if new not in seen:
                seen.add(new)
                todo.append(new)
    return True


def compare_profiles():
    results=Counter()
    checked=0
    for oc,ov,r,pc,pu,lv in product((4,5),(2,3),(2,3),range(2,6),range(4),(1,2)):
        phases=((3,0,oc,ov,r),(pc,pu,4,lv,2))
        g=main.game(phases)
        raw=expand(phases)
        compare_edges(phases,g,raw)
        checked+=len(raw)
        flags=[]
        a=main.hindsight(g)[0]
        need(a==reverse_words(phases,raw,(0,0,3)), "complete future order")
        flags.append(a)
        for early in (True,False):
            lost=losing(phases,raw,early)
            good=main.viability(g,early)[0]
            for t,x,mask in raw:
                need(((t,x,mask) in lost)!=((t,x,counts(mask)) in good),"indefinite continuation")
            flags.append(main.INITIAL in good)
        # Independent closed forms for this exact six-parameter family.
        extra=(oc==5 and ov==3 and r==3)
        hindsight=(lv==2 or (pc>=3 and (pu>=1 or extra)))
        early=(lv==2 or (pc>=3 and pu>=1))
        late=(lv==2 or (pc>=5 and pu+(r-2)>=3))
        need(flags==[hindsight,early,late],("thresholds",phases,flags))
        results[tuple(flags)]+=1
    print("profiles",sum(results.values()),"labeled state checks",checked)
    print("hindsight, immediate disclosure, late disclosure",sorted(results.items()))


def cycle_check(record):
    phases=tuple(map(tuple,record["stages"]))
    raw=expand(phases)
    root=(0,0,7) # full A plus the first B label
    # DFS at individual releases. Returning to an active stack state is a cycle.
    stack=set()
    completed={}
    def walk(s):
        if s in stack:
            return float("inf")
        if s in completed:
            return completed[s]
        stack.add(s)
        t,x,m=s
        y="ABCD".index(record["word"][t])
        best=0
        for row in raw[s].values():
            for final in row[y]:
                best=max(best,1+walk(((t+1)%len(phases),y,final)))
        stack.remove(s)
        completed[s]=best
        return best
    horizon=walk(root)
    need((horizon==float("inf"))==record["sustainable"],"reachable cycle")
    return horizon


def check_witness(result):
    table={}
    for row in result["late_witness"]:
        (t,x,m),g,answers=row
        table[t,x,tuple(m)]=tuple(g),answers
    graph=main.game(tuple(map(tuple,result["stages"])))
    need(main.INITIAL in table,"starts at target cache")
    for s,(gap,row) in table.items():
        actions=graph[s][gap]
        need(set(row)=={"ABCD"[y] for y in actions},"all requests")
        for name,(t,x,holdings) in row.items():
            successor=t,x,tuple(holdings)
            need(successor in actions["ABCD".index(name)] and successor in table,
                 "closed policy step")
    # Evaluate every allowed pair of requests under the stored witness.
    def expenses(s,steps):
        if not steps:
            return 0
        gap,row=table[s]
        totals=[]
        for t,x,holdings in row.values():
            overlap=holdings[:]
            overlap[s[1]]=2
            pieces=main.moves(s[2],gap)+main.moves(gap,overlap)
            totals.append(11447+4212*pieces+expenses((t,x,tuple(holdings)),steps-1))
        return max(totals)
    cost=max(expenses(s,2) for s in table if s[0]==0)
    print("closed late-disclosure witness states",len(table),"worst input",cost)
    return cost


def price(record):
    # Exhaustive two-turn minimax on explicitly labeled holdings. At the
    # end of the low turn only the requested complete group can remain.
    phases=tuple(map(tuple,record["stages"]))
    @lru_cache(None)
    def best(t,x,present):
        if t==2:
            return 0
        p,u,k,v,r=phases[t]
        cost=float("inf")
        for before in supplies(GROUP[x],p):
            prep=(before&~present).bit_count()
            if prep>u:
                continue
            requests=[]
            for y in range(4):
                if x==y:
                    continue
                options=[]
                for both in supplies(GROUP[x]|GROUP[y],k):
                    added=(both&~before).bit_count()
                    if added>v:
                        continue
                    for z in supplies(GROUP[y],r):
                        if z&both==z:
                            options.append(added+best(t+1,y,z))
                requests.append(min(options,default=float("inf")))
            cost=min(cost,prep+max(requests))
        return cost
    all_costs={best(0,x,GROUP[x]) for x in range(4)}
    need(len(all_costs)==1,"symmetric initial label")
    return 2*11447+4212*all_costs.pop()


if __name__=="__main__":
    expected=Path(__file__).with_name("report.json").read_text()
    need(expected==json.dumps(main.sample(),sort_keys=True,separators=(",",":"))+"\n","report")
    report=json.loads(expected)
    a=report["alternating"]
    p=report["periodic"]
    certificates={}
    for key,data in a.items():
        if data["late"]["possible"]:
            certificates[key]=check_witness(data)
    need(cycle_check(p["depleted"])==5 and cycle_check(p["renewable"])==float("inf"),
         "warm prefix versus sustainable period")
    need(p["depleted"]["reachable_counts"]==[1,2,0],"depleted boundary sets")
    need(p["renewable"]["reachable_counts"]==[1,2,2,2,2],"cycle criterion")
    print("periodic maximum completed requests",5,"and unbounded")
    target=[price(a[k]) for k in ("late_minimal","retimed")]
    need(target==[43954,39742],"worst input per repeated high-low pair")
    need(target==[certificates[k] for k in ("late_minimal","retimed")],"optimal recorded policies")
    print("minimum worst two-stage input per site",*target)
    compare_profiles()
