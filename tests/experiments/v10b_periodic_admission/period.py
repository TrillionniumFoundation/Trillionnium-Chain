"""Exact deadline and stability cuts for repeating two-stage FIFO costs."""
from itertools import accumulate


def require(ok, label):
    if not ok:
        raise ValueError(label)


def validate(a,w):
    require(len(a)==len(w)>0 and all(type(t) is int and t>0 for row in (a,w) for t in row),
            "positive integer costs")


def simulate(a,w,b,lead,period,count):
    validate(a,w)
    require(min(b,lead,period)>=0 and count>=1,"times")
    ready=0
    complete=b
    result=[]
    for i in range(count):
        request=lead+period*i
        k=i%len(a)
        ready=max(ready,request)+a[k]
        complete=max(complete,ready)+w[k]
        result.append((request,ready,complete))
    return result


def ceiling(x,d):
    return -(-x//d)


def worst(a,w,b,lead,p):
    """First three periods suffice if neither stage is overloaded."""
    validate(a,w)
    require(min(b,lead,p)>=0,"times")
    if len(a)*p<max(sum(a),sum(w)):
        return None
    clock=simulate(a,w,b,lead,p,3*len(a))
    return max(c-t for t,r,c in clock)


def binary(a,w,b,lead,deadline):
    """Linear work per predicate. Return the first integer period or None."""
    low=0
    high=max(sum(a),sum(w))
    # With this much separation the isolated checks suffice, even for n=1.
    if worst(a,w,b,lead,high)>deadline:
        return None
    while low<high:
        mid=(low+high)//2
        value=worst(a,w,b,lead,mid)
        if value is not None and value<=deadline:
            high=mid
        else:
            low=mid+1
    return low


def frontier(a,w,b,lead,deadline,repeat=True):
    """Enumerate all irreducible path constraints. Delays measured from scheduled starts."""
    validate(a,w)
    require(min(b,lead,deadline)>=0,"nonnegative budget")
    n=len(a)
    cut=0
    witness=["none"]
    def add(cost,distance,why):
        nonlocal cut,witness
        need=ceiling(cost,distance)
        if need>cut:
            cut=need
            witness=why+[cost,distance]
    if repeat:
        add(sum(a),n,["source"])
        add(sum(w),n,["reader"])
    if b+w[0]>lead+deadline:
        return None,["opening",0,b+w[0]-lead]
    for j,(u,v) in enumerate(zip(a,w,strict=True)):
        if u+v>deadline:
            return None,["same",j,u+v]
    for i,s in enumerate(accumulate(w)):
        if i:
            add(b+s-lead-deadline,i,["opening",i])
    # End indices inclusive. A source turn at k incurs both stage costs there.
    sa=list(accumulate(a*3,initial=0))
    sw=list(accumulate(w*3,initial=0))
    for j in range(n):
        for k in range(j,j+n if repeat else n):
            first=sa[k+1]-sa[j]-sw[k]-deadline
            for i in range(max(j+1,k),k+n if repeat else n):
                cost=first+sw[i+1]
                if cost>cut*(i-j):
                    add(cost,i-j,["path",j,k,i])
    return cut,witness


def evaluate(a,w,b,lead,deadline,actual):
    steady=ceiling(max(sum(a),sum(w)),len(a))
    now=simulate(a,w,b,lead,actual,len(a))
    lateness=[c-t for t,_,c in now]
    finite,cert=frontier(a,w,b,lead,deadline,False)
    cycle,wit=frontier(a,w,b,lead,deadline,True)
    require(cycle==binary(a,w,b,lead,deadline),"independent cut")
    require((max(lateness)<=deadline)==(finite is not None and actual>=finite),"finite comparison")
    if finite is not None:
        require(cycle is not None and cycle>=finite and cycle>=steady,"dominance")
        require(worst(a,w,b,lead,cycle)<=deadline,"exact upper end")
        prev=worst(a,w,b,lead,cycle-1)
        require(prev is None or prev>deadline,"predecessor")
    else:
        require(cycle is None,"isolated check")
    return dict(deadline_ns=deadline,measured_max_ns=max(lateness),misses=sum(x>deadline for x in lateness),
                cycle_average_min_ns=steady,finite_min_ns=finite,finite_constraint=cert,
                repeated_min_ns=cycle,repeated_constraint=wit,request_period_ns=actual,
                sustained_on_replay=cycle is not None and actual>=cycle)


def observed(x):
    lead=10**10
    period=x["cadence"]
    b=x["rows"][-1][-1]
    require(b>0 and period>=0,"clock")
    a,w,actual=[],[],[]
    last=0
    end=b
    for i,q in enumerate(x["tail"]["trace"]):
        scheduled=lead+i*period
        r,c=q[8],q[14]
        require(q[6]>=max(last,scheduled) and q[6]<r,"source clock")
        a.append(r-max(last,scheduled))
        w.append(c-max(r,end))
        last,end=r,c
        actual.append((scheduled,r,c))
    require(simulate(a,w,b,lead,period,len(a))==actual,"every timestamp")
    return a,w,b,lead,period
