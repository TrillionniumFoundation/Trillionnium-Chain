"""Small rational witness for an impossible rank-constrained residual edit.

Research only. The caller owns the trusted score table and error budgets.
No challenge, model loading, identity, authorization or settlement is implied.
"""
from fractions import Fraction as Q


def scalar(v):
    if type(v) not in (int,Q) or v.numerator.bit_length()>1024 or v.denominator.bit_length()>1024:
        raise ValueError("bounded exact rational required")
    return Q(v)


def positions(a,n):
    if type(a) not in (tuple,list) or len(a)!=n or not all(type(i) is int and i>=0 for i in a):
        raise ValueError("indices")
    if len(set(a))!=n:
        raise ValueError("duplicate indices")
    return a


def pick(table,rows,cols):
    if type(table) not in (tuple,list) or len(table)<=max(rows):
        raise ValueError("row index")
    out = []
    for i in rows:
        row = table[i]
        if type(row) not in (tuple,list) or len(row)<=max(cols):
            raise ValueError("column index")
        out.append([scalar(row[j]) for j in cols])
    return out


def inverse(a):
    n = len(a)
    aug = [row+[Q(j==i) for j in range(n)] for i,row in enumerate(a)]
    for j in range(n):
        p = next((i for i in range(j,n) if aug[i][j]),None)
        if p is None:
            return None
        aug[p],aug[j] = aug[j],aug[p]
        pivot = aug[j][j]
        aug[j] = [v/pivot for v in aug[j]]
        for i in range(n):
            if i!=j and aug[i][j]:
                w = aug[i][j]
                aug[i] = [x-w*y for x,y in zip(aug[i],aug[j],strict=True)]
    return [row[n:] for row in aug]


def obstruction(rank,rows,cols,required,tolerance):
    """Return a strict exclusion or 'unknown'. Unknown never certifies feasibility."""
    if type(rank) is not int or not 0<=rank<=7:
        raise ValueError("rank")
    rows,cols = positions(rows,rank+1),positions(cols,rank+1)
    center = pick(required,rows,cols)
    errors = pick(tolerance,rows,cols)
    if any(v<0 for row in errors for v in row):
        raise ValueError("negative tolerance")
    inv = inverse(center)
    if inv is None:
        return "unknown",None
    sums = list(map(sum,errors))
    bound = max(sum(abs(v)*s for v,s in zip(row,sums,strict=True)) for row in inv)
    return ("excluded" if bound<1 else "unknown"),bound
