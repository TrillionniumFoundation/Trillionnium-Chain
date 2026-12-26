"""Retained-window schedule and distribution-free pilot accounting."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json

import batch_bound as b
import cluster as c
from cluster import check

PIN = "2caff5e944ed0d28cfd695fd037f4f048be7119d43f0337fa19bc512848c3bd1"
CAP = 512
PILOT = 16
CUT = 175


def schedule():
    windows = [[PILOT]*c.M]
    for t in range(112):
        left = [int((i-t)%c.M<7) for i in range(c.M)]
        windows.extend([[36+i for i in left],[37-i for i in left]])
    return windows


def check_grid(rows):
    check(len(rows)>0 and rows[0]==[PILOT]*c.M)
    for row in rows:
        check(len(row)==c.M and all(type(v) is int and v>=0 for v in row))
        check(sum(row)-min(row)<=CAP)
    check([sum(col) for col in zip(*rows)]==[b.COUNT]*c.M)
    cap = c.M*CAP//(c.M-1)
    minimum = -(-c.M*b.COUNT//cap)
    return dict(windows=len(rows),minimum=minimum,max_full=cap,total=sum(map(sum,rows)),
                largest=max(map(sum,rows)),largest_retained=max(sum(r)-min(r) for r in rows),
                grid=sha256(bytes(v for row in rows for v in row)).hexdigest())


def proof():
    path = Path(__file__).with_name("batch_bound.json")
    blob = path.read_bytes()
    check(sha256(blob).hexdigest()==PIN)
    r = json.loads(blob)["primary"]
    grid = check_grid(schedule())
    check(grid["minimum"]==grid["windows"] and r["size"]==CAP and
          r["cut"]==b.CUT and (c.M-1)*b.COUNT==r["per_version"])
    n = (c.M-1)*PILOT
    miss = c.M*c.below(n,c.P-b.D,CUT)
    # In an uninformative population the easiest direction has success rate at most 1/2 + D.
    advance = 2*c.M*c.below(n,F(1,2)-b.D,n-CUT+1)
    entries = c.M*(PILOT+(b.COUNT-PILOT)*advance)
    # A single latent sign shared across every entry is a different model.
    size = (c.M-1)*b.COUNT
    lower = c.tail(1,size,c.Q,b.D,b.CUT)[0]-c.below(n,c.Q-b.D,CUT)
    failure = 1-c.tail(1,size,c.P,b.D,b.CUT)[1]
    return dict(schedule=grid,formal=r["false"],power=str(1-F(r["miss"])-miss),
                pilot_miss=str(miss),pilot_null=str(advance),null_cost=str(entries),
                shared_false_floor=str(lower),shared_miss_floor=str(failure),bound_source=PIN,
                paid=False)


if __name__=="__main__":
    print(json.dumps(proof(),sort_keys=True,separators=(",",":")))
