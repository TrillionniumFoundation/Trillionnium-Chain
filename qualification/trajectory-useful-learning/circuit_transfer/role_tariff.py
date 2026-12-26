"""Exact separation or a dominating mixture for additive action tariffs."""
from fractions import Fraction as Q
from itertools import combinations

from growth_audit import require


def payoff(v):
    a,b,c=(v[k] for k in ("right_tool","false_tool","wrong_name"))
    return (a,-b,-c,-(a+b+c))


def diff(a,b):
    return tuple(x-y for x,y in zip(a,b,strict=True))


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def solve(eq):
    n=len(eq)
    a=[list(map(Q,row))+[Q(rhs)] for row,rhs in eq]
    require(all(len(row)==n+1 for row in a),"square")
    for j in range(n):
        i=next((i for i in range(j,n) if a[i][j]),None)
        if i is None:
            return None
        a[j],a[i]=a[i],a[j]
        k=a[j][j]
        for m in range(j,n+1):
            a[j][m]/=k
        for i in range(n):
            if i!=j and a[i][j]:
                k=a[i][j]
                for m in range(j,n+1):
                    a[i][m]-=k*a[j][m]
    x=tuple(row[-1] for row in a)
    require(all(dot(r,x)==b for r,b in eq),"solution")
    return x


def check(base,others,proof):
    require(bool(others),"competitors")
    if set(proof)=={"prices","margin"}:
        v=tuple(map(Q,proof["prices"]))
        require(len(v)==3 and min(v)>=0,"prices")
        margin=min(dot((1,*v),diff(base,x)) for x in others.values())
        require(margin>0 and Q(proof["margin"])==margin,"strict")
    else:
        require(set(proof)=={"mixture","surplus"} and set(proof["mixture"])<=set(others),"mixture")
        m={k:Q(v) for k,v in proof["mixture"].items()}
        require(0<len(m)<=4 and min(m.values())>0 and sum(m.values())==1,"mixture mass")
        delta=[sum(v*others[k][j] for k,v in m.items())-b for j,b in enumerate(base)]
        require(min(delta)>=0 and list(map(Q,proof["surplus"]))==delta,"dominance")
    return True


def mixture(base,others):
    keys=tuple(sorted(others))
    for size in range(1,min(4,len(keys))+1):
        for selected in combinations(keys,size):
            a=list(zip(*(diff(others[k],base) for k in selected),strict=True))
            if any(max(row)<0 for row in a):
                continue
            for subset in combinations(range(4),size-1):
                weights=solve([((1,)*size,1),*((a[j],0) for j in subset)])
                if weights is None or min(weights)<=0:
                    continue
                surplus=[dot(row,weights) for row in a]
                if min(surplus)>=0:
                    return dict(mixture=dict(zip(selected,weights,strict=True)),surplus=surplus)
    return None


def separate(profile,competitors):
    base=payoff(profile)
    others={k:payoff(w) for k,w in competitors.items()}
    proof=mixture(base,others)
    if proof is not None:
        check(base,others,proof)
        return proof
    # q0>=1, q1..3>=0 and q.(v-v_i)>=1. Normalize q0 only after solving.
    constraints=[(tuple(int(i==j) for i in range(4)),int(j==0)) for j in range(4)]
    gaps=tuple(diff(base,w) for w in others.values())
    constraints.extend((d,1) for d in gaps)
    for eq in combinations(constraints,4):
        q=solve(eq)
        if q is None or any(dot(a,q)<b for a,b in constraints):
            continue
        p=tuple(w/q[0] for w in q)
        proof=dict(prices=p[1:],margin=min(dot(p,d) for d in gaps))
        check(base,others,proof)
        return proof
    raise ValueError("missing primal or dual witness")
