"""Independent count-likelihood lower bound for the 19-position obstruction."""
from bisect import bisect_right
from fractions import Fraction as F
from math import comb
import json
import sys

from cluster import Q,P,mass,UNIT,check

N = 4096
K = 16
B = 36
DEN = 1<<B
RATIO = F(1004559563,10**9)
STEP = 16
INDEX = 8192
BASE = 1<<240
FACTOR = 31
NVAL = 78


def unit_grid():
    check(RATIO>1 and RATIO**STEP<=P*(1-Q)/(Q*(1-P)))
    a,b = RATIO.numerator,RATIO.denominator
    up = [BASE]
    lo = [BASE]
    for _ in range(INDEX):
        up.append(-(-up[-1]*b//a))
        lo.append(lo[-1]*b//a)
    lo.reverse()
    for _ in range(STEP*K*NVAL):
        lo.append(lo[-1]*a//b)
    return up[::-1],lo


def distribution(p):
    i,data = mass(N,p)
    return [0]*i+list(data)+[0]*(N+1-i-len(data))


def half(low):
    outer,base = (Q,P) if low else (P,Q)
    a,b = distribution(outer),distribution(base)
    pivot = 3623 if low else 3624
    direction = -1 if low else 1
    extra = UNIT-sum(b)
    c = F(a[pivot],b[pivot]+extra)
    weights = []
    for i in range(NVAL):
        k = pivot+direction*i
        x = sum(a[:k]) if low else sum(a[k+1:])
        weights.append((b[k]*DEN//UNIT,x,a[k]))
    return c,weights


def mark(x,a,y,b,r,t):
    # Relative tail weight is the mean product of the two order statistics.
    if r>1:
        return (BASE*(x*x*(r+1)*(r+2)+3*x*a*(r+2)+3*a*a)
                //((r+1)*(r+2)*UNIT**2))
    return BASE*(2*x+a)*((t+1)*y+b)//(2*(t+1)*UNIT**2)


def histogram(vals,j,negative,limit=5):
    # The exponent index is a sum of STEP per integer away from the pivot,
    # plus the down-rounded conditional rank factor. Pack the coefficients only.
    stride = j*B+1
    words = [0]*STEP
    poly = 0
    for b,(wb,zb,fb) in enumerate(vals):
        for size in range(2,min(limit,j)+1):
            rest = poly**(j-size)
            if not rest:
                continue
            constant = rest*comb(j,size)*wb**(size-1)
            for a in range(b,len(vals)):
                wa,za,fa = vals[a]
                r,t = (size,0) if a==b else (1,size-1)
                rank = mark(za,fa,zb,fb,r,t)
                key = bisect_right(negative,rank)-1
                if key<0:
                    continue
                exponent,part = divmod(key,STEP)
                distance = b*(size-1)+a
                value = constant*wa*(1 if a==b else size)
                words[part] += value<<(stride*(distance+exponent))
        poly += wb<<(b*stride)
    n = j*(len(vals)-1)+INDEX//STEP+1
    result = [0]*(n*STEP)
    for k,v in enumerate(words):
        i = k
        # Byte slices avoid a quadratic series of large shifts.
        raw = v.to_bytes((n*stride+7)//8,"little")
        for start in range(0,n*stride,stride):
            x = int.from_bytes(raw[start//8:(start+stride+7)//8],"little")
            result[i] = (x>>(start%8))&((1<<stride)-1)
            i += STEP
    check(sum(result)<=sum(w[0] for w in vals)**j)
    return result


def support(h,grid,c):
    return [(grid[i]*c.numerator//c.denominator,w) for i,w in enumerate(h) if w]


def intersection(left,right):
    remaining = sum(w for v,w in right)
    total = prefix = table = 0
    for x,weight in left:
        while table<len(right) and right[table][0]<=x:
            value,w = right[table]
            prefix += value*w
            remaining -= w
            table += 1
        total += weight*(prefix+remaining*x)
    return total


def compute(limit=5):
    neg,grid = unit_grid()
    c,u = half(True)
    d,v = half(False)
    rows = []
    for j in range(2,K-1):
        left = support(histogram(u,j,neg,limit),grid,FACTOR*c**j)
        right = support(histogram(v,K-j,neg,limit),grid,d**(K-j))
        order = intersection(left,right)
        check(intersection(right,left)==order)
        value = F(102*comb(K,j)*order,BASE*DEN**K)
        rows.append((j,len(left),len(right),str(value)))
        print(j,float(value),file=sys.stderr,flush=True)
    total = sum(F(a[-1]) for a in rows)
    return dict(rows=rows,bound=str(total),beta=str(total-F(FACTOR,1000)),ratio=str(RATIO),
                bits=B,limit=limit,excluded=total>F(81,1000),released=False)


if __name__=="__main__":
    print(json.dumps(compute(),sort_keys=True,separators=(",",":")))
