"""Compute component and group transfers independently of the Rust observations."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "repack_release_v1"))
from check import WIDTHS, catalog, expected, model, require

CHANGES = (1,4,16)


def predict(a,b,k,missing):
    old = catalog(model(a,0),a,bytes([2])*32)[0]
    parts = model(1,k)
    donor = catalog([parts[1+3*i] for i in range(k)],1,old)[2]
    contacts, counts = [0]*3, [0]*3
    for i in range(k):
        choices = (i%3,(i+1)%3)
        for n in choices:
            counts[n] += 1
        contacts[next(n for n in choices if n != missing)] += 1
    require(sum(counts) == 2*k and contacts[missing] == 0, "placement")
    base = expected(a,b,k,True)
    storage = base["storage"][:]
    if b != 1:
        storage[0] += sum(m+size+64 for m,_,size in donor.values())
        storage[1] += k
        storage[2] += k
    tcp = [2*k, sum(m+18+size for m,_,size in donor.values()), sum(x[2] for x in donor.values())]
    return {"from":a,"to":b,"changes":k,"omitted":missing,"contacts":contacts,"holders":counts,
            "catalog":base["catalog"],"target":base["target"],"ids":[x.hex() for x in donor],
            "image":sha256(b"".join(parts)).hexdigest(),"tcp":tcp,"storage":storage}


def verify(rows):
    require(len(rows) == 81, "omission matrix")
    for r, arg in zip(rows, product(WIDTHS,WIDTHS,CHANGES,range(3)), strict=True):
        require(type(r["elapsed_ns"]) is int and r["elapsed_ns"] > 0, "acquisition clock")
        keys = {k:v for k,v in r.items() if k != "elapsed_ns"}
        require(json.dumps(keys, sort_keys=True) == json.dumps(predict(*arg), sort_keys=True),
                f"mismatch at {arg}")


def prior():
    rows = [json.loads(s) for s in (HERE.parent/"repack_release_v1"/"observed.jsonl").read_text().splitlines()]
    index = {(x["from"],x["to"],x["changes"]): x for x in rows if x["local"]}
    require(len(index) == 27, "local trials")
    return index


def cost(b,k,d):
    # Hypothetical per-reader control traffic, with two extra donor
    # announcements per component. The common target catalog cancels.
    g = k if b <= 3 else (k+1)//2
    group = expected(6,b,k,True)["tcp"][1]
    piece = 1312*k
    margin = group - piece - 32 - 33*k - (74 + 7257*d)*(k-g)
    fixed = 2*10597*d*k
    return dict(margin=margin, fixed=fixed, threshold=fixed//margin+1 if margin>0 else None)


def report(rows):
    verify(rows)
    old = prior()
    for r in rows:
        i = r["from"], r["to"], r["changes"]
        if i in old:
            require(old[i]["target"] == r["target"],"compared different releases")
            require(old[i]["tcp"] == expected(*i,True)["tcp"],"comparison counters")
        if r["changes"] >= 4:
            require(max(r["holders"]) < r["changes"] and sum(x>0 for x in r["contacts"]) == 2,
                    "single donor")
    for b,k in product(WIDTHS,CHANGES):
        part = [r for r in rows if r["to"] == b and r["changes"] == k]
        base = {tuple(expected(r["from"],b,k,True)["tcp"][:3]) for r in part}
        current = {tuple(r["tcp"]) for r in part}
        require(len(part) == 9 and len(base) == len(current) == 1, "cohort")
        print(b,k,"group",base.pop(),"pieces",current.pop(),"scenario thresholds",
              [cost(b,k,d)["threshold"] for d in [1,4]])


if __name__ == "__main__":
    file = Path(sys.argv[1]) if len(sys.argv)==2 else HERE/"observed.jsonl"
    report([json.loads(line) for line in file.read_text().splitlines()])
