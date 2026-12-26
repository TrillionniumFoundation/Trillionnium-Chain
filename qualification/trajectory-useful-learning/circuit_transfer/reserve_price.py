"""Exact strict utility intervals for frozen outputs. No refitting at new prices."""
from fractions import Fraction as Q

from growth_audit import require


def prices(rows):
    # r - c*n > 0, c nonnegative. Boundaries inherit strict inequality.
    lower=Q(0)
    upper=None
    left=[]
    right=[]
    dead=[]
    for name,r,n in rows:
        require(type(n) is int and type(r) is int,"price inputs")
        if not n:
            if r<=0:
                dead.append(name)
            continue
        boundary=Q(r,n)
        if n<0 and boundary>=lower:
            left=([*left,name] if boundary==lower else [name])
            lower=boundary
        if n>0 and (upper is None or boundary<=upper):
            right=([*right,name] if boundary==upper else [name])
            upper=boundary
    ok=not dead and (upper is None or lower<upper)
    example=None
    if ok:
        example=lower+1 if upper is None else (upper+lower)/2
        require(example>=0 and all(r>example*n for _,r,n in rows),"price witness")
    return dict(low=lower,low_inclusive=not left,high=upper,low_sources=left,high_sources=right,
                impossible_constants=dead,feasible=ok,witness=example,
                fifth=all(5*r>n for _,r,n in rows))


def contrast(label,a,b):
    def read(row):
        if "right_tool" in row:
            return row["right_tool"],row["called"]
        return row["correct"],row["calls"]
    y,n=read(a)
    z,m=read(b)
    return label,y-z,n-m


def static(groups,total):
    a=[contrast("all/"+k,total["UT"],v) for k,v in total.items() if k!="UT"]
    b=[contrast(t+"/"+k,g["scores"]["UT"],g["scores"][k])
       for t,g in groups.items() for k in ("reply","flat")]
    return dict(market=prices(a),folds=prices(b),joint=prices(a+b))


def selective(segments,total):
    rivals=("limit","reset","role","name","single")
    a=[contrast("all/"+k,total["both"],total[k]) for k in rivals]
    b={t:[contrast(t+"/"+k,g["both"],g[k]) for k in ("ut","reply")] for t,g in segments.items()}
    united=sum(b.values(),[])
    leader,base=total["both"],total["ut"]
    active=leader["updates"]
    extra=active-leader["calls"]
    require(0<extra<=active==base["calls"],"suppressed proposals")
    gain=Q(leader["fifths"]-base["fifths"],5)
    # If every unserved suggestion must be acquired anew, charge the omitted label
    # once. The unconditional mean computed here is not a per-user guarantee.
    budget=dict(advantage=gain,unserved=extra,all=active,max_extra=gain/extra,
                max_all=gain/active,after_fifth=gain-Q(extra,5))
    return dict(groups={k:prices(rows) for k,rows in b.items()},joint=prices(a+united),
                folds=prices(united),market=prices(a),feedback=budget)
