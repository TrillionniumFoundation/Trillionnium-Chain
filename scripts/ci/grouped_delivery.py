"""Integer scheduling of equal-sized blocks from distinct provider roles."""
from collections import deque
NS = 10**9


def require(ok, name):
    if not ok:
        raise ValueError(name)


def capacities(lanes, share, overhead, n, t):
    return [max(0, min(n, ((t-latency)*rate // NS - overhead)//share))
            for rate, latency in lanes]


def finish(rate, latency, share, overhead, count):
    if not count:
        return 0
    return latency + ((share*count+overhead)*NS + rate - 1)//rate


def feasible(classes, caps, need):
    # Integral augmenting paths. Capacities never depend on fractional clocks.
    g, n = len(classes), len(caps)
    start, end = g+n, g+n+1
    adj = [[] for _ in range(end+1)]
    def arc(x,y,upper):
        fwd = [y, upper, len(adj[y])]
        adj[y].append([x, 0, len(adj[x])])
        adj[x].append(fwd)
    for i, ((mask,q), indices) in enumerate(classes):
        count = len(indices)
        arc(start,i,count*q)
        for j in range(n):
            if mask & (1<<j):
                arc(i,g+j,count)
    for j,cap in enumerate(caps):
        arc(g+j,end,cap)
    flow = 0
    while flow < need:
        level = [-1]*(end+1)
        level[start] = 0
        queue = deque([start])
        while queue:
            i = queue.popleft()
            for j,cap,_ in adj[i]:
                if cap and level[j] < 0:
                    level[j] = level[i]+1
                    queue.append(j)
        if level[end] < 0:
            return None
        it = [0]*(end+1)
        def push(i,lim):
            if i == end:
                return lim
            while it[i] < len(adj[i]):
                edge = adj[i][it[i]]
                j,cap,index = edge
                if cap and level[j] == level[i]+1:
                    sent = push(j,min(lim,cap))
                    if sent:
                        edge[1] -= sent
                        adj[j][index][1] += sent
                        return sent
                it[i] += 1
            return 0
        while flow < need:
            amount = push(start,need-flow)
            if not amount:
                break
            flow += amount
    return [[(target-g, len(classes[i][1])-cap) for target,cap,_ in adj[i]
             if g <= target < start] for i in range(g)]


def schedule(share, overhead, lanes, stripes):
    """Return (minimum ns, per-stripe masks), or None for insufficient availability.

    Each lane names one share role. Input masks exclude cached roles and each
    demand is the number of additional *different* roles required. No contention
    between lanes is modeled. This optimizes completion time only.
    """
    n = len(lanes)
    require(1 <= n <= 64 and type(share) is int and share>0 and
            type(overhead) is int and overhead>=0, 'layout')
    for rate,delay in lanes:
        require(type(rate) is int and type(delay) is int and rate>0 and delay>=0,'lane')
    groups = {}
    need = 0
    impossible = False
    for i,(mask,q) in enumerate(stripes):
        require(type(mask) is int and type(q) is int and 0<=mask<1<<n and 0<=q<=n,'demand')
        impossible |= q>mask.bit_count()
        if q:
            groups.setdefault((mask,q),[]).append(i)
            need += q
    count = len(stripes)
    if impossible:
        return None
    if not need:
        return 0,[0]*count
    classes = sorted(groups.items())
    lo = 0
    hi = max(finish(r,d,share,overhead,count) for r,d in lanes)
    def solve(t):
        return feasible(classes,capacities(lanes,share,overhead,count,t),need)
    while hi-lo>1:
        t=(lo+hi)//2
        if solve(t) is None:
            lo=t
        else:
            hi=t
    final=solve(hi)
    require(final is not None,'internal bracket')
    answer=[0]*count
    for ((mask,q),ids),allocation in zip(classes,final):
        k=0
        for lane,amt in allocation:
            require(0 <= amt <= len(ids),'group supply')
            for _ in range(amt):
                answer[ids[k%len(ids)]] |= 1<<lane
                k+=1
        require(k==len(ids)*q,'group demand')
    return hi,answer
