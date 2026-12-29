"""Search only. Exact verification of the returned integers is separate."""
import json
import sys
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix
from payout_floor import BITS,STATES,prepare,edges,ceil,need


def optimize(e,B,*,presolve=False):
    need(type(B) is int and type(presolve) is bool)
    order,target,total,menus,rate = prepare(e)
    floor = [min(v.cost for v in menu) for menu in menus]
    need(max(floor)<=B<=60)
    opts = [[a for a in menu if a.cost<=B] for menu in menus]
    n = 4*7*16
    m = n+sum(map(len,opts))
    c = np.zeros(m)
    c[:n] = 1.
    lo = np.zeros(m)
    hi = np.ones(m)
    M = B+max(max(row) for row in total)
    hi[:n] = M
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
        for j in range(7):
            keys = [key(d,j,i) for i in range(4)]
            for i,k in enumerate(keys):
                lo[k] = target[d][j][i]
            add([(k,1) for k in keys]+[(x,-a.scores[j]) for x,a in zip(active,menu,strict=True)],B)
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
               options={"presolve":presolve,"mip_rel_gap":0.,"time_limit":90})
    if fit.x is None:
        print("NO_WITNESS",e,B,fit.status,fit.message,file=sys.stderr)
        raise ArithmeticError("no witness returned, infeasibility NOT established")
    x = np.rint(fit.x).astype(np.int64)
    need((mat@x<=rhs).all() and (x>=lo).all() and (x<=hi).all())
    graphs = [menu[int(np.argmax(x[t:t+len(menu)]))].g for t,menu in zip(starts,opts,strict=True)]
    return dict(cost=e,reserve=B,graphs=graphs,pay=x[:n].reshape(16,7,4).tolist())


if __name__=="__main__":
    print(json.dumps(optimize(*map(int,sys.argv[1:])),sort_keys=True,separators=(",",":")))
