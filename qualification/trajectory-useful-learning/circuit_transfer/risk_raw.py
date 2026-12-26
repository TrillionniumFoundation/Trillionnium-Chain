"""Independent flight join and full policy replay for pooled-risk evidence."""
from collections import defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from market_data import CABINS, candidates, require, pinned, blob

DIAGRAM = "87794eb52e50e4d5b3317fb695c8939107f1dffe971999531a677feefbe6da68"
FREEZE = "9886fd2cfdd6dc2c75e81cac7d24a9add04892b15cb3d8eab04d26c891a7e16f"
NATIVE = "6320e6a18c550bc2e9353d0e600d6aa33977e3ccca5c3b8b1b9e543323e64342"
PACK = "d0961c4f32823ed15dec7c8f37f488ee8c3faa504ba37e2387460be16072738b"
DELTA = "936c3b7ebd9e8749da14bb6cc97a4b7ec7ab06d5cd206706f9bc1ec4505b5e63"
SCORES = "acc016f2b7d4510912daf7e1614756c59b7917c5afda5a76b25a1050deca748f"
CUTS = [*range(-9,-3), *range(1,7)]
METHODS = {a+"_"+b for a,b in product(("calibration","dedup","pool"), ("risk","mean","local"))}


def build(flights):
    # Index inbound segments by destination to meet the departure, including the
    # pinned simulator's next-day and time-string convention. No imported tools.
    incoming = defaultdict(list)
    options = {}
    def record(a,b,day,cabin,seats,cost,mode):
        if a != b:
            for n in (1,4):
                if seats >= n:
                    key = (a,b,int(day[-2:]),cabin,n,mode)
                    options[key] = min(cost,options.get(key,cost))
    for f in flights:
        for day,t in f["dates"].items():
            if t["status"] == "available":
                arr = f["scheduled_arrival_time_est"]
                next_day = day if "+1" not in arr else "2024-05-"+str(int(day[-2:])+1)
                incoming[f["destination"],next_day].append((f["origin"],day,arr,t))
                for c in CABINS:
                    record(f["origin"],f["destination"],day,c,t["available_seats"][c],t["prices"][c],0)
    for f in flights:
        for day,t in f["dates"].items():
            if t["status"] != "available":
                continue
            for a,start,arr,s in incoming.get((f["origin"],day),()):
                if arr <= f["scheduled_departure_time_est"]:
                    for c in CABINS:
                        room = min(s["available_seats"][c],t["available_seats"][c])
                        record(a,f["destination"],start,c,room,s["prices"][c]+t["prices"][c],1)
    return options


def validate(g):
    nodes = g["nodes"]
    cut = g["cut"]
    require(cut in (None,200) and 1 < len(nodes) < 128 and nodes[0] == [6] and
            type(g["root"]) is int and g["root"] == len(nodes)-1, "graph")
    visited = set()
    def visit(i, queried, found):
        visited.add(i)
        if i == 0:
            require(found or len(queried) == 6, "unresolved")
            return 1
        row = nodes[i]
        require(len(row) == (3 if cut is None else 4) and all(type(v) is int for v in row)
                and 0 <= row[0] < 6 and row[0] not in queried
                and all(0 <= j < i for j in row[1:]), "transition")
        return sum(visit(j,queried | {row[0]},found or slot > 1)
                   for slot,j in enumerate(row[1:],1))
    paths = visit(g["root"],set(),False)
    require(len(visited) == len(nodes), "dead code")
    return paths


def walk(graph, values, digest=None):
    at = graph["root"]
    chosen = []
    while at:
        row = graph["nodes"][at]
        value = values[row[0]]
        chosen.append(value)
        bucket = 1 if value is None else 2+int(graph["cut"] is not None and value>graph["cut"])
        if digest is not None:
            digest.update(bytes([at,0,at,bucket]))
        at = row[bucket]
    if digest is not None:
        digest.update(bytes([0,0]))
    return chosen


def tick(values, chosen):
    best = min((x for x in values if x is not None), default=None)
    require(1 <= len(chosen) <= 6 and (len(chosen) == 6 or any(v is not None for v in chosen)),
            "decision")
    return len(chosen) - 10*int(best in chosen)


def make(folder,source):
    flights, available, origin = candidates(folder,source)
    routes = available[44:]
    offers = build(flights)
    require(len(routes)==88, "routes")
    graphs = json.loads(pinned(folder,"pool_graphs.json",DIAGRAM))
    lock = json.loads(pinned(folder,"pool_lock.json",FREEZE))
    rec = json.loads(pinned(folder,"pool_native.json",NATIVE))
    require(graphs["freeze"] == rec["freeze"] == FREEZE and set(graphs["graphs"]) == METHODS,
            "source policies")
    models = graphs["graphs"]
    paths = {}
    for k, g in models.items():
        paths[k] = validate(g)
        mode, arm = k.split("_")
        require(len(g["nodes"])==lock["training"][mode]["arms"][arm]["validation"]["nodes"],
                "node count")
    names = sorted(METHODS|{"all","step"})
    def empty():
        return {k:[0]*12 for k in names}
    totals = {k:defaultdict(empty) for k in ("route","day","service")}
    checks = {}
    for tag,days in [("old",(20,26)),("shifted",(17,23,29))]:
        diag = sha256()
        q = n = hit = 0
        for pair in routes:
            for (a,b),day,cabin,num in product((pair,pair[::-1]),days,CABINS,(1,4)):
                prices = [offers.get((a,b,day+j,cabin,num,d)) for j,d in product((0,-1,1),(0,1))]
                rows = {m:walk(g,prices,diag if m=="dedup_risk" else None) for m,g in models.items()}
                rows["all"] = prices
                rows["step"] = prices[1::2] if any(v is not None for v in prices[1::2]) else prices
                for k,selected in rows.items():
                    x = tick(prices,selected)
                    index = CUTS.index(x)
                    totals["route"][pair][k][index] += 1
                    totals["day"][day][k][index] += 1
                    totals["service"][cabin,num][k][index] += 1
                    if k == "dedup_risk":
                        n += 1
                        q += len(selected)
                        hit += x < 0
        checks[tag] = dict(cases=n,calls=q,correct=hit,native_invocations=2*q+n,
                           path_sha256=diag.hexdigest())
        require(all(rec[tag][k]==v for k,v in checks[tag].items()), "native trace")
    part = {name:{k:[d[z][k] for z in sorted(d)] for k in names} for name,d in totals.items()}
    packet = dict(freeze=FREEZE,partitions=part,ticks=CUTS)
    require(blob(packet) == pinned(folder,"pool_packet.json",PACK), "independent histograms")
    return dict(inputs=origin, replay=checks, graphs=len(models), distinct=len(set(map(blob,models.values()))),
                structural_paths=paths, table_entries=len(offers), evaluated=5280*len(names),
                counts=sum(len(d)*12*len(names) for d in totals.values()), bytes=len(blob(packet)),
                packet=PACK)


if __name__ == "__main__":
    print(json.dumps(make(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
