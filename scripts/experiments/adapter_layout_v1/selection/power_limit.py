"""Oracle upper bounds at a binary64 design point, via exact likelihood ordering."""
from fractions import Fraction
from functools import lru_cache


@lru_cache(maxsize=256)
def oracle(n, q0):
    """Use all labelled events and exhaust 1/640 at the last admissible count."""
    if type(n) is not int or n<1 or not (0 < q0 < 1):
        raise ValueError("design")
    a,b = q0.as_integer_ratio()
    c,d = b-a, 2*b-a
    total0,total1 = b**n,(2*b)**n
    left = total0
    power = 0
    u,v = c**n,d**n
    for k in range(n+1):
        if 640*u >= left:
            mix = Fraction(left,640*u)
            return k,mix,Fraction(power, total1)+mix*Fraction(v,total1)
        left -= 640*u
        power += v
        u = (u*(n-k)*a)//((k+1)*c)
        v = (v*(n-k)*a)//((k+1)*d)
    raise ArithmeticError("missing boundary")


def minimum(q0, grain=1):
    low,high = 0,1
    target = Fraction(19,20)
    while oracle(grain*high,q0)[-1]<target:
        low,high=high,high*2
        if high*grain>4096:
            raise ValueError("design outside study")
    while high-low>1:
        j=(low+high)//2
        if oracle(grain*j,q0)[-1]>=target:
            high=j
        else:
            low=j
    return grain*high


if __name__=="__main__":
    from forward_reader import load
    for r in load()["cases"]:
        if r["name"]=="half":
            q0 = r["q0"]
            print(r["index"],q0,float(oracle(256,q0)[2]),minimum(q0),minimum(q0,8))
