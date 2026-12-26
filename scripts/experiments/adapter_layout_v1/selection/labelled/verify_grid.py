"""Finite horizon bounds for observing the reversal labels in the stated two-point family."""
from fractions import Fraction
import json
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
B, BASE, SCALE = 8, 5000, 1000
KERNEL = [comb(B,k) for k in range(B+1)]
CAPS = (576,640,768,1024)


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def validate(rows,cap):
    require(cap >= B and cap%B == 0 and len(rows)==1+cap//B and rows[0]==[0,1],"grid")
    for i,(accept,retain) in enumerate(rows):
        require(type(accept) is int and type(retain) is int and
                0 <= accept <= retain <= i*B+1,"nonmonotone decision")
    require(rows[-1][0]==rows[-1][1],"cap")


def forward(rows,cap,p):
    """Exact path counts under q=p/5000 including both stop decisions."""
    validate(rows,cap)
    live = {0:1}
    cost = take = skip = 0
    for i,(lo,hi) in enumerate(rows):
        n = i*B
        following = {}
        for r,count in live.items():
            if lo <= r < hi:
                for k,ways in enumerate(KERNEL):
                    following[r+k] = following.get(r+k,0)+count*ways
            else:
                mass = count * p**r * (BASE-p)**(n-r) * BASE**(cap-n)
                cost += n*mass
                if r < lo:
                    take += mass
                else:
                    skip += mass
        live = following
    require(not live and take+skip==BASE**cap, "terminal mass")
    return Fraction(take,take+skip), Fraction(cost,take+skip)


def lower(cap,prices):
    """Penalized backward recursion on all prefixes, independent of the policy."""
    x,y = prices
    require(all(type(k) is int and k>=0 for k in prices), "dual prices")
    tail = None
    den = BASE**cap
    for n in range(cap,-1,-B):
        left = 4440**n * BASE**(cap-n)
        right = 4719**n * BASE**(cap-n)
        values = []
        for k in range(n+1):
            stop = min(x*left, y*right)
            if tail is None:
                values.append(stop)
            else:
                future = sum(w*tail[k+j] for j,w in enumerate(KERNEL))
                go = future + B*SCALE*(left+right)
                values.append(min(go,stop) if n else go)
            if k<n:
                left = left//4440*560
                right = right//4719*281
        tail = values
    return (Fraction(tail[0],den)-Fraction(x,640)-Fraction(y,20))/(2*SCALE)


def verify(data):
    cap,rows = data["cap"],data["rule"]
    fa,n0 = forward(rows,cap,560)
    power,n1 = forward(rows,cap,281)
    require(fa*640<=1 and (1-power)*20<=1, "operating errors")
    optimum = lower(cap,data["prices"])
    cost = (n0+n1)/2
    require(0<optimum<=cost, "weak duality")
    return dict(cap=cap, type_one=float(fa), miss=float(1-power),
                null_rows=float(n0), benefit_rows=float(n1), expected=float(cost),
                lower_bound=float(optimum), max_gap=float(cost-optimum))


if __name__ == "__main__":
    for cap in CAPS:
        src = json.loads((HERE/f"grid{cap}.json").read_bytes())
        require(src["cap"]==cap,"cap identity")
        print(json.dumps(verify(src),allow_nan=False),flush=True)
