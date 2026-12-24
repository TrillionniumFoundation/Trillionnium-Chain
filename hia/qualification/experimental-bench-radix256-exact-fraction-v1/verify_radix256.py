"""Independent exact Euclidean arithmetic controls; no native compilation."""
from hashlib import sha256
import json
from pathlib import Path
import random

def step_old(r,d):
    q=0
    for _ in range(8):
        r <<= 1
        b = int(r >= d)
        if b: r -= d
        q=(q<<1)|b
    return q,r

def step_new(r,d):
    x=r<<8
    assert x < 1<<64
    q=x//d
    p=q*d
    assert p <= x and q < 256
    return q,x-p

def compare(r,d):
    assert 0 <= r < d
    a=step_old(r,d);b=step_new(r,d)
    assert a==b and 0<=b[1]<d
    return a
small=0
for d in range(1,257):
    for r in range(d): compare(r,d);small+=1
wide=[];rng=random.Random(0x424c4f4752414438)
for d in [3,1<<53,(1<<53)+1,(3<<52)-2,(3<<52)-1,*[rng.randrange(1<<53,3<<52) for _ in range(1024)]]:
    for r in sorted({0,1,d//2,d-2,d-1,rng.randrange(d)}):
        q,rem=compare(r,d);wide.append([d,r,q,rem])
# Full fixed-point fractions at both precisions and every byte-cell position.
full=0
for L in [4,8]:
    for d,r,_,_ in wide:
        acc=0;x=r
        for _ in range(4*L):
            q,x=compare(x,d);acc=(acc<<8)|q
        assert acc==(r<<(32*L))//d and x==(r<<(32*L))%d
        full+=1
p=Path('radix256-integer-controls.json');p.write_text(json.dumps({'small_exhaustive_pairs':small,'wide_admitted_steps':len(wide),'wide_full_fractions_both_precisions':full,'wide_rows_sha256':sha256(json.dumps(wide,separators=(',',':')).encode()).hexdigest(),'all_exact':True},sort_keys=True,indent=2)+'\n');print(p.read_text(),end='')
