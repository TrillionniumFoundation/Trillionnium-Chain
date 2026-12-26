"""Common omitted rows, then a common nonnegative price on three loss axes."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys


def check(ok):
    if not ok:
        raise ValueError("expected matching nonnegative loss counts")


def vectors(doc):
    check(doc["columns"]==["false_call","miss","imperfect_dialogues"])
    check(doc["methods"]==["edit","ridge","words","always","never"])
    rows=doc["counts"]
    check(rows and all(len(r)==5 and all(len(x)==3 and
          all(type(i) is int and i>=0 for i in x) for x in r) for r in rows))
    return [[tuple(x-y for x,y in zip(r[0],s)) for s in r[1:]] for r in rows]


def det(v):
    a,b,c,d=v
    return b*c-a*d


def polar(v,w):
    a,b,c,d=v
    e,f,g,h=w
    return b*g+f*c-a*h-e*d


def biggest(xs,k):
    return sum(sorted((max(x,0) for x in xs),reverse=True)[:k])


def bound(rows,k):
    """One lower certificate for all subsets of size at most k."""
    check(rows and type(k) is int and 0<=k<len(rows))
    total=tuple(map(sum,zip(*rows)))
    rank=[]
    for i,v in enumerate(rows):
        credit=biggest((-polar(v,w) for j,w in enumerate(rows) if j!=i),max(0,k-1))
        rank.append((2*(polar(v,total)-det(v))+credit,i))
    worst=sorted((a for a,i in rank if a>0),reverse=True)[:k]
    lower=det(total)-sum(worst)//2
    # Try the high-impact rows as a witness. A loose bound alone proves no failure.
    chosen=sorted(i for a,i in sorted(rank,reverse=True)[:k] if a>0)
    remaining=tuple(t-sum(rows[i][j] for i in chosen) for j,t in enumerate(total))
    check(lower<=det(remaining))
    return dict(floor=lower,trial=chosen,trial_determinant=det(remaining))


def price(rows,removed):
    """If possible, give a positive integer price vector with strict advantage."""
    left=[r for j,r in enumerate(rows) if j not in removed]
    check(left and len(left)+len(removed)==len(rows))
    gap=[tuple(map(sum,zip(*v))) for v in zip(*left)]
    lo=F()
    hi=None
    for a,b,_ in gap:
        if a<0:
            lo=max(lo,F(-b,a))
        elif a>0:
            hi=min(hi,F(-b,a)) if hi is not None else F(-b,a)
        elif b>=0:
            return None
    if hi is not None and hi<=lo:
        return None
    ratio=(lo+hi)/2 if hi is not None else lo+1
    x,y=ratio.numerator,ratio.denominator
    scale=1+max([0]+[c//(-a*x-b*y) for a,b,c in gap])
    weights=[x*scale,y*scale,1]
    advantage=[-sum(a*b for a,b in zip(r,weights)) for r in gap]
    check(min(advantage)>0 and min(weights)>0)
    return dict(removed=removed,prices=weights,advantage=advantage)


def certify(doc,limit):
    data=vectors(doc)
    check(type(limit) is int and 0<=limit<len(data))
    R=[v[0][0] for v in data]
    N=[v[-1][0] for v in data]
    proof=[]
    for k in range(limit+1):
        a=sum(R)+biggest((-v for v in R),k)
        c=sum(N)-biggest(N,k)
        axes=[bound([(v[0][0],v[0][j],v[-1][0],v[-1][j]) for v in data],k)
              for j in (1,2)]
        valid=a<0<c and all(row["floor"]>0 for row in axes)
        record=dict(k=k,a_upper=a,c_lower=c,axes=axes,exclude=valid)
        proof.append(record)
        if not valid:
            for row in axes:
                witness=price(data,row["trial"])
                if witness is not None:
                    record["witness"]=witness
                    break
            break
    final=proof[-1]
    sharp=final["k"] if len(final.get("witness",{}).get("removed",()))==final["k"] and "witness" in final else None
    return dict(rows=len(data),first_supported=sharp,steps=proof)


if __name__=="__main__":
    print(json.dumps(certify(json.loads(Path(sys.argv[1]).read_bytes()),int(sys.argv[2])),
                     sort_keys=True,indent=2))
