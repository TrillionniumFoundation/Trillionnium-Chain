"""Search for fixed endpoint prices. All uses of a fitted table require integer rechecking."""
import math
import numpy as np


def optimize(cap, initial):
    from scipy.optimize import minimize
    p0,p1 = 560/5000,281/5000
    kernel = np.array([math.comb(8,k)*p0**k*(1-p0)**(8-k) for k in range(9)])
    likelihood = [((1-p1)/(1-p0))**(n-np.arange(n+1))*(p1/p0)**np.arange(n+1)
                  for n in range(0,cap+1,8)]
    def dual(par, output=False):
        x,y = par
        future = None
        table = []
        for l in reversed(likelihood):
            values = np.minimum(x,y*l)
            if future is not None:
                keep = 8*(1+l)+np.correlate(future,kernel,"valid")
                values = np.minimum(values,keep) if len(l)>1 else keep
            if output:
                if len(l)==1:
                    table.append([0,1])
                else:
                    # Few reversals favor adoption. Record the two cut points.
                    take = int(np.sum(values==x))
                    skip = int(np.sum((values==y*l)&(values!=x)))
                    table.append([take,len(l)-skip])
            future = values
        if output:
            return table[::-1]
        return -(float(future[0])-x/640-y/20)/2
    result = minimize(dual,initial,method="Nelder-Mead",
                      options=dict(xatol=1.e-6,fatol=1.e-9,maxiter=420))
    return result.x,-result.fun,lambda x:dual(x,True)


def score(table,p):
    step = 8
    kernel = np.array([math.comb(8,k)*p**k*(1-p)**(8-k) for k in range(9)])
    mass = np.array([1.0])
    na, nr, rows = 0.,0.,0.
    for i,(a,r) in enumerate(table):
        na += mass[:a].sum()
        nr += mass[r:].sum()
        mass[:a] = 0
        mass[r:] = 0
        rows += 8*mass.sum()
        mass = np.convolve(mass,kernel)
    return na,nr,rows


def solve(cap):
    prices,value,rule=optimize(cap,[28000.,1700.])
    print("cap",cap,prices,value,flush=True)
    center=tuple(int(round(x*1000)) for x in prices)
    best=None
    for dx in range(-3,20):
        for dy in range(-3,20):
            point=[prices[0]*(1+dx/300),prices[1]*(1+dy/300)]
            table=rule(point)
            a,_,n0=score(table,560/5000)
            _,b,n1=score(table,281/5000)
            cost=(n0+n1)/2
            if a<=1/640 and b<=1/20 and (best is None or best[0]>cost):
                best=float(cost),[float(a),float(b),float(n0),float(n1)],dx,dy,table
    print("chosen",best[:4] if best else None,flush=True)
    return dict(cap=cap,prices=center,rule=best[-1]) if best else None


if __name__=="__main__":
    import json
    from pathlib import Path
    for n in (528,544,576,640,768,1024):
        v=solve(n)
        if v:
            with Path(f"grid{n}.json").open("x") as out:
                json.dump(v,out,separators=(",",":"))
