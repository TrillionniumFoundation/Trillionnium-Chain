"""Exact interval demand and independent earliest-deadline readout for a reserved link."""
from dataclasses import dataclass
import heapq


@dataclass(frozen=True)
class Request:
    at:int
    wanted:int
    size:int

    def __post_init__(self):
        if any(type(x)is not int or x<0 for x in (self.at,self.wanted,self.size))or not self.size:
            raise ValueError("nonnegative clocks and positive payloads required")


def jobs(items,budget,propagation):
    values=(budget,propagation)
    if not items or any(type(x)is not int or x<0 for x in values):
        raise ValueError("empty workload or invalid allowance")
    return [(max(i.at,i.wanted),i.wanted+budget-propagation,i.size*8*10**9,j)
            for j,i in enumerate(items)]


def rate(items,budget,propagation):
    """Minimum integral bps with fluid preemption, or None for a lost window."""
    raw=jobs(items,budget,propagation)
    for r,d,w,i in raw:
        if r>=d:
            return dict(bps=None,window=[r,d],jobs=[i],bytes=w//(8*10**9))
    by_due=sorted(raw,key=lambda row:row[1])
    best=0
    for start in sorted({r[0]for r in raw}):
        demand=0
        selected=[]
        for j,(r,d,w,i)in enumerate(by_due):
            if r>=start:
                demand+=w
                selected.append(i)
            if demand==0 or (j+1<len(raw)and by_due[j+1][1]==d):
                continue
            cost=(demand+d-start-1)//(d-start)
            if cost>best:
                best=cost
                result=dict(bps=best,window=[start,d],jobs=sorted(selected),bytes=demand//(8*10**9))
    return result


def earliest(items,budget,propagation,bps,preemptible=True):
    """Discrete event simulation with time in exact units 1/bps nanoseconds."""
    if type(bps)is not int or bps<=0:
        raise ValueError("positive integer reservation required")
    raw=jobs(items,budget,propagation)
    future=sorted((r*bps,d*bps,w,i)for r,d,w,i in raw)
    completed=[None]*len(raw)
    now=next_job=0
    active=[]
    while next_job<len(raw)or active:
        if not active:
            now=max(now,future[next_job][0])
        while next_job<len(raw)and future[next_job][0]<=now:
            r,d,w,i=future[next_job]
            heapq.heappush(active,(d,i,w))
            next_job+=1
        d,i,w=heapq.heappop(active)
        if preemptible and next_job<len(raw)and now+w>future[next_job][0]:
            stop=future[next_job][0]
            heapq.heappush(active,(d,i,w-(stop-now)))
            now=stop
        else:
            now+=w
            completed[i]=now+propagation*bps
    delays=[t-i.wanted*bps for i,t in zip(items,completed,strict=True)]
    return dict(misses=[k for k,t in enumerate(delays)if t>budget*bps],
                worst_ns=(max(delays)+bps-1)//bps,
                last_ns=(max(completed)+bps-1)//bps)


def feasibility(items,budget,propagation):
    result=rate(items,budget,propagation)
    bps=result["bps"]
    if bps is not None:
        good=earliest(items,budget,propagation,bps)
        if good["misses"]or (bps>1 and not earliest(items,budget,propagation,bps-1)["misses"]):
            raise ValueError("interval and event certificates disagree")
        result["ideal"]=good
        result["uninterrupted"]=earliest(items,budget,propagation,bps,False)
    return result
