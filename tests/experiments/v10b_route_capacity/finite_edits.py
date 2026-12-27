"""Independent small-domain witnesses for both edit budgets and observable tables."""
from fractions import Fraction as F
from itertools import product
import math
import sys

from bounds import minimum_edits,table_upper
from fit_menu import check,compact,np


def options(n):
    for r in range(n+1):
        for u in range(n+1):
            for c in range(u+1):
                yield n,r,c,u


def brute(files):
    choices=[i for i,(_,_,c,u) in enumerate(files) for _ in range(u-c)]
    bestf=bestr=None
    tries=0
    for mask in product((False,True),repeat=len(choices)):
        chosen=[i for i,enabled in zip(choices,mask,strict=True) if enabled]
        gains=[F(c+chosen.count(i)-r,n) for i,(n,r,c,u) in enumerate(files)]
        w,l=sum(v>0 for v in gains),sum(v<0 for v in gains)
        m=w+l
        positive=(len(files)>=20 and w>l and sum(gains)*10**6>=len(files) and
                  80*sum(math.comb(m,j) for j in range(w,m+1))<=2**m)
        if positive:
            bestf=min(len(set(chosen)),bestf if bestf is not None else math.inf)
            bestr=min(len(chosen),bestr if bestr is not None else math.inf)
        tries+=1
    return bestf,bestr,tries


def sweep():
    cases=tries=impossible=positive=0
    for fixed,loss,a,b,c in product(range(4,11),range(2),options(2),options(1),options(1)):
        tests=[a,b,c]+[(1,0,1,1)]*fixed+[(1,1,0,0)]*loss+[(1,1,1,1)]*(17-fixed-loss)
        nf,nr,count=brute(tests)
        check(nf==minimum_edits(tests,False) and nr==minimum_edits(tests,True),"exact edit counts")
        tries+=count
        cases+=1
        impossible+=nf is None
        positive+=nf is not None and nf>0
    tables=0
    for correct in product((0,1),repeat=9):
        matrix=np.array(correct).reshape(3,3)
        for keys in ((0,0,1),(0,1,0),(0,0,0),(0,1,2)):
            size=len(set(keys))
            weights=[1,1,2]
            value,cells=table_upper(keys,matrix,weights,4)
            maximum=max(sum(int(matrix[assign[k],i])*weights[i] for i,k in enumerate(keys))
                        for assign in product(range(3),repeat=size))
            check(cells==size and value==F(maximum,4),"tabular optimum")
            tables+=3**size
    return dict(cases=cases,edit_subsets=tries,impossible=impossible,need_changes=positive,
                table_assignments=tables)


if __name__=="__main__":
    sys.stdout.buffer.write(compact(sweep()))
