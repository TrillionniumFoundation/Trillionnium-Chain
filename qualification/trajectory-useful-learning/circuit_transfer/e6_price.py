"""Bound utility from five fixed-point statistics per shard, without the actor or its PMFs."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

SCALE = 1<<64
TAIL = F(1,20)
STOP = -F(1,100)
LAW = ("own","aligned","neutral","reversed")
NAMES = {"e6","zero147"} | {p+"_"+k for p in ("hard","direct","adam","apg")
                            for k in ("wait","read","terminal")}
POPULATION = "522e4af38a52fa747b17faab8b2e414ed4332a18fee14e9bf522cb01b9bb4953"


def expect(ok,reason):
    if not ok:
        raise ValueError(reason)


def check_row(t,shards):
    expect(isinstance(t,F) and -1<=t<=3,"loss threshold")
    expect(type(shards) is list and len(shards)==4,"part count")
    lo = [F(0)]*5
    hi = lo.copy()
    for row in shards:
        expect(type(row) is list and len(row)==5,"width")
        expect(all(type(x) is int for x in row),"integer observations")
        for j,(x,bounds) in enumerate(zip(row,[(-3,1),(1,7),(0,1),(0,1),(0,4)])):
            a,b = bounds
            expect(a*SCALE<=x<=b*SCALE,"range")
            lo[j] += F(x,4*SCALE)
            hi[j] += min(F(x+1,SCALE),F(b))/4
        expect(row[2]<=row[3],"tail order")
        expect(F(row[4],SCALE) <= (3-t)*F(row[2]+1,SCALE),"excess bound")
    # Pr(L>t)<=alpha<=Pr(L>=t) is the subgradient condition.
    expect(hi[2]<=TAIL<=lo[3],"uncertified threshold")
    low = lo[0]-hi[1]/100-(t+hi[4]/TAIL)/4
    high = hi[0]-lo[1]/100-(t+lo[4]/TAIL)/4
    expect(0<=high-low<=F(601,100*SCALE),"accounting uncertainty")
    return low,high


def read_price(r):
    expect(type(r) is dict and set(r)=={"t","shards","exact","j"},"shape")
    expect(type(r["t"]) is str and len(r["t"])<100,"threshold length")
    t = F(r["t"])
    expect(str(t)==r["t"],"canonical")
    return check_row(t,r["shards"])


def certify(packet):
    expect(packet["schema"]=="e6-fixed-law-shards.research.1","schema")
    expect(packet["production"] is False,"research")
    expect(packet["population"]==POPULATION and packet["historical_matches"]==14,"sample")
    expect(type(packet["scale"]) is int and packet["scale"]==SCALE,"scale")
    expect(packet["shard_sizes"]==[32]*4 and set(packet["rows"])==set(LAW),"coverage")
    prices = {}
    for name in LAW:
        table = packet["rows"][name]
        expect(set(table)==NAMES and table["zero147"]==table["e6"],"comparison coverage")
        prices[name] = {k:read_price(row) for k,row in table.items()}
    result = {}
    for k in sorted(NAMES):
        row = {}
        for name in LAW:
            lo,hi = prices[name][k]
            old_lo,old_hi = prices[name]["e6"]
            a,b = lo-old_hi,hi-old_lo
            row[name] = dict(j_mid=float((lo+hi)/2),gain_mid=float((a+b)/2),
                             sign=1 if a>0 else -1 if b<0 else 0,
                             gain_over_stop_upper=str(hi-STOP))
        bound = max(prices[name][k][1]-STOP for name in LAW)
        # One shared risk threshold works for all mixture weights. Raising the
        # threshold by d increases the tail objective by at most d.
        t = {name:F(packet["rows"][name][k]["t"]) for name in LAW}
        common = max(t.values())
        lower = min(prices[name][k][0]-(common-t[name])/4-prices[name]["e6"][1] for name in LAW)
        vertex = min(prices[name][k][1]-prices[name]["e6"][0] for name in LAW)
        expect(lower<=vertex,"mixture sandwich")
        result[k] = dict(by_law=row,mixture_advantage_upper=str(bound),
                         common_threshold=str(common),worst_gain_lower=str(lower),
                         worst_gain_vertex_upper=str(vertex),
                         beats_base_on_all_mixtures=bool(lower>0),
                         strictly_beats_base_each_law=all(x["sign"]==1 for x in row.values()),
                         strictly_below_stop_every_mixture=bound<0)
    return dict(methods=result,per_J_width_at_most=str(F(601,100*SCALE)),
                certified_thresholds=len(NAMES)*len(LAW),accepted_for_payment=False)


INPUT = "7f6cf2d53a1873fb4ea2cb824deb3a92f483e051ad73fb1b39d2536b76815d41"


def parse_unique(pairs):
    obj = dict(pairs)
    expect(len(obj)==len(pairs),"duplicate field")
    return obj


def read(path):
    data = path.read_bytes()
    expect(sha256(data).hexdigest()==INPUT,"fixture pin")
    return certify(json.loads(data,object_pairs_hook=parse_unique))


if __name__=="__main__":
    print(json.dumps(read(Path(sys.argv[1])),sort_keys=True,indent=2))
