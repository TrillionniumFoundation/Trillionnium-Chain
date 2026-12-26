"""Build independent route exclusions and connection prices from public source files."""
from collections import defaultdict
from hashlib import sha1,sha256
from itertools import combinations,product
import json
from pathlib import Path

from growth_audit import pinned,require

INDEX="be3c9e6cd1ec6c60ebba4df4cb6aa284940f7b464327dc4c5fdf3351b5faf5eb"
DATABASE="1af9fea6e03ca7ca15a22bb3fcaf3e351393e3fc9070b6777947da8996f7531b"
PLAN="5837f025e9838cff0b3aadacea77e2549ae1a23eb8f78959ee8785e58c5a754d"
MAIN="3566cfc63df9a6606eeafb2fb63e4960406c9f6e62741a6bed05d324291610a2"
NULL="c46415ce2a0d86a36ffdf8d04deeff60a2e7db2f0032504ce68aa69cc586508c"
CREDIT="5ece8caf77f041e87c173efbd3e9b639eb81feab8e3a2c2bfb09fec36a6d9016"
HERE=Path(__file__).parent
CABINS=("basic_economy","economy","business")
TOPICS=("forward_0","forward_1","reverse_0","reverse_1")
NODES=range(4)
COUNT=1584
SIZE=48
ROUNDS=33


def blob(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode()


def stamp(data):
    return sha256(blob(data)).hexdigest()


def candidates(folder,source):
    index=json.loads(pinned(folder,"sources.json",INDEX))
    used=set()
    files=episodes=0
    for item in index["objects"]:
        if "_airline_" not in item["name"]:
            continue
        data=(source/item["name"]).read_bytes()
        require(len(data)==item["bytes"] and
                sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==item["git_blob"],
                "teacher archive")
        files+=1
        for run in json.loads(data)["simulations"]:
            episodes+=1
            for msg in run["messages"]:
                if msg["role"]!="assistant":
                    continue
                for x in msg.get("tool_calls") or []:
                    if x["name"] in {"search_onestop_flight","search_direct_flight"}:
                        z=x["arguments"]
                        used.add(tuple(sorted([z["origin"],z["destination"]])))
    require(files==4 and len(used)==64,"route exclusions")
    flights=list(json.loads(pinned(source,"db.json",DATABASE))["flights"].values())
    airports=sorted({f[s] for f in flights for s in ("origin","destination")})
    available=[p for p in combinations(airports,2) if p not in used]
    available.sort(key=lambda p:sha256(("hepta-flight-v1/"+"/".join(p)).encode()).digest())
    require(len(available)==132 and len(flights)==300,"database")
    return flights,available,dict(public_files=files+1,episodes=episodes,keys=len(used),
                                  valid_keys=190-len(available),flights=len(flights))


def fares(flights):
    # Join directed segments by (intermediate airport, calendar day) once.
    departures=defaultdict(list)
    for f in flights:
        for day,d in f["dates"].items():
            if d["status"]=="available":
                departures[f["origin"],day].append((f,d))
    prices={}
    for (a,day),starts in departures.items():
        for u,x in starts:
            arrival=u["scheduled_arrival_time_est"]
            on=day if "+1" not in arrival else "2024-05-"+str(int(day[-2:])+1)
            for v,y in departures.get((u["destination"],on),()):
                if v["scheduled_departure_time_est"]<arrival or v["destination"]==a:
                    continue
                for c in CABINS:
                    room=min(x["available_seats"][c],y["available_seats"][c])
                    cost=x["prices"][c]+y["prices"][c]
                    for quantity in (2,3,5,6):
                        if quantity<=room:
                            k=(a,v["destination"],int(day[-2:]),c,quantity)
                            prices[k]=min(prices.get(k,cost),cost)
    return prices


def scenarios(available,table,live):
    days,parties=(range(16,28,2),(5,6)) if live else (range(3,15,2),(2,3))
    def prepare(pairs):
        work=[]
        for edge in pairs:
            for ends,day,c,n in product((edge,edge[::-1]),days,CABINS,parties):
                first=(*ends,day,c,n)
                second=(*ends,day+1,c,n)
                s="/".join(map(str,first))
                rank=sha256(("paid-order-v1/"+s).encode()).digest()
                draw=tuple(sha256(("paid-draw-v1/"+str(k)+"/"+s).encode()).digest()[0]<32
                           for k in (0,1))
                work.append((rank,first,table.get(first),table.get(second),draw))
        return [v[1:] for v in sorted(work)]
    train=prepare(available[:44])
    held=[prepare(available[44+j::4]) for j in NODES]
    require(len(train)==3168 and all(len(x)==COUNT for x in held),"cohort")
    return train,held


def calibration(samples):
    # Count directly for each threshold. Avoid reusing the producer's running sweep.
    thresholds={}
    for cabin in CABINS:
        obs=[(a,b is not None and b<a) for q,a,b,_ in samples if q[3]==cabin and a is not None]
        def metric(cut):
            active=[v for a,v in obs if a>=cut]
            return (5*sum(active)-len(active),-len(active),cut)
        best=max((metric(a) for a,_ in set(obs)),default=(0,0,None))
        thresholds[cabin]=best[2] if best[0]>0 else None
    return thresholds


def acquire(folder,source):
    pinned(HERE,"MARKET_PLAN.md",PLAN)
    flights,pairs,inputs=candidates(folder,source)
    table=fares(flights)
    out={}
    for live,file,pin in ((False,"link",NULL),(True,"market",MAIN)):
        manifest=json.loads(pinned(folder,file+"_result.json",pin))
        train,held=scenarios(pairs,table,live)
        require(stamp([[x[0] for x in rows] for rows in held])==manifest["cohort"],"membership hash")
        thresholds=calibration(train)
        require(thresholds==manifest["calibration"]["parameters"]["thresholds"],"thresholds")
        cases={}
        for tag in TOPICS:
            batches={}
            for group in ("regular","other"):
                name=file+"_"+tag+"_"+group+".json"
                r=json.loads(pinned(folder,name,manifest["files"][name]))
                require(not set(r)&set(batches),"duplicated labels")
                batches.update(r)
            cases[tag]=batches
        out[live]=(manifest,train,held,thresholds,cases)
    return inputs,out
