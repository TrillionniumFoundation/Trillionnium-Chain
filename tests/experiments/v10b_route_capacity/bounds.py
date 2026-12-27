"""Exact diagnostics over already scored panels, never used for decision making."""
from fractions import Fraction as F
from functools import lru_cache
import math

from fit_menu import check,exact_weights,groups,np,ratio
from replay_coverage import gate


@lru_cache(None)
def passes_direction(w,l,n):
    return gate(w,l,n,F(1))[0]


def minimum_edits(files,by_row):
    """Dynamic program over (size, reference hits, current hits, unrestricted hits)."""
    n=len(files)
    den=math.lcm(*(v[0] for v in files))
    states={(0,0,0):0}
    for size,r,c,u in files:
        check(0<=c<=u<=size and 0<=r<=size,"file limits")
        options=range(c,u+1) if by_row else {c,u}
        moves=[(int(t>r),int(t<r),t-c if by_row else int(t!=c),(t-r)*(den//size))
               for t in options]
        nxt={}
        for (w,l,b),score in states.items():
            for dw,dl,db,dscore in moves:
                key=w+dw,l+dl,b+db
                nxt[key]=max(nxt.get(key,-n*den-1),score+dscore)
        states=nxt
    return min((b for (w,l,b),mass in states.items()
                if passes_direction(w,l,n) and 1000000*mass>=n*den),default=None)


def per_file(rows,y,votes,ref,pred):
    best=(votes==y).any(axis=0)
    files=[]
    for i in groups(rows):
        files.append([len(i),int((ref[i]==y[i]).sum()),int((pred[i]==y[i]).sum()),int(best[i].sum())])
    return files


def table_upper(keys,correct,weights,den):
    totals={}
    for key,col,weight in zip(keys,correct.T,weights,strict=True):
        row=totals.setdefault(key,[0,0,0])
        for k,hit in enumerate(col):
            row[k]+=int(weight)*int(hit)
    return F(sum(max(v) for v in totals.values()),den),len(totals)


def capacities(rows,votes,y):
    hits=(votes==y)
    weights,den=exact_weights(rows)
    x=[tuple(r["x"]) for r in rows]
    files=[r["file"] for r in rows]
    votes_key=[tuple(col) for col in votes.T]
    scores={}
    for name,keys in (("single",[0]*len(rows)),("file",files),("votes",votes_key),
                      ("x",x),("row",range(len(rows)))):
        best,count=table_upper(keys,hits,weights,den)
        scores[name]=[ratio(best),count]
    val={k:F(*v[0]) for k,v in scores.items()}
    check(val["single"]<=val["votes"]<=val["x"]<=val["row"] and
          val["single"]<=val["file"]<=val["row"],"relaxations")
    return scores


def eligibility(rows,diff):
    """A signed {-1,0,1} correctness difference matrix, one row per policy."""
    g=groups(rows)
    totals=np.stack([diff[:,idx].sum(axis=1) for idx in g],axis=1)
    w=(totals>0).sum(axis=1)
    l=(totals<0).sum(axis=1)
    weights,den=exact_weights(rows)
    mass=diff@weights
    return np.array([passes_direction(int(a),int(b),len(g)) and int(v)*1000000>=den
                     for a,b,v in zip(w,l,mass,strict=True)])
