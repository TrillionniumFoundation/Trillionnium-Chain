"""Exact service cut under arbitrary concatenation of paired cost sequences."""


def need(value,label):
    if not value:
        raise ValueError(label)


def validate(menu):
    need(menu and all(type(k) is str and k for k in menu),"named blocks")
    for a,w in menu.values():
        need(len(a)==len(w)>0 and all(type(v) is int and v>0 for v in (*a,*w)),"cost pair")


def mean_floor(menu):
    validate(menu)
    return max((max(sum(a),sum(w))+len(a)-1)//len(a)for a,w in menu.values())


def play(menu,seq,p,start,lead,handoff):
    # Return the worst lateness from the original schedule and its job number.
    s,c=0,start
    best=(-1,-1)
    j=0
    for name in seq:
        a,w=menu[name]
        for x,y in zip(a,w,strict=True):
            target=lead+j*p
            s=max(target,s)+x
            c=max(c,s+handoff)+y
            best=max(best,(c-target,j))
            j+=1
    return best


def worst(menu,p,start,lead,delay=0):
    """Return a real witness of up to three words. None denotes unbounded delay."""
    need(all(type(v)is int and v>=0 for v in (p,start,lead,delay)),"integer clocks")
    if p<mean_floor(menu):
        return None
    # Boundary values relative to the next requested start. Each coordinate
    # has its own maximizing prefix. A max can select one whole history.
    src=(0,())
    dst=(start-lead,())
    peak=(-1,())
    for _ in range(3):
        left=[]
        right=[]
        for key,(a,w) in menu.items():
            s,sp=src
            c,cp=dst
            sp=sp+(key,)
            cp=cp+(key,)
            for x,y in zip(a,w,strict=True):
                s=max(0,s)+x
                c,cp=max((c,cp),(s+delay,sp))
                c+=y
                peak=max(peak,(c,cp))
                s-=p
                c-=p
            left.append((s,sp))
            right.append((c,cp))
        src=max(left)
        dst=max(right)
    maximum,seq=peak
    actual,job=play(menu,seq,p,start,lead,delay)
    need(maximum==actual and len(seq)<=3,"concrete worst schedule")
    return [actual,list(seq),job]


def period(menu,start,lead,budget,delay=0):
    need(type(budget)is int and budget>=0,"budget")
    lo=mean_floor(menu)
    hi=max(max(max(a),max(w))for a,w in menu.values())
    if worst(menu,hi,start,lead,delay)[0]>budget:
        return None
    while lo<hi:
        mid=(lo+hi)//2
        if worst(menu,mid,start,lead,delay)[0]<=budget:
            hi=mid
        else:
            lo=mid+1
    below=worst(menu,lo-1,start,lead,delay)
    need(below is None or below[0]>budget,"predecessor")
    return lo


def allowance(menu,p,start,lead,budget):
    # Delay affects a source-to-reader path exactly once. Inherited work is independent.
    observed=worst(menu,p,start,lead)
    if observed is None or observed[0]>budget:
        return None
    free=worst(menu,p,0,lead)[0]
    h=budget-free
    need(h>=0 and worst(menu,p,start,lead,h)[0]==budget
         and worst(menu,p,start,lead,h+1)[0]>budget,"delay endpoint")
    return h


def compare(menu,p,start,lead,d):
    slowest=max((worst({k:v},p,start,lead)[0],k)for k,v in menu.items()) if p>=mean_floor(menu) else None
    joint=worst(menu,p,start,lead)
    if slowest is not None:
        need(joint[0]>=slowest[0],"single repeated block covered")
    return dict(period_ns=p,initial_ns=start,mean_floor_ns=mean_floor(menu),budget_ns=d,
                worst_repetition=list(slowest)if slowest is not None else None,worst_switch=joint,
                max_delay_ns=allowance(menu,p,start,lead,d),startup_ok=start<=d,
                minimum_period_ns=[[h,period(menu,start,lead,d,h)]for h in (0,10**8,5*10**8,10**9)])
