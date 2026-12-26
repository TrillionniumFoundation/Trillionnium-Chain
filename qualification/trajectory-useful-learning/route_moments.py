"""Exact order of joint decisions needed to price a finite routing objective."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
import json


def need(ok):
    if not ok:
        raise ValueError("expected a small closed tree or a full integer score table")


def policies(nodes, root=1):
    yield ()
    if root in nodes:
        for left in policies(nodes,root*2):
            for right in policies(nodes,root*2+1):
                yield tuple(sorted((root,*left,*right)))


def subsets(s):
    for k in range(len(s)+1):
        yield from combinations(s,k)


def tips(t):
    return tuple(x for x in t if x*2 not in t and x*2+1 not in t)


def stop(t):
    return tuple(sorted(({1}|{2*i+j for i in t for j in (0,1)})-set(t)))


class Space:
    def __init__(self,nodes):
        v=tuple(nodes)
        need(len(v)<=15 and all(type(x) is int and x>0 for x in v))
        need(len(set(v))==len(v) and all(x==1 or x//2 in v for x in v))
        self.trees=tuple(sorted(policies(set(v)),key=lambda t:(len(t),t)))
        self.labels=tuple(tips(t) for t in self.trees)
        self.index={t:i for i,t in enumerate(self.trees)}
        self.signs=[]
        for t,a in zip(self.trees,self.labels,strict=True):
            self.signs.append([(self.index[tuple(x for x in t if x not in r)],
                                1 if len(r)%2==0 else -1) for r in subsets(a)])
        self.masks=[sum(1<<x for x in stop(t)) for t in self.trees]
        self.valid=sum(1<<x for x in (set(v)|set(stop(v))))

    def grades(self,weighted):
        pairs=tuple(weighted)
        need(all(type(m) is int and m>=0 and m&self.valid==m and
                 type(n) is int for m,n in pairs))
        return tuple(sum(n for m,n in pairs if not m&s) for s in self.masks)

    def coefficients(self,values):
        need(len(values)==len(self.trees) and all(type(x) is int for x in values))
        return {a:z for a,signs in zip(self.labels,self.signs,strict=True)
                if (z:=sum(s*values[i] for i,s in signs))}

    def witness(self,values):
        terms=self.coefficients(values)
        # Choose the largest contrast within the highest nonzero order.
        if not any(terms):
            return dict(order=0,constant=values[0])
        k=max(terms,key=lambda a:(len(a),abs(terms[a]),a))
        j=self.labels.index(k)
        plus,minus=([i for i,s in self.signs[j] if s==side] for side in (1,-1))
        need(len(plus)==len(minus)==2**(len(k)-1))
        pos=sum(values[i] for i in plus)
        neg=sum(values[i] for i in minus)
        need(pos-neg==terms[k])
        return dict(order=len(k),maxima=k,expanded=self.trees[j],coefficient=terms[k],
                    support_each=len(plus),even=str(F(pos,len(plus))),odd=str(F(neg,len(minus))))

    def dimensions(self):
        return dict(sorted(Counter(map(len,self.labels)).items()))


def example(depth):
    need(type(depth) is int and 1<=depth<=4)
    n=1<<depth
    space=Space(range(1,n))
    last=range(n//2,n)
    values=space.grades([(sum(1<<i for i in last),1)])
    rank=space.dimensions()
    k=len(last)
    coefficients=space.coefficients(values)
    need(rank[k]>=1 and coefficients.get(tuple(last))==1)
    return dict(depth=depth,policies=len(values),rank_increments=rank,order=k,
                parity_gap=str(F(1,2**(k-1))),
                witness=space.witness(values))


if __name__=="__main__":
    print(json.dumps([example(d) for d in range(1,5)],sort_keys=True,indent=2))
