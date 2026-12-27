"""Independent enumeration using piece locations, ages, and minimax budget iteration."""
from collections import deque
from functools import lru_cache
from itertools import combinations,product
from pathlib import Path
import json
import bounds

def require(ok,context):
    if not ok:
        raise ValueError(context)


def domains(groups):
    out=[]
    start=0
    for n in groups:
        out.append(frozenset(range(start,start+n)))
        start+=n
    return tuple(out)


def reserve(missing,d):
    return all(len(missing|event)<=2 for event in d)


def next_loss(d):
    if not reserve(frozenset(),d):
        return None
    result=[]
    for event in d:
        candidates=[r for r in range(len(event)+1) for fixed in combinations(event,r)
                    if reserve(event.difference(fixed),d)]
        result.append(min(candidates))
    return result


@lru_cache(None)
def individual(holes,event,d,deadline):
    # Readability is tested before any new repairs. Repeated loss of an
    # unrepaired label leaves its original age in force.
    after=dict.fromkeys(event,0)
    after.update(holes)
    if len(after)>2:
        return ()
    options=[]
    for size in range(len(after)+1):
        for restored in combinations(after,size):
            left=set(after).difference(restored)
            if not reserve(left,d):
                continue
            if deadline is not None and any(after[i]+1>=deadline for i in left):
                continue
            nxt=tuple(sorted((i,after[i]+1 if deadline else 1) for i in left))
            options.append((size,nxt))
    return tuple(options)


def states(weights,shape,deadline,exchangeable=False):
    d=domains(shape)
    if not reserve(frozenset(),d):
        return None,None
    if exchangeable:
        require(len(set(weights))==1 and len(d)==6 and deadline in (None,2),"symmetry")

    def canonical(row):
        if not exchangeable:
            return row
        # At most one absent slot per group, all ages equal to one.
        # Equal weights and singleton domains allow both permutations.
        freq=[0]*6
        for absent in row:
            if absent:
                require(len(absent)==1 and absent[0][1]==1,"one missed copy")
                freq[absent[0][0]]+=1
        return ((),)*(len(row)-sum(freq))+tuple(((i,1),)
                    for i,n in enumerate(sorted(freq)) for _ in range(n))

    root=((),)*len(weights)
    edges={}
    todo=deque([root])
    seen={root}
    while todo:
        q=todo.popleft()
        by_event=[]
        for event in d+(frozenset(),):
            sets=[individual(a,event,d,deadline) for a in q]
            best={}
            for items in product(*sets):
                paid=sum(w*a for w,(a,_) in zip(weights,items,strict=True))
                outcome=canonical(tuple(z for _,z in items))
                best[outcome]=min(best.get(outcome,paid),paid)
                if outcome not in seen:
                    seen.add(outcome)
                    todo.append(outcome)
            require(best,"an immediate full repair is available")
            by_event.append(tuple(best.items()))
        edges[q]=tuple(by_event)
    return root,edges


def minimum(weights,shape,deadline,exchangeable=False):
    root,graph=states(weights,shape,deadline,exchangeable)
    if graph is None:
        return None,0,[]
    # V_n is the least peak sufficient for n rounds and a safe terminal
    # reserve. There are finitely many edge prices. The monotone iteration
    # reaches a fixed point that admits an indefinite schedule.
    v=dict.fromkeys(graph,0)
    trace=[]
    while True:
        updated={s:max(min(max(price,v[dest]) for dest,price in options)
                       for options in events) for s,events in graph.items()}
        if updated==v:
            return v[root],len(graph),trace
        require(all(v[q]<=updated[q] for q in v),"budget monotonicity")
        trace.append(updated[root])
        v=updated


def partition_oracle(weights,k):
    # Independent restricted growth strings enumerate unlabeled partitions
    # once, including solutions that leave some rounds empty.
    loads=[0]*k
    opt=[sum(weights),0]
    def visit(i,used):
        if i==len(weights):
            opt[0]=min(opt[0],max(loads))
            opt[1]=max(opt[1],min(loads))
            return
        for j in range(min(k,used+1)):
            loads[j]+=weights[i]
            visit(i+1,max(used,j+1))
            loads[j]-=weights[i]
    visit(0,0)
    return opt


def check_assignments():
    data=bounds.report()
    weights=(131,123,125,4212,4212,4212,4212,4212)
    require(data["costs_B"]==weights and data["all_stored_extent_B"]==126954,"public weights")
    for k,witness in data["extra_repair_rounds"].items():
        least,best=partition_oracle(weights,k)
        require(least==max(witness["loads"]),"minimum peak")
        pairs=[witness]
        if k==6:
            pairs.append(data["singleton_omissions"])
            require(best==min(pairs[-1]["loads"])==379,"maximum floor")
        for row in pairs:
            require(sorted(i for g in row["groups"] for i in g)==list(range(8)),"each group once")
            require(tuple(sum(weights[i] for i in g) for g in row["groups"])==row["loads"],"loaded units")
    require(data["profiles"][3]["deadline_B"]==[42878,34075,29863,29863,25782,25651],"deadline frontier")
    return data


def real_witness(profile,data,deadline):
    """Execute a deterministic plan over all reachable omissions and ages.
    A quiet round is included. The empty-domain case is never required.
    """
    weights=data["costs_B"]
    groups=domains(profile["sizes"])
    if not reserve(frozenset(),groups):
        require(profile["readable_B"] is None,"oversized domain")
        return 0,0
    maximum=profile["readable_B"] if deadline is None else profile["deadline_B"][deadline-1]
    pairs=sum(len(d)==2 for d in groups)
    delayed={}
    if pairs==1 and deadline:
        for tick,tasks in enumerate(data["extra_repair_rounds"][deadline]["groups"]):
            for i in tasks:
                delayed[i]=tick
    optional={i:d for d,tasks in enumerate(data["singleton_omissions"]["groups"]) for i in tasks}
    root=(None,)*len(weights)
    states={root}
    todo=deque([root])
    step=peak=0
    while todo:
        state=todo.popleft()
        for event in groups+(frozenset(),):
            step+=1
            paid=0
            result=[]
            for i,(prior,w) in enumerate(zip(state,weights,strict=True)):
                damage=dict.fromkeys(event,0)
                if prior is not None:
                    damage[prior[0]]=prior[1]
                require(len(damage)<=2,"post-event readability")
                if pairs>=2 or (pairs==0 and deadline):
                    repair=set(damage)
                elif not pairs:
                    repair=set(damage)-{optional[i]}
                else:
                    if len(event)==2:
                        repair={min(event) if prior is None else prior[0]}
                    else:
                        repair=set(event)
                    if deadline:
                        repair.update(j for j,age in damage.items() if age==delayed[i])
                require(repair<=damage.keys(),"actual missing label")
                paid+=w*len(repair)
                left=set(damage)-repair
                require(len(left)<=1 and reserve(left,groups),"safe next event")
                remain=None
                if left:
                    j,=left
                    age=damage[j]+1 if deadline else 1
                    require(deadline is None or age<deadline,"first missing round preserved")
                    remain=j,age
                result.append(remain)
            require(paid<=maximum,"per-round limit")
            peak=max(peak,paid)
            nxt=tuple(result)
            if nxt not in states:
                states.add(nxt)
                todo.append(nxt)
    require(peak==maximum,("attained peak",peak,maximum))
    return len(states),step


def check():
    data=check_assignments()
    require(Path(__file__).with_name("report.json").read_text()==json.dumps(
        data,sort_keys=True,indent=2)+"\n","frozen record")
    count=vertices=0
    cover=[real_witness(x,data,r) for x in data["profiles"] for r in (None,1,2,3,4,5,6)]
    print("full-size witness states",sum(x for x,_ in cover),"transitions",sum(y for _,y in cover))
    for profile in data["profiles"]:
        shape=profile["sizes"]
        require(next_loss(domains(shape))==profile["one_more_pieces_per_group"],"one more loss")
        for weights,deadlines in [((1,),6),((2,3),6),((2,3,4),3)]:
            for r in (None,*range(1,deadlines+1)):
                actual,n,_=minimum(weights,shape,r)
                require(actual==bounds.minimum(weights,shape,r),(shape,weights,r,actual))
                count+=1
                vertices+=n
    for r,expected in [(None,5),(2,6)]:
        actual,n,trace=minimum((1,)*6,(1,)*6,r,True)
        require(actual==bounds.minimum((1,)*6,(1,)*6,r)==expected,"six equal jobs")
        print("six equal groups, deadline",r,"states",n,"successive peak requirements",trace)
        count+=1
        vertices+=n
    print("verified profiles",count,"labeled or symmetry-reduced states",vertices)
    print("public case cost per full stripe of positions",sum(data["costs_B"]))
    for x in data["profiles"]:
        print(x["sizes"],"readability",x["readable_B"],"deadlines",x["deadline_B"])


if __name__=="__main__":
    check()
