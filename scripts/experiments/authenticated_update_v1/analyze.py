"""Rebuild every ID from bytes before pricing two-replica discovery."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "repack_release_v1"))
from check import catalog, h, model, require

SHAPES = ("Group", "Component", "Stripe")
CODES = (6, 1, 7)
ANNOUNCE = 28 + 32 + 3309
LOOKUP = 28 + 1 + 2 * 3600 + 3309
REQUESTS = (7228, 319, 37)


def schedule():
    for rep, k, d, pos in product(range(3), (1, 4, 16), (1, 2), range(3)):
        yield SHAPES[(rep + pos) % 3], k, d, rep, pos


def objects(shape, k):
    components = model(1, k)[1:3*k:3]
    if shape == "Group":
        return model(6, k)[:(k+1)//2]
    if shape == "Component":
        return components
    require(shape == "Stripe", "shape")
    return [b"".join(components[i::3]) for i in range(min(3,k))]


def predict(shape, k, d, rep, pos):
    before, _, left = catalog(model(6, 0), 6, bytes([2])*32)
    target, _, right = catalog(model(6, k), 6, before)
    data = objects(shape, k)
    require(all(0 < len(part) <= 16384 for part in data), "single chunk")
    _, _, donor = catalog(data, CODES[SHAPES.index(shape)], before)
    count = len(data)
    cache = left | right | donor
    chunks = {key:n for _,key,n in cache.values()}
    size = (sum(m+32 for m,_,_ in cache.values())
            + sum(n+32 for n in chunks.values()))
    reads = []
    for warm in (False, True):
        calls = []
        for key, (m, _, n) in donor.items():
            lookup = [d, LOOKUP*d, 3*d, 0]
            total = ([d, LOOKUP*d, 0, 1, 0, 0] if warm else
                     [d+2, LOOKUP*d+n+m+18, n, 0, 1, 1])
            calls.append([key.hex(), lookup, total])
        reads.append(dict(warm=warm, calls=calls))
    service = []
    for i in range(0,count,4):
        n = min(4,count-i)
        service.append([[4*n, 12*n, 4*n]] * d)
    return dict(k=k, d=d, rep=rep, pos=pos, shape=shape, previous=before.hex(),
                image=h(b"".join(model(6,k))).hex(), target=target.hex(),
                announce=[[1, ANNOUNCE, 3, 1]] * (2*d*count),
                reads=reads, service=service, cache=[size, len(chunks), len(cache)])


def unique(pairs):
    row = dict(pairs)
    require(len(row) == len(pairs), "duplicate key")
    return row


def load(path):
    return [json.loads(x, object_pairs_hook=unique) for x in path.read_text().splitlines()]


def check(rows):
    require(len(rows)==54, "matrix")
    seen = {}
    for args, raw in zip(schedule(),rows,strict=True):
        row = json.loads(json.dumps(raw))
        clocks = [row.pop("announce_ns")] + [q.pop("ns") for q in row["reads"]]
        require(all(type(c) is int and c > 0 for c in clocks), "timers")
        exp = predict(*args)
        require(json.dumps(row,sort_keys=True)==json.dumps(exp,sort_keys=True), f"case {args}")
        seen.setdefault(row["k"], set()).add((row["target"],row["image"]))
    require(all(len(matches)==1 for matches in seen.values()),"different release")


def observed(row):
    deals = row["announce"]
    cold, warm = (part["calls"] for part in row["reads"])
    totals = [item[2] for item in cold + warm]
    ads = sum(x[1] for x in deals)
    first = sum(t[1] for _,_,t in cold)
    again = sum(t[1] for _,_,t in warm)
    data = sum(t[2] for t in totals)
    lookups = sum(obs[0] for _,obs,_ in cold + warm)
    connections = sum(t[0] for t in totals)
    a,b,c = REQUESTS
    requests = len(deals)*a + lookups*b + (connections-lookups)*c
    return Counter(announcements=len(deals), reads=len(totals),
                   connections=len(deals)+connections, supplier_bytes=data,
                   announce_replies=ads, first_replies=first, repeat_replies=again,
                   requests_derived=requests, combined=ads+first+again+requests,
                   directory_slots=sum(v[1] for segment in row["service"] for v in segment),
                   publisher_slots=sum(v[2] for v in deals),
                   lookup_slots=sum(v[2] for _,v,_ in cold+warm))


def formula(shape,k,d):
    parts = objects(shape,k)
    amount = sum(map(len,parts))
    return amount + len(parts)*(358 + 42908*d)


def report(rows):
    check(rows)
    net = Counter()
    for row in rows:
        counters = observed(row)
        require(counters["combined"] == formula(row["shape"],row["k"],row["d"]), "accounting")
        net.update(counters)
    for k,d,shape in product((1,4,16),(1,2),SHAPES):
        data=[x for x in rows if (x["k"],x["d"],x["shape"]) == (k,d,shape)]
        require(len(data)==3 and {x["pos"] for x in data}=={0,1,2}, "rotation")
        c=observed(data[0])
        times=[round(median(x["reads"][i]["ns"] for x in data)/1e6,2) for i in (0,1)]
        print(k,d,shape, *(c[key] for key in ("first_replies","repeat_replies","combined","directory_slots")), times)
    print(dict(net))


if __name__ == "__main__":
    report(load(Path(sys.argv[1]) if len(sys.argv)==2 else HERE/"observed.jsonl"))
