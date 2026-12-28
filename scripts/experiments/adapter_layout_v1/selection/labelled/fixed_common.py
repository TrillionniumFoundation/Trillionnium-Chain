"""Best randomized terminal decision on the shared label envelope."""
from fractions import Fraction
from functools import lru_cache


@lru_cache(maxsize=100)
def terminal(n):
    a,b = 4440**n,4719**n
    unit = 5000**n
    left,used = unit,0
    for k in range(n+1):
        if a*640 >= left:
            mix = Fraction(left,a*640)
            return k,mix,(used+mix*b)/unit,Fraction(used,unit) if mix<1 else Fraction(used+b,unit)
        used += b
        left -= 640*a
        a = a*(n-k)*560//((k+1)*4440)
        b = b*(n-k)*281//((k+1)*4719)
    raise ArithmeticError("missing boundary")


def fixed_min(grain, randomize):
    idx = 2 if randomize else 3
    target = Fraction(19,20)
    for n in range(grain,2049,grain):
        if terminal(n)[idx] >= target:
            return n
    raise ValueError("no feasible fixed sample")


def curtailed(n, cutoff):
    return [[max(0,cutoff-(n-j)),min(j+1,cutoff)] for j in range(0,n+1,8)]


if __name__=="__main__":
    from verify_grid import forward
    for split in (True,False):
        n = fixed_min(8,split)
        print("fixed",split,n,[float(x) for x in terminal(n)])
    k = terminal(n)[0]
    table = curtailed(n,k)
    for p in (560,281):
        print("curtailed",p,*[float(x) for x in forward(table,n,p)])
