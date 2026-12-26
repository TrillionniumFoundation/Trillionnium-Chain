"""Count every plan delivery, fallback request and confirmed location for fixed and moved labels."""
import argparse
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path

import public_fit_compact as compact
import public_fit_dispatch as d
import public_fit_dispatch_run as base
import public_fit_order_run as prior
import public_fit_quality_seal as fit
from public_native_fit import HERE,identity,require

RATES = (0,16,4,2,1)
METHODS = ("candidate","single","last","full_index","train","stale","refresh","delta")
COST = d.ASK.size+d.MISS.size


def distributor(pipe,plans):
    calls = tx = rx = 0
    try:
        while True:
            msg = pipe.recv_bytes()
            if msg==b"!":
                pipe.send_bytes(d.COUNT.pack(calls,rx,tx))
                return
            require(len(msg)==2 and msg[0]==73,"delivery command")
            answer = msg+plans[METHODS[msg[1]]]
            calls += 1
            tx += len(answer)
            rx += len(msg)
            pipe.send_bytes(answer)
    finally:
        pipe.close()


@contextmanager
def connected(plans):
    ctx = mp.get_context("spawn")
    command,peer = ctx.Pipe()
    worker = ctx.Process(target=distributor,args=(peer,plans))
    worker.start()
    peer.close()
    endpoints = []
    try:
        for _ in d.ROLES:
            endpoints.append(base.Endpoint(ctx,False))
        yield command,endpoints
    finally:
        command.close()
        for p in endpoints:
            p.conn.close()
        for p in [worker]+[e.process for e in endpoints]:
            p.join(10)
            if p.is_alive():
                p.terminate()
                p.join()
    require(all(p.process.exitcode==0 for p in endpoints) and worker.exitcode==0,"exit")


def install(port,method,plans):
    def get(name):
        msg = bytes((73,METHODS.index(name)))
        port.send_bytes(msg)
        require(port.poll(120),"distribution")
        reply = port.recv_bytes()
        require(reply==msg+plans[name],"plan")
        return reply[2:],len(msg)+len(reply)
    if method in ("delta","refresh"):
        raw,pre = get("stale")
        decision = compact.load(raw)
        new,replacement = get(method)
        decision = compact.update(decision,new) if method=="delta" else compact.load(new)
        return decision,pre,replacement,2
    raw,pre = get(method)
    decision = compact.load(raw) if method in ("train","stale") else d.decoder(raw)
    return decision,pre,0,1


def trial(port,peers,method,rows,idx,owners,plans,receipt):
    packets = [(bytes.fromhex(rows[j]["source_content_sha256"]),rows[j]["x"]) for j in idx]
    fn,pre,update,calls = install(port,method,plans)
    mark = [p.mark() for p in peers]
    found,cost = base.timed(lambda:prior.client(peers,packets,method,fn))
    hits,queries = Counter(),Counter()
    by_id = {}
    for j,(peer,n,raw,order) in zip(idx,found,strict=True):
        row = rows[j]
        require(owners[row["source_content_sha256"]]==peer==order[n-1],"moved label")
        require(raw==d.location(row) and j not in by_id,"location")
        hits[n] += 1
        queries.update(order[:n])
        by_id[j] = raw
    h = sha256()
    for j,row in enumerate(rows):
        h.update(bytes.fromhex(row["source_content_sha256"])+by_id[j])
    require(h.hexdigest()==receipt,"return")
    flow = sum(p.sent+p.received-size for p,(_,size) in zip(peers,mark,strict=True))
    require(all(queries[i]==p.calls-mark[i][0] for i,p in enumerate(peers)),"endpoints")
    n = sum(queries.values())
    require(flow==n*COST+sum(map(len,by_id.values())),"endpoint bill")
    if method in ("delta","refresh"):
        require(n==len(rows),"fresh priorities")
    return dict(items=len(rows),calls=calls,pre=pre,update=update,first=hits[1],second=hits[2],
                third=hits[3],lookups=n,period=flow,cold=flow+pre+update,receipt=receipt),cost


def assign(groups,bundle,stride):
    rows = sorted([r for group in groups.values() for r in group],key=lambda r:r["source_content_sha256"])
    keys = [bytes.fromhex(r["source_content_sha256"]) for r in rows]
    labels = [r["label"] for r in rows]
    current = [(v+int(bool(stride) and i%stride==0))%3 for i,v in enumerate(labels)]
    owner = {k.hex():v for k,v in zip(keys,current,strict=True)}
    rank = d.order(groups["train"])
    subset = [i for i,r in enumerate(rows) if r["split"]=="train"]
    plans = {m:d.encode("frequency" if m=="last" else m,groups,bundle) for m in METHODS[:4]}
    plans["train"] = compact.build([keys[i] for i in subset],[labels[i] for i in subset],rank)
    plans["stale"] = compact.build(keys,labels,rank)
    plans["refresh"] = compact.build(keys,current,rank)
    plans["delta"] = compact.changes(keys,labels,current)
    validate = compact.load(plans["refresh"])
    original = compact.load(plans["stale"])
    changed = compact.update(original,plans["delta"])
    for i,k in enumerate(keys):
        require(validate(k,None)[0]==changed(k,None)[0]==current[i] and original(k,None)[0]==labels[i],
                "all registered keys")
    return rows,owner,plans


def compare(batch):
    choice = batch["stale"]
    return dict(stale_cold={k:compact.crossing(choice["pre"],choice["period"],v["pre"]+v["update"],
                                            v["period"]) for k,v in batch.items() if k!="stale"},
                upgrade={k:compact.crossing(v["update"],v["period"],0,choice["period"])
                         for k,v in batch.items() if k in ("delta","refresh")})

def evaluate(material,reverse):
    lock,_,bundle,_,groups,_ = material
    old = json.loads((HERE/"public_fit_order_results.json").read_bytes())
    require(identity(fit.serialize(lock).encode())==old["training"],"source model")
    panels,timings = {},{}
    for stride in RATES:
        (rows,owner,plans),prep = base.timed(lambda:assign(groups,bundle,stride))
        moved = sum(owner[r["source_content_sha256"]]!=r["label"] for r in rows)
        require(len(rows)==len(owner)==2829 and len(plans["delta"])==1+33*moved,"directory")
        summary,clocks = {},{}
        total = deliveries = requests = probes = completed = 0
        with connected(plans) as (port,peers):
            for i,p in enumerate(peers):
                shard = [r for r in rows if owner[r["source_content_sha256"]]==i]
                require(p.ask(d.pack_shard(shard))==d.VERSION.pack(len(shard)),"archive")
            init = sum(p.mark()[1] for p in peers)
            require(init==old["archive"],"archive cost")
            for part in base.PARTS:
                group = groups[part]
                summary[part],clocks[part] = {},{}
                moved_in_group = sum(owner[r["source_content_sha256"]]!=r["label"] for r in group)
                for kind,idx in prior.arrangements(len(group),old["seed"],part).items():
                    anchor = old["partitions"][part]["observations"][kind]
                    methods,elapsed = {},{}
                    for name in reversed(METHODS) if reverse else METHODS:
                        r,t = trial(port,peers,name,group,idx,owner,plans,anchor["last"]["receipt"])
                        if not stride and name in anchor:
                            require(all(r[k]==anchor[name][k] for k in ("cold","first","period","lookups")),
                                    "changed baseline")
                        methods[name] = r
                        elapsed[name] = t
                        total += r["cold"]
                        deliveries += r["pre"]+r["update"]
                        requests += r["calls"]
                        probes += r["lookups"]
                        completed += r["items"]
                    require(methods["stale"]["first"]==len(group)-moved_in_group,"stale label")
                    summary[part][kind] = dict(methods=methods,thresholds=compare(methods),moved=moved_in_group)
                    clocks[part][kind] = elapsed
            bills = [p.check() for p in peers]
            port.send_bytes(b"!")
            require(port.poll(120),"control close")
            count,rx,tx = d.COUNT.unpack(port.recv_bytes())
            require(count==requests and rx==2*requests and rx+tx==deliveries,"delivery bill")
            bills.append(dict(calls=count,tx=rx,rx=tx,close=1+d.COUNT.size))
        require(sum(b["tx"]+b["rx"] for b in bills)==total+init,"sum")
        key = str(stride)
        panels[key] = dict(moved=moved,wire={k:len(p) for k,p in plans.items()},
                           widths={k:compact.HEADER.unpack_from(plans[k])[1] for k in ("train","stale")},
                           billing=bills,probes=probes,completed=completed,setup=init,
                           total=total+init+sum(p["close"] for p in bills),partitions=summary)
        timings[key] = dict(build_and_checks=prep,methods=clocks)
        print("verified",stride,moved,probes,completed,flush=True)
    static = panels["0"]["partitions"]["consumer"]
    checks = dict(size=all(x["methods"]["stale"]["pre"]*10<x["methods"]["full_index"]["pre"]
                           for x in static.values()),
                  cheaper=all(x["methods"]["stale"]["cold"]<x["methods"][m]["cold"]
                              for x in static.values() for m in ("candidate","full_index")))
    return dict(source=old["source"],training=old["training"],seed=old["seed"],checks=checks,
                labels_verified=2829,scenarios=panels,external_consumers=0,production=False,payment=False),timings


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--reverse",action="store_true")
    opt = parser.parse_args()
    opt.out.mkdir(exist_ok=False)
    material,setup = base.timed(fit.setup)
    (r,profile),timed = base.timed(lambda:evaluate(material,opt.reverse))
    for key,data in (("results",r),("timing",dict(reverse=opt.reverse,setup=setup,run=timed,details=profile))):
        with (opt.out/(key+".json")).open("x") as stream:
            print(json.dumps(data,indent=2,sort_keys=True,allow_nan=False),file=stream)
    print(r["checks"])
