"""Find integer witnesses. Only safe_verify.py certifies the objectives."""
import json
import sys

import numpy as np
from scipy.optimize import Bounds,LinearConstraint,milp
from scipy.sparse import coo_matrix

from payout_floor import BITS,ceil,edges,need,pinned,prepare

RULES = ("sum_nonnegative","sum_positive","buyer_nonnegative","buyer_positive","idle")


def allowed(option,rule,cost,raw):
    if option.g==BITS:
        return True
    if rule=="idle":
        return False
    if rule.startswith("sum_"):
        return min(option.scores)>=int(rule=="sum_positive")
    for panel in raw:
        for row,base,used in zip(panel,BITS,option.g,strict=True):
            if base!=used:
                net = row[str(used)]-(1+cost)*(used.bit_count()-1)
                if net<int(rule=="buyer_positive"):
                    return False
    return True


def search(e,rule,lim=None):
    need(rule in RULES)
    B = 250 if lim is None else lim
    raw = list(pinned("sunk_offer.json")["gross"].values())
    _,target,total,menus,rate = prepare(e)
    need(type(B) is int and 0<=B<=250)
    opts = [[a for a in menu if a.cost<=B and allowed(a,rule,e,raw)] for menu in menus]
    need(all(opts))
    n = 4*7*16
    m = n+sum(map(len,opts))+1
    c = np.zeros(m)
    c[-1] = float(lim is None)
    lo = np.zeros(m)
    hi = np.ones(m)
    M = B+max(max(row) for row in total)
    hi[:n] = M
    hi[-1] = B
    def key(d,j,i):
        return (7*d+j)*4+i
    co,ro,val,rhs = [],[],[],[]
    def add(terms,b):
        for j,v in terms:
            co.append(j)
            ro.append(len(rhs))
            val.append(v)
        rhs.append(b)
    starts = []
    start = n
    for d,menu in enumerate(opts):
        starts.append(start)
        active = list(range(start,start+len(menu)))
        add([(x,1) for x in active],1)
        add([(x,-1) for x in active],-1)
        if lim is not None:
            # The second pass gives absolute priority to realized score.
            # Prefer smaller bookings within ties.
            c[:n] = 1.
            c[start:start+len(menu)] = [-(1+112*M)*sum(v.scores) for v in menu]
        for j in range(7):
            keys = [key(d,j,i) for i in range(4)]
            for i,k in enumerate(keys):
                lo[k] = target[d][j][i]
            add([(k,1) for k in keys]+[(x,-a.scores[j]) for x,a in zip(active,menu,strict=True)]+[(m-1,-1)],0)
            for l in range(j):
                same = [x for x,a in zip(active,menu,strict=True) if a.scores[j]==a.scores[l]]
                if not same:
                    continue
                for i,k in enumerate(keys):
                    for sign in (-1,1):
                        add([(k,sign),(key(d,l,i),-sign)]+[(x,M) for x in same],M)
        start += len(active)
    for d,s,i in edges():
        for j in range(7):
            bound = ceil(rate*(total[d][j]-total[s][j]))
            for group in range(1,16):
                if group&BITS[i]:
                    add([(key(t,j,h),v) for h,bit in enumerate(BITS) if bit&group
                         for t,v in [(s,1),(d,-1)]],-bound)
    mat = coo_matrix((val,(ro,co)),shape=(len(rhs),m)).tocsc()
    fit = milp(c,integrality=np.ones(m),bounds=Bounds(lo,hi),
               constraints=LinearConstraint(mat,-np.inf,rhs),
               options={"presolve":False,"mip_rel_gap":0.,"time_limit":90})
    if fit.x is None:
        print("NO_WITNESS",e,B,fit.status,fit.message,file=sys.stderr)
        raise ArithmeticError("no witness returned, infeasibility NOT established")
    x = np.rint(fit.x).astype(np.int64)
    need((mat@x<=rhs).all() and (x>=lo).all() and (x<=hi).all())
    graphs = [menu[int(np.argmax(x[t:t+len(menu)]))].g for t,menu in zip(starts,opts,strict=True)]
    return dict(cost=e,rule=rule,reserve=int(x[-1]),graphs=graphs,pay=x[:n].reshape(16,7,4).tolist())


def witnesses():
    for e in (0,1):
        for rule in RULES:
            first = search(e,rule)
            second = search(e,rule,first["reserve"])
            need(second["reserve"]==first["reserve"])
            yield second


if __name__=="__main__":
    print(json.dumps(list(witnesses()),sort_keys=True,separators=(",",":")))
