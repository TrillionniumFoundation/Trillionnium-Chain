"""Additive label-free switch bounds. No individual label assignments are recovered."""
from fractions import Fraction as F
from math import comb,lcm


def extremes(lengths,values,k,s):
    """Exact extreme means under nested support, file and snippet margins."""
    n=len(lengths)
    scale=lcm(*(v.denominator for row in values for v in row))
    ints=[[int(v*scale) for v in row] for row in values]
    denom=n*scale
    def bound(lo,hi):
        return F(lo,denom),F(hi,denom)
    full=bound(sum(map(min,ints)),sum(map(max,ints)))
    absent=bound(sum(min(r[0],r[2]) for r in ints),sum(max(r[0],r[2]) for r in ints))
    base=sum(r[0] for r in ints)
    shifts=[r[2]-r[0] for r in ints]
    ranked=sorted(shifts)
    files=bound(base+sum(ranked[:k]),base+sum(ranked[n-k:]))
    states={(0,0):(1,base,base)}
    for size,gain in zip(lengths,shifts,strict=True):
        fresh=states.copy()
        for (i,j),(count,a,b) in states.items():
            key=i+1,j+size
            if key[0]>k or key[1]>s:
                continue
            prior,left,right=fresh.get(key,(0,a+gain,b+gain))
            fresh[key]=(prior+count,min(left,a+gain),max(right,b+gain))
        states=fresh
    count,a,b=states[k,s]
    exact=bound(a,b)
    chain=(full,absent,files,exact)
    if not all(u[0]<=v[0]<=v[1]<=u[1] for u,v in zip(chain,chain[1:])):
        raise ValueError("nested feasible sets")
    return chain,(3**n,2**n,comb(n,k),count)


def gap(a,b):
    return [[u-v for u,v in zip(x,y,strict=True)] for x,y in zip(a,b,strict=True)]


def compare(lengths,models,k,s):
    names=list(models)
    parent=models[names[0]]
    actions=dict(models)
    use={}
    for name,child in list(models.items())[1:]:
        change=gap(child,parent)
        if not all(sum(v)==0 for v in change):
            raise ValueError("probability mass")
        for scope,allowed in (("any",[0,1,2]),("known",[0,2])):
            chosen=[min(v[j] for j in allowed)>0 for v in change]
            arm=name+"_"+scope
            use[arm]=sum(chosen)
            actions[arm]=[x if keep else y for x,y,keep in zip(child,parent,chosen,strict=True)]
    pairs={}
    totals=None
    for label in actions:
        for rival in names:
            if (rival,label) in pairs:
                pairs[label,rival]=[(-b,-a) for a,b in pairs[rival,label]]
            else:
                bounds,counts=extremes(lengths,gap(actions[label],models[rival]),k,s)
                if totals is not None and counts!=totals:
                    raise ValueError("same margins")
                totals=counts
                pairs[label,rival]=bounds
    report={}
    for name in actions:
        # Regret includes retaining the preselected policy if preferable to every fixed switch.
        loss=[max([F()]+[-pairs[name,rival][j][0] for rival in names]) for j in range(4)]
        gain=pairs[name,names[0]]
        if gain[0][0]>0:
            raise ValueError("free labels forbid positive lower bound")
        report[name]=dict(gain=gain,regret=loss,selected=use.get(name))
    return dict(policies=report,feasible=totals)
