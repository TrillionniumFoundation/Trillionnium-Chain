"""Candidate generation only. The verifier below the solver requires no optimization package."""
from fractions import Fraction as F
import json
import sys

import numpy as np
from scipy.optimize import linprog

from shift_inputs import verified
from shift_value import LEVELS,PERIODS,need,problem,validate


def rational(rows,dimension):
    # Exact solution of the indicated face, if it contains a unique point.
    matrix = [[F(v) for v in row] for row in rows]
    need(all(len(r)==dimension+1 for r in matrix),"system")
    pivot = 0
    for col in range(dimension):
        i = next((i for i in range(pivot,len(matrix)) if matrix[i][col]),None)
        need(i is not None,"underdetermined")
        matrix[i],matrix[pivot] = matrix[pivot],matrix[i]
        d = matrix[pivot][col]
        matrix[pivot] = [v/d for v in matrix[pivot]]
        for j,r in enumerate(matrix):
            if j!=pivot and r[col]:
                matrix[j] = [x-r[col]*y for x,y in zip(r,matrix[pivot],strict=True)]
        pivot += 1
    need(not any(any(r) for r in matrix[pivot:]),"inconsistent face")
    return [r[-1] for r in matrix[:pivot]]


def generate(scope):
    c,rows,_,_ = scope
    n = len(c)
    g = np.array(rows,dtype=float).reshape(-1,n)
    r = linprog(-np.array(c,dtype=float),-g,np.zeros(len(rows)),np.ones((1,n)),[1.],
                bounds=(0,None),method="highs-ds")
    need(r.success,"optimizer")
    p = [i for i,v in enumerate(r.x) if v>1e-9]
    active = [row for row,z in zip(rows,r.ineqlin.residual,strict=True) if abs(z)<1e-8]
    subset = rational([[1]*(len(p)+1)]+[[row[i] for i in p]+[0] for row in active],len(p))
    x = [F(0)]*n
    for i,v in zip(p,subset,strict=True):
        x[i] = v
    value = sum(x[i]*c[i] for i in p)
    support = [i for i,v in enumerate(r.ineqlin.marginals) if v< -1e-9]
    tied = [i for i,v in enumerate(r.lower.marginals) if abs(v)<1e-7]
    weights = rational([[rows[j][i] for j in support]+[value-c[i]] for i in tied],len(support))
    proof = dict(prob=list(map(str,x)),dual=[[i,str(v)] for i,v in zip(support,weights,strict=True)])
    need(validate(scope,proof)["exact"],"gap")
    return proof


if __name__=="__main__":
    data = verified(sys.argv[1])
    values = {e+"_"+k:generate(problem(data,e,k)) for e in PERIODS for k in LEVELS}
    print(json.dumps(values,sort_keys=True,separators=(",",":")))
