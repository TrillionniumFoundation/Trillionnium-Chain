"""Find rational witnesses, without trusting approximate LP values in verification."""
from scipy.optimize import linprog

from robust_edge import F,PINS,confirm,dot,encode,load,require,sys


def exact(n,equations):
    """Try independent active constraints in order. Failure cannot certify a candidate."""
    basis = {}
    for row,rhs in equations:
        z = {j:F(int(a)) for j,a in enumerate([*row,rhs]) if a}
        for k,w in basis.items():
            if k in z:
                c = z[k]
                for j,v in w.items():
                    z[j] = z.get(j,0)-c*v
                    if not z[j]:
                        del z[j]
        if not z or min(z)==n:
            continue
        first = min(z)
        row = {j:v/z[first] for j,v in z.items()}
        for w in basis.values():
            if first in w:
                c = w[first]
                for j,v in row.items():
                    w[j] = w.get(j,0)-c*v
                    if not w[j]:
                        del w[j]
        basis[first] = row
        if len(basis)==n:
            break
    require(len(basis)==n,"no basis")
    return [basis[i].get(n,F(0)) for i in range(n)]


def vertex(c,a,b,bounds,e=(),f=()):
    solution = linprog(c,A_ub=a,b_ub=b,A_eq=e or None,b_eq=f or None,
                       bounds=bounds,method="highs-ds")
    require(solution.success,"lp")
    n = len(c)
    equations = list(zip(e,f,strict=True))
    for i,(lo,hi) in enumerate(bounds):
        for target in (lo,hi):
            if target is not None and abs(solution.x[i]-target)<1e-8:
                equations.append(([int(j==i) for j in range(n)],target))
    for row,rhs in zip(a,b,strict=True):
        if abs(dot(row,solution.x)-rhs)<1e-6:
            equations.append((row,rhs))
    return exact(n,equations)


def solve(rows,b):
    s,n = len(rows),len(rows[0])
    a = [[-v for v in r]+[1] for r in rows]+[[1]*n+[0]]
    # max v with -Gx+v <= 0, 1'x <= b.
    point = vertex([0]*n+[-1],a,[0]*s+[b],[(0,1)]*n+[(None,None)])
    # min b t + sum_j r_j with G'p <= t + r, p a probability vector.
    dual = [[*col,-1,*[-int(j==i) for j in range(n)]] for i,col in enumerate(zip(*rows,strict=True))]
    distribution = vertex([0]*s+[b]+[1]*n,dual,[0]*n,[(0,None)]*(s+n+1),
                          [[1]*s+[0]*(n+1)],[1])
    cert = dict(x=list(map(str,point[:-1])),p=list(map(str,distribution[:s])),net100=str(point[-1]))
    confirm(rows,b,cert)
    return cert


if __name__=="__main__":
    out = {}
    for d in PINS:
        rows = load(sys.argv[1],d)[0]
        out[d] = [solve(rows,b) for b in range(13)]
    print(encode(out).decode())
