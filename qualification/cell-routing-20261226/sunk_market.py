"""Offline commitment benchmark. Amounts are utility scores, never transfers."""
from hashlib import sha256
from pathlib import Path
import json
from functools import cache
from itertools import product

BITS=(1,2,4,8)
STATES=range(16)
INPUT={"massive_local.json":"dbd638da2a3826cf96d215a9028e1da801a838ec7e20082699e7ec683f269405",
       "massive_local_f.json":"d63a59c2fb982d0576a4d894ead7153af2d0bdcb8414f43765fd5d9c494eac9c"}


def need(condition):
    if not condition:
        raise ValueError("invalid commitment witness")


def submasks(mask):
    m=mask
    while m:
        yield m
        m=(m-1)&mask


def aggregate(folder):
    """Only public-task score differences. Discard model parameters and examples."""
    data=[]
    for name,pin in INPUT.items():
        raw=(Path(folder)/name).read_bytes()
        need(sha256(raw).hexdigest()==pin)
        data.append(json.loads(raw))
    need(data[0]["policy"]["dev"]==data[1]["policy"]["dev"])
    tables={"dev":data[0]["policy"]["dev"]}
    tests={**data[0]["tests"],**data[1]["tests"]}
    for name,key in (("v","v"),("t","t"),("fourth","f")):
        for j,suffix in enumerate(("seen","new")):
            tables[name+"_"+suffix]=[{m:v[j] for m,v in r.items()} for r in tests[key]["table"]]
    return {name:[{mask:2*(score-row[str(b)]) for mask,score in row.items()
                   if int(mask).bit_count()<=3} for b,row in zip(BITS,table,strict=True)]
            for name,table in tables.items()}


@cache
def networks():
    graphs=[]
    for send_to in product(range(4),repeat=4):
        choices=list(BITS)
        for owner,dest in zip(BITS,send_to,strict=True):
            choices[dest]|=owner
        if max(b.bit_count() for b in choices)<=3:
            graphs.append(tuple(choices))
    need(len(set(graphs))==len(graphs)==240)
    return tuple(sorted(graphs))


def suppliers(g):
    return sum(k^b for b,k in zip(BITS,g,strict=True))


def support(g):
    # Every used endpoint, buyer as well as supplier.
    return suppliers(g)|sum(b for b,k in zip(BITS,g,strict=True) if b!=k)


def realized(panel,g,available,effort=0):
    chosen=suppliers(g)
    delivered=chosen&available
    gross=sum(row[str((mask&available)|b)] for row,b,mask in zip(panel,BITS,g,strict=True))
    return gross-chosen.bit_count()-effort*delivered.bit_count()


def rights(panel,effort=0):
    # A fresh internal network can avoid launch charges on unavailable links.
    top=[[0]*16 for _ in STATES]
    for g in networks():
        value=realized(panel,g,15,effort)
        if value<=0:
            continue
        supply,used=suppliers(g),support(g)
        for d in STATES:
            if supply&~d:
                continue
            for s in STATES:
                if not used&~s:
                    top[d][s]=max(top[d][s],value)
    return top


def lower(panel,g,w,effort):
    # Necessary even when the only outside option is the full coalition.
    return max((w[d][15]-realized(panel,g,d,effort),d) for d in STATES)


def ranks(data,effort):
    allw={k:rights(v,effort) for k,v in data.items()}
    ranked=[]
    for g in networks():
        loss,k,d=max((loss,k,d) for k,p in data.items()
                     for loss,d in [lower(p,g,allw[k],effort)])
        ranked.append((loss,g,k,d))
    return sorted(ranked),allw
