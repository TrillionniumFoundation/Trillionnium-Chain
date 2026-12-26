"""Check an allocation table without invoking the policy search or its evaluator."""
from fractions import Fraction
from hashlib import sha256
from math import comb, lcm
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
CAP = 256
SLOTS = 32
ALPHA, BETA = Fraction(1, 640), Fraction(1, 20)
GRID = (1, 2, 4, 8, 16, 32, 64, 128, 256)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def number(pair):
    require(type(pair) is list and len(pair)==2 and all(type(n) is int for n in pair)
            and pair[0] >= 0 and pair[1] > 0, "nonnegative rational")
    return Fraction(*pair)


def boundaries(batch, cuts):
    require(len(cuts)==1+CAP//batch and cuts[0]==[0, 1], "grid or initial observation")
    require(cuts[-1][0]==cuts[-1][1], "terminal decision")
    for j, (r, a) in enumerate(cuts):
        require(type(r) is int and type(a) is int and 0 <= r <= a <= j*batch+1, "thresholds")


def conditional(batch, cuts, p, q):
    """Backward probability of acceptance and remaining comparisons starting in each state."""
    boundaries(batch, cuts)
    kernel = [comb(batch,k)*p**k*(q-p)**(batch-k) for k in range(batch+1)]
    denom = 1
    for n in range(CAP,-1,-batch):
        r,a = cuts[n//batch]
        adopts, draws = [], []
        for s in range(n+1):
            if s < r or s >= a:
                adopts.append(denom if s >= a else 0)
                draws.append(0)
            else:
                adopts.append(sum(m*v for m,v in zip(kernel,adoption[s:s+batch+1],strict=True)))
                draws.append(batch*denom+sum(m*v for m,v in zip(kernel,remaining[s:s+batch+1],strict=True)))
        adoption, remaining = adopts, draws
        if n:
            denom *= q**batch
    return Fraction(adoption[0],denom), Fraction(remaining[0],denom)


def bound(batch, x, y):
    """Independent likelihood-ratio recursion, normalized under the null.

    At depth n the common denominator is D * 5**n * 10**(CAP-n).
    The equal-probability null continuation divides each child value by
    2**batch. The denominator ratio exactly cancels that factor.
    """
    scale = lcm(x.denominator, y.denominator)
    left, right = int(scale*x), int(scale*y)
    kernel = [comb(batch,k) for k in range(batch+1)]
    future = []
    for n in range(CAP,-1,-batch):
        d = 10**(CAP-n)
        unit = 5**n*d
        values = []
        for s in range(n+1):
            alternative = 7**s * 3**(n-s) * d
            stop = min(left*unit, right*alternative)
            if n == CAP:
                values.append(stop)
                continue
            pay = batch*scale*(unit+alternative)
            pay += sum(a*b for a,b in zip(kernel,future[s:s+batch+1],strict=True))
            values.append(min(pay,stop) if n else pay)
        future = values
    return Fraction(future[0],scale*10**CAP) - x*ALPHA - y*BETA


def fixed_size(batch, randomize):
    for n in range(batch, CAP+1, batch):
        a = 0
        b = 10**n
        for s in range(n,-1,-1):
            count = comb(n,s)
            hit = count*7**s*3**(n-s)
            if (a+count)*640 > 2**n:
                w = (ALPHA*2**n - a)/count if randomize else Fraction(0)
                if (b-w*hit)*20 <= 10**n:
                    return n, s, w, (a+w*count)/2**n, (b-w*hit)/10**n
                break
            a += count
            b -= hit
    raise ValueError("no fixed-size test")


def verify(run):
    batch = run["batch"]
    require((run["slots"],run["horizon"]) == (SLOTS,CAP) and batch in GRID, "claim domain")
    weights = list(map(number,run["weights"]))
    require(sum(weights)==1 and len(weights)==len(run["policies"])==3, "probability mass")
    p0 = p1 = n0 = n1 = Fraction(0)
    for w, rule in zip(weights,run["policies"],strict=True):
        a,u = conditional(batch,rule,1,2)
        b,v = conditional(batch,rule,7,10)
        p0 += w*a
        p1 += w*(1-b)
        n0 += w*u
        n1 += w*v
    require((p0,p1,n0,n1)==tuple(map(number,run["expectations"])), "recorded expectations")
    require(p0<=ALPHA and p1<=BETA, "error budget")
    x,y = map(number,run["multipliers"])
    require(bound(batch,x,y)==n0+n1, "dual gap")
    n,s,w,fa,miss = fixed_size(batch,False)
    record = run["fixed"]
    require(record[:2]==[n,s+1] and list(map(number,record[2:]))==[fa,miss], "fixed rule")
    m,t,r,_,_ = fixed_size(batch,True)
    average = (n0+n1)/2
    return dict(batch=batch, no_gain_rows=float(n0), gain_rows=float(n1),
                average_rows=float(average), average_batches=float(average/batch),
                randomized_fixed_rows=m, fixed_cutoff_rows=n,
                saving_vs_randomized=float(1-average/m), fractional_cut=[t,float(r)])


def analyze(data):
    require(data["schema"]=="binary-selection-allocation-v1" and
            data["iid_win_rates"]==[[1,2],[7,10]] and
            all(data[k] is False for k in ("operator_evaluation","hepta_execution",
                                             "production_activation","shared_model_selected")),
            "scope")
    require(tuple(x["batch"] for x in data["runs"])==GRID, "coverage")
    results = [verify(x) for x in data["runs"]]
    require(all(x["average_rows"] <= y["average_rows"] for x,y in zip(results,results[1:])),
            "nested batch grids")
    return results


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv)>1 else HERE / "result.json"
    require(sha256((HERE / "selection_dp.py").read_bytes()).hexdigest() ==
            "4d7525ce67106c29beab2e9861a8593e102cd16ac21960d30d46b0aef9055db6", "source identity")
    if len(sys.argv)==1:
        require(sha256(path.read_bytes()).hexdigest() ==
                "c7b8a678cb713a79766ca95998c5221a234fe9970b5b62c4d603d6de3fb84d81", "archive identity")
    print(json.dumps(analyze(json.loads(path.read_bytes())), indent=2))
