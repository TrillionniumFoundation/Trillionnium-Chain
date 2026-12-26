"""Independently encode the local release and forecast application response counts."""
from hashlib import sha256
import itertools
import json
from pathlib import Path
import struct
import sys

WIDTHS = (1, 3, 6)
SIZES = (3644, 1028, 3084)*16
N = sum(SIZES)
FAMILY = b"repack-release-v1"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def h(s):
    return sha256(s).digest()


def model(width, changes):
    source = [bytes([i + 64*(i%3 == 1 and i//3 < changes)]) * size for i,size in enumerate(SIZES)]
    return [b"".join(source[i:i+width]) for i in range(0, len(source), width)]


def catalog(parts, width, parent):
    ctx = (bytes([len(FAMILY)]) + FAMILY + bytes([1])*32 + parent
           + bytes([3])*32 + bytes([10+width])*32 + bytes([5])*32)
    wires = {}
    for value in parts:
        chunk = h(value)
        body = (b"TCM1" + ctx + struct.pack(">Q32sIII32s",len(value),chunk,16384,1,len(value),chunk))
        require(len(body) == 249+len(FAMILY), "one chunk")
        key = h(b"trnm.cell-manifest.v1\0"+body)
        wires[key] = (len(body), chunk, len(value))
    require(len(parts) == len(wires), "unique groups")
    raw = b"TCR1" + ctx + struct.pack(">I",len(wires)) + b"".join(sorted(wires))
    return h(b"trnm.cell-release-manifest.v1\0"+raw), len(raw), wires


def expected(a,b,k,local):
    parent, _, old = catalog(model(a,0), a, bytes([2])*32)
    current, tcr, new = catalog(model(b,k), b, parent)
    require(not old.keys() & new.keys(), "parent change")
    _, _, predicted = catalog(model(b,0), b, parent)
    hits = new.keys() & predicted.keys() if local else set()
    prior = {chunk:size for _,chunk,size in old.values()}
    missing = {key:size for key,(_,chunk,size) in new.items() if key not in hits and chunk not in prior}
    replies = sum(size+9 for key,(size,_,_) in new.items() if key not in hits)
    data = sum(missing.values())
    manifest_bytes = sum(w+32 for w,_,_ in [*old.values(), *new.values()])
    all_parts = prior | {chunk:size for _,chunk,size in new.values()}
    storage = manifest_bytes + sum(v+32 for v in all_parts.values())
    return dict(previous=parent.hex(), target=current.hex(), hits=len(hits), catalog=tcr,
                first=[2*len(old), N+sum(v[0]+18 for v in old.values()), N],
                tcp=[len(new)-len(hits)+len(missing), replies+data+9*len(missing),
                     data, len(new)-len(missing), len(missing)],
                storage=[storage,len(all_parts),len(old)+len(new)])


def validate(rows):
    require(len(rows)==54, "pair coverage")
    for i, args in enumerate(itertools.product(WIDTHS,WIDTHS,(0,1,16),(False,True))):
        r = rows[i]
        for key, value in zip(("from","to","changes","local"),args,strict=True):
            require(type(r[key]) is type(value) and r[key] == value, "order")
        exp = expected(*args)
        require(set(r) == set(exp) | {"from","to","changes","local","clock_ns"}, "fields")
        for key, val in exp.items():
            require(r[key] == val, f"row {i}, {key} expected {val}, observed {r[key]}")
        require(len(r["clock_ns"]) == 2 and all(type(t) is int and t >= 0 for t in r["clock_ns"])
                and r["clock_ns"][1] > 0, "clock")
        if r["local"]:
            plain = rows[i-1]
            require(all(plain[x] == r[x] for x in ("previous", "target", "catalog", "storage", "first")),
                    "unmatched")
            require(all(v<=w for v,w in zip(r["tcp"][:3],plain["tcp"][:3],strict=True)), "traffic")


def summary(rows):
    validate(rows)
    for k in (0,1,16):
        for local in (False,True):
            part = [r for r in rows if r["changes"] == k and r["local"] is local]
            traffic = [sum(r["tcp"][j] for r in part) for j in range(3)]
            print(k, "reuse" if local else "plain", traffic, "total catalog",sum(r["catalog"] for r in part))
    for a,b in itertools.product(WIDTHS,repeat=2):
        pair = [r for r in rows if (r["from"],r["to"],r["changes"]) == (a,b,1)]
        print(a,b,"single update", pair[0]["tcp"][:3], pair[1]["tcp"][:3], pair[0]["storage"])


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("observed.jsonl")
    summary([json.loads(line) for line in path.read_text().splitlines()])
